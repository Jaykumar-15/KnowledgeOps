"""Crawler for the public Services Portal knowledge base (S-001, T-024).

Downloads every public article page as raw HTML into one folder, plus a
``manifest.json`` that lists each article. It only downloads: cleaning happens in
a later step (T-025).

Politeness and scope (RULES R3, DECISIONS D-014):
- reads ``robots.txt`` first and never requests a disallowed URL;
- waits at least ``Crawl-delay`` (and never less than 5 seconds) between requests;
- sends an honest User-Agent and never signs in;
- only follows knowledge-base category and article links on the same host.
"""

from __future__ import annotations

import json
import logging
import re
import time
from collections import deque
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit

import httpx
from bs4 import BeautifulSoup, Tag

logger = logging.getLogger(__name__)

# Facts about source S-001, recorded in docs/DATA_SOURCES.md.
BASE_URL = "https://services.westcliff.edu"
KB_PATH = "/TDClient/48/Portal/KB/"
USER_AGENT = "KnowledgeOps-kb-crawler/0.1 (student project)"
MIN_DELAY_SECONDS = 5.0
MAX_RETRIES = 2
TIMEOUT_SECONDS = 30.0
MANIFEST_NAME = "manifest.json"


class CrawlStoppedError(Exception):
    """The site refused us (403 or 429) or robots.txt could not be read."""


@dataclass
class PageLinks:
    """Knowledge-base links found on one page, as canonical absolute URLs."""

    category_urls: list[str] = field(default_factory=list)
    article_urls: dict[int, str] = field(default_factory=dict)


@dataclass
class ArticleInfo:
    """What the crawler reads from an article page (the body is kept as HTML)."""

    title: str
    category_path: list[str]


@dataclass
class ManifestEntry:
    """One line of ``manifest.json``."""

    id: int
    title: str
    url: str
    category_path: list[str]
    fetched_at: str


@dataclass
class CrawlReport:
    """Counts printed at the end of a run."""

    pages_visited: int = 0
    articles_saved: int = 0
    articles_skipped_existing: int = 0
    articles_not_found: list[int] = field(default_factory=list)


# --- Parsing (pure functions, no network) ---------------------------------------


def _link_pattern(kb_path: str) -> re.Pattern[str]:
    return re.compile(
        rf"^{re.escape(kb_path)}(Category|Article)/(\d+)(?:/[^/]*)?/?$", re.IGNORECASE
    )


def parse_links(html: str, page_url: str, kb_path: str = KB_PATH) -> PageLinks:
    """Find category and article links on a page.

    Links are made absolute, query strings and fragments are dropped, and links to
    other hosts or outside the knowledge base are ignored.
    """
    pattern = _link_pattern(kb_path)
    page_host = urlsplit(page_url).netloc
    links = PageLinks()
    seen_categories: set[str] = set()

    for anchor in BeautifulSoup(html, "html.parser").find_all("a", href=True):
        if not isinstance(anchor, Tag):
            continue
        href = anchor.get("href")
        if not isinstance(href, str):
            continue
        parts = urlsplit(urljoin(page_url, href))
        if parts.netloc != page_host:
            continue
        match = pattern.match(parts.path)
        if match is None:
            continue
        url = f"{parts.scheme}://{parts.netloc}{parts.path}"
        kind, item_id = match.group(1).lower(), int(match.group(2))
        if kind == "category":
            if url not in seen_categories:
                seen_categories.add(url)
                links.category_urls.append(url)
        else:
            links.article_urls.setdefault(item_id, url)
    return links


def parse_article(html: str) -> ArticleInfo:
    """Read the title and category path (from the breadcrumb) of an article page."""
    soup = BeautifulSoup(html, "html.parser")

    heading = soup.select_one("#divMainContent h1") or soup.find("h1")
    title = " ".join(heading.get_text().split()) if heading else ""

    crumbs = [
        " ".join(item.get_text().split())
        for item in soup.select("nav[aria-label=Breadcrumb] ol.breadcrumb li")
    ]
    # Breadcrumb: Knowledge Base > category > ... > article title.
    category_path = crumbs[1:-1] if len(crumbs) >= 2 else []
    return ArticleInfo(title=title, category_path=category_path)


# --- robots.txt (RFC 9309) -----------------------------------------------------
# Python's urllib.robotparser is not used: it ignores `*` and `$` wildcards and
# applies the first matching rule instead of the most specific one.


@dataclass
class RobotsRules:
    """The robots.txt rules that apply to our User-Agent."""

    rules: list[tuple[bool, str]] = field(default_factory=list)  # (allow, pattern)
    crawl_delay: float | None = None

    def allows(self, url: str) -> bool:
        """The longest matching rule wins; on a tie, Allow wins; no match allows."""
        parts = urlsplit(url)
        path = unquote(parts.path or "/") + (f"?{parts.query}" if parts.query else "")
        best_length, allowed = -1, True
        for allow, pattern in self.rules:
            if _robots_match(pattern, path):
                length = len(pattern)
                if length > best_length or (length == best_length and allow):
                    best_length, allowed = length, allow
        return allowed


def _robots_match(pattern: str, path: str) -> bool:
    anchored = pattern.endswith("$")
    body = pattern[:-1] if anchored else pattern
    regex = ".*".join(re.escape(piece) for piece in body.split("*"))
    return re.match(regex + ("$" if anchored else ""), path) is not None


def parse_robots(text: str, product: str) -> RobotsRules:
    """Pick the group for ``product`` (e.g. "knowledgeops-kb-crawler"), else `*`."""
    groups: list[tuple[list[str], RobotsRules]] = []
    agents: list[str] = []
    current: RobotsRules | None = None

    for raw in text.splitlines():
        line = raw.split("#", 1)[0].strip()
        if ":" not in line:
            continue
        key, value = (part.strip() for part in line.split(":", 1))
        key = key.lower()
        if key == "user-agent":
            if current is not None:  # a new group starts
                agents, current = [], None
            agents.append(value.lower())
        elif key in ("allow", "disallow", "crawl-delay"):
            if current is None:
                if not agents:
                    continue  # rule outside any group
                current = RobotsRules()
                groups.append((agents, current))
            if key == "crawl-delay":
                try:
                    current.crawl_delay = float(value)
                except ValueError:
                    pass
            elif value:  # an empty Disallow means "allow everything"
                current.rules.append((key == "allow", value))

    product = product.lower()
    merged = RobotsRules()
    for wanted in (product, "*"):
        for group_agents, group in groups:
            if wanted in group_agents:
                merged.rules.extend(group.rules)
                if group.crawl_delay is not None:
                    merged.crawl_delay = group.crawl_delay
        if merged.rules or merged.crawl_delay is not None:
            break
    return merged


# --- Polite HTTP client ---------------------------------------------------------


class PoliteClient:
    """An HTTP client that follows robots.txt and waits between requests.

    ``sleep`` and ``clock`` can be replaced in tests so no real time passes.
    """

    def __init__(
        self,
        client: httpx.Client,
        base_url: str = BASE_URL,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
        user_agent: str = USER_AGENT,
    ) -> None:
        self._client = client
        self._base_url = base_url.rstrip("/")
        # robots.txt groups are matched on the product name before the "/".
        self._product = user_agent.split("/", 1)[0]
        self._sleep = sleep
        self._clock = clock
        self._last_request: float | None = None
        self._robots = RobotsRules()
        self.delay = MIN_DELAY_SECONDS

    def load_robots(self) -> None:
        """Read robots.txt. Stops the crawl if it can't be read."""
        url = f"{self._base_url}/robots.txt"
        response = self._request(url)
        if response.status_code != 200:
            raise CrawlStoppedError(
                f"robots.txt returned HTTP {response.status_code}; not crawling"
            )
        self._robots = parse_robots(response.text, self._product)
        self.delay = max(MIN_DELAY_SECONDS, self._robots.crawl_delay or 0.0)
        logger.info("robots.txt read; waiting %.1f s between requests", self.delay)

    def allowed(self, url: str) -> bool:
        return self._robots.allows(url)

    def get(self, url: str) -> httpx.Response | None:
        """Fetch a page. Returns None for 404, a redirect, or a disallowed URL.

        Retries server errors and timeouts; stops the crawl on 403 or 429.
        """
        if not self.allowed(url):
            logger.warning("robots.txt disallows %s; skipped", url)
            return None
        for attempt in range(MAX_RETRIES + 1):
            try:
                response = self._request(url)
            except httpx.TransportError as error:
                if attempt == MAX_RETRIES:
                    raise
                logger.warning("%s on %s; retrying", type(error).__name__, url)
                continue
            if response.status_code in (403, 429):
                raise CrawlStoppedError(
                    f"HTTP {response.status_code} for {url}; stopping the crawl"
                )
            if response.status_code == 404:
                return None
            if response.is_redirect:
                # Usually a sign-in page. Never followed: only public pages count.
                logger.warning(
                    "%s redirects to %s (needs sign-in or moved); skipped",
                    url,
                    response.headers.get("Location", "?"),
                )
                return None
            if response.status_code >= 500 and attempt < MAX_RETRIES:
                logger.warning("HTTP %s on %s; retrying", response.status_code, url)
                continue
            response.raise_for_status()
            return response
        return None  # pragma: no cover (loop always returns or raises)

    def _request(self, url: str) -> httpx.Response:
        if self._last_request is not None:
            wait = self.delay - (self._clock() - self._last_request)
            if wait > 0:
                self._sleep(wait)
        try:
            return self._client.get(url)
        finally:
            self._last_request = self._clock()


def make_http_client(user_agent: str = USER_AGENT) -> httpx.Client:
    return httpx.Client(
        headers={"User-Agent": user_agent},
        timeout=TIMEOUT_SECONDS,
        follow_redirects=False,
    )


# --- Manifest -------------------------------------------------------------------


def load_manifest(out_dir: Path) -> dict[int, ManifestEntry]:
    path = out_dir / MANIFEST_NAME
    if not path.exists():
        return {}
    rows = json.loads(path.read_text(encoding="utf-8"))
    return {int(row["id"]): ManifestEntry(**row) for row in rows}


def save_manifest(out_dir: Path, entries: dict[int, ManifestEntry]) -> None:
    """Write the manifest atomically (a stopped run never leaves half a file)."""
    path = out_dir / MANIFEST_NAME
    tmp = path.with_suffix(".json.tmp")
    rows = [asdict(entries[key]) for key in sorted(entries)]
    tmp.write_text(json.dumps(rows, indent=2, ensure_ascii=False) + "\n", "utf-8")
    tmp.replace(path)


# --- Crawl ----------------------------------------------------------------------


def crawl(
    polite: PoliteClient,
    out_dir: Path,
    base_url: str = BASE_URL,
    kb_path: str = KB_PATH,
    limit: int | None = None,
) -> CrawlReport:
    """Visit the KB home and every category, and save each article once.

    Articles are downloaded as soon as their category page is read, so a run with
    ``limit`` finishes quickly. Articles already saved (file and manifest entry)
    are skipped, so a stopped run can be resumed.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = load_manifest(out_dir)
    report = CrawlReport()
    polite.load_robots()

    start = f"{base_url.rstrip('/')}{kb_path}"
    queue: deque[str] = deque([start])
    seen_categories = {start}
    seen_articles: set[int] = set()

    while queue:
        page_url = queue.popleft()
        response = polite.get(page_url)
        if response is None:
            continue
        report.pages_visited += 1
        links = parse_links(response.text, page_url, kb_path)

        for url in links.category_urls:
            if url not in seen_categories:
                seen_categories.add(url)
                queue.append(url)

        for article_id, url in links.article_urls.items():
            if article_id in seen_articles:
                continue
            seen_articles.add(article_id)
            if limit is not None and report.articles_saved >= limit:
                return report
            _save_article(polite, out_dir, manifest, report, article_id, url)

    return report


def _save_article(
    polite: PoliteClient,
    out_dir: Path,
    manifest: dict[int, ManifestEntry],
    report: CrawlReport,
    article_id: int,
    url: str,
) -> None:
    html_path = out_dir / f"{article_id}.html"
    if html_path.exists() and article_id in manifest:
        report.articles_skipped_existing += 1
        return

    response = polite.get(url)
    if response is None:
        report.articles_not_found.append(article_id)
        logger.warning("article %s not found or not allowed", article_id)
        return

    info = parse_article(response.text)
    html_path.write_text(response.text, encoding="utf-8")
    manifest[article_id] = ManifestEntry(
        id=article_id,
        title=info.title,
        url=url,
        category_path=info.category_path,
        fetched_at=datetime.now(UTC).isoformat(timespec="seconds"),
    )
    save_manifest(out_dir, manifest)
    report.articles_saved += 1
    logger.info("saved article %s: %s", article_id, info.title)
