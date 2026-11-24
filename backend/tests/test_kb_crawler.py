"""Tests for the knowledge-base crawler (T-024).

No network: a fake website (httpx.MockTransport) serves the fictional pages in
tests/fixtures/kb/, and a fake clock replaces real waiting.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import httpx
import pytest

from app.services.kb_crawler import (
    MIN_DELAY_SECONDS,
    USER_AGENT,
    CrawlReport,
    CrawlStoppedError,
    PoliteClient,
    crawl,
    load_manifest,
    parse_article,
    parse_links,
    parse_robots,
)

FIXTURES = Path(__file__).parent / "fixtures" / "kb"
BASE = "https://kb.example.test"
KB = "/TDClient/1/Portal/KB/"
ROBOTS = "User-Agent: *\nAllow: /TDClient/*\nDisallow: /\nCrawl-delay: 5\n"


def fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def site_pages() -> dict[str, tuple[int, str]]:
    """URL path -> (status, body) for the fake website."""
    return {
        "/robots.txt": (200, ROBOTS),
        KB: (200, fixture("home.html")),
        f"{KB}Category/10/Sample-Technology": (200, fixture("category_10.html")),
        f"{KB}Category/11/Sample-Accounts": (200, fixture("category_11.html")),
        f"{KB}Category/20/Sample-Services": (200, fixture("category_20.html")),
        f"{KB}Article/101/Sample-Reset-Password": (200, fixture("article_101.html")),
        f"{KB}Article/102/Sample-Connect-Wifi": (200, fixture("article_102.html")),
        f"{KB}Article/103/Sample-Email-Setup": (200, fixture("article_103.html")),
        # Article 104 is missing: the fake site answers 404.
    }


class FakeClock:
    """Replaces time.monotonic and time.sleep: sleeping just moves the clock."""

    def __init__(self) -> None:
        self.now = 0.0
        self.sleeps: list[float] = []

    def clock(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


class FakeSite:
    """A fake website that records each request and when it happened."""

    def __init__(self, pages: dict[str, tuple[int, str]], clock: FakeClock) -> None:
        self.pages = pages
        self.clock = clock
        self.requests: list[tuple[float, str]] = []
        self.user_agents: set[str] = set()
        self.fail_once: set[str] = set()  # paths that answer 503 the first time
        self.redirects: dict[str, str] = {}  # path -> Location (answers 302)

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append((self.clock.now, request.url.path))
        self.user_agents.add(request.headers["User-Agent"])
        if request.url.path in self.fail_once:
            self.fail_once.discard(request.url.path)
            return httpx.Response(503, text="busy")
        if request.url.path in self.redirects:
            location = self.redirects[request.url.path]
            return httpx.Response(302, headers={"Location": location}, text="moved")
        status, body = self.pages.get(request.url.path, (404, "not found"))
        return httpx.Response(status, text=body)

    def paths(self) -> list[str]:
        return [path for _, path in self.requests]


Setup = Callable[..., tuple[PoliteClient, FakeSite, FakeClock]]


@pytest.fixture
def setup() -> Setup:
    def make(
        pages: dict[str, tuple[int, str]] | None = None,
    ) -> tuple[PoliteClient, FakeSite, FakeClock]:
        clock = FakeClock()
        site = FakeSite(pages if pages is not None else site_pages(), clock)
        client = httpx.Client(
            transport=httpx.MockTransport(site.handler),
            headers={"User-Agent": USER_AGENT},
        )
        polite = PoliteClient(
            client, base_url=BASE, sleep=clock.sleep, clock=clock.clock
        )
        return polite, site, clock

    return make


def run(polite: PoliteClient, out: Path, limit: int | None = None) -> CrawlReport:
    return crawl(polite, out, base_url=BASE, kb_path=KB, limit=limit)


# --- Parsing --------------------------------------------------------------------


def test_parse_links_finds_categories_and_articles_only() -> None:
    links = parse_links(fixture("home.html"), f"{BASE}{KB}", KB)

    assert links.category_urls == [
        f"{BASE}{KB}Category/10/Sample-Technology",
        f"{BASE}{KB}Category/20/Sample-Services",  # query and #fragment dropped
    ]
    # The sidebar article is found; login, services and the other host are ignored.
    assert links.article_urls == {101: f"{BASE}{KB}Article/101/Sample-Reset-Password"}


def test_parse_links_removes_duplicate_articles() -> None:
    html = fixture("category_10.html") + fixture("category_10.html")
    links = parse_links(html, f"{BASE}{KB}Category/10/Sample-Technology", KB)
    assert sorted(links.article_urls) == [101, 102]
    assert len(links.category_urls) == 1


def test_parse_article_reads_title_and_category_path() -> None:
    info = parse_article(fixture("article_103.html"))
    assert info.title == "Sample: Set up email on a phone"
    assert info.category_path == ["Sample Technology", "Sample Accounts"]


# --- robots.txt -----------------------------------------------------------------

REAL_SHAPE = (
    "User-Agent: *\nAllow: /TDClient/\nAllow: /TDClient/*\n"
    "Allow: /TDPortal/Content/*\nDisallow: /\nCrawl-delay: 5\n"
)


def test_robots_allows_kb_and_blocks_everything_else() -> None:
    rules = parse_robots(REAL_SHAPE, "ai-university-kb-crawler")
    assert rules.allows(f"{BASE}/TDClient/48/Portal/KB/Article/1/X")
    assert not rules.allows(f"{BASE}/TDAdmin/Home")
    assert not rules.allows(f"{BASE}/")
    assert rules.crawl_delay == 5


def test_robots_wildcard_and_longest_match() -> None:
    rules = parse_robots(
        "User-agent: *\nAllow: /TDClient/*\nDisallow: /TDClient/1/Secret/\n"
        "Disallow: /*.pdf$\nDisallow: /\n",
        "ai-university-kb-crawler",
    )
    assert rules.allows(f"{BASE}/TDClient/1/Portal/KB/")
    assert not rules.allows(f"{BASE}/TDClient/1/Secret/page")  # longer rule wins
    assert not rules.allows(f"{BASE}/files/a.pdf")
    assert not rules.allows(f"{BASE}/other")


def test_robots_prefers_a_group_for_our_crawler() -> None:
    rules = parse_robots(
        "User-agent: *\nAllow: /\n\nUser-agent: AI-university-kb-crawler\n"
        "Disallow: /\n",
        "ai-university-kb-crawler",
    )
    assert not rules.allows(f"{BASE}/TDClient/1/Portal/KB/")


# --- Full crawl -----------------------------------------------------------------


def test_crawl_saves_every_article_once(setup: Setup, tmp_path: Path) -> None:
    polite, site, _ = setup()
    report = run(polite, tmp_path)

    assert sorted(p.name for p in tmp_path.glob("*.html")) == [
        "101.html",
        "102.html",
        "103.html",
    ]
    manifest = json.loads((tmp_path / "manifest.json").read_text(encoding="utf-8"))
    assert [row["id"] for row in manifest] == [101, 102, 103]
    assert manifest[2]["category_path"] == ["Sample Technology", "Sample Accounts"]
    assert manifest[2]["url"] == f"{BASE}{KB}Article/103/Sample-Email-Setup"

    # Each article was requested once, even though 101 and 102 appear twice.
    article_requests = [p for p in site.paths() if "/Article/" in p]
    assert len(article_requests) == len(set(article_requests)) == 4  # incl. 104
    assert report.articles_not_found == [104]
    assert report.pages_visited == 4  # home + 3 categories


def test_crawl_reads_robots_first_and_waits_between_requests(
    setup: Setup, tmp_path: Path
) -> None:
    polite, site, _ = setup()
    run(polite, tmp_path)

    assert site.paths()[0] == "/robots.txt"
    times = [when for when, _ in site.requests]
    gaps = [later - earlier for earlier, later in zip(times, times[1:], strict=False)]
    assert gaps and min(gaps) >= MIN_DELAY_SECONDS
    assert site.user_agents == {USER_AGENT}


def test_crawl_uses_a_longer_robots_delay(setup: Setup, tmp_path: Path) -> None:
    pages = site_pages()
    pages["/robots.txt"] = (200, ROBOTS.replace("Crawl-delay: 5", "Crawl-delay: 12"))
    polite, site, _ = setup(pages)
    run(polite, tmp_path)

    times = [when for when, _ in site.requests]
    assert min(b - a for a, b in zip(times, times[1:], strict=False)) >= 12


def test_crawl_never_requests_disallowed_pages(setup: Setup, tmp_path: Path) -> None:
    pages = site_pages()
    pages["/robots.txt"] = (
        200,
        "User-Agent: *\nDisallow: /TDClient/1/Portal/KB/Category/20/\n"
        "Allow: /TDClient/*\nDisallow: /\n",
    )
    polite, site, _ = setup(pages)
    run(polite, tmp_path)

    assert not any("/Category/20/" in path for path in site.paths())
    assert not any(path.startswith("/TDClient/1/Portal/Login") for path in site.paths())


def test_crawl_stops_when_robots_txt_is_missing(setup: Setup, tmp_path: Path) -> None:
    pages = site_pages()
    del pages["/robots.txt"]
    polite, site, _ = setup(pages)

    with pytest.raises(CrawlStoppedError):
        run(polite, tmp_path)
    assert site.paths() == ["/robots.txt"]


@pytest.mark.parametrize("status", [403, 429])
def test_crawl_stops_when_the_site_refuses(
    setup: Setup, tmp_path: Path, status: int
) -> None:
    pages = site_pages()
    pages[f"{KB}Category/10/Sample-Technology"] = (status, "go away")
    polite, _, _ = setup(pages)

    with pytest.raises(CrawlStoppedError):
        run(polite, tmp_path)


def test_server_errors_are_retried(setup: Setup, tmp_path: Path) -> None:
    polite, site, _ = setup()
    path = f"{KB}Article/102/Sample-Connect-Wifi"
    site.fail_once.add(path)
    run(polite, tmp_path)

    assert site.paths().count(path) == 2  # one 503, then success
    assert (tmp_path / "102.html").exists()


def test_redirects_are_skipped_not_followed(setup: Setup, tmp_path: Path) -> None:
    """A page that needs sign-in redirects to a login page: skip it, keep going."""
    login = "/TDClient/Login.aspx?ReturnUrl=x"
    polite, site, _ = setup()
    site.redirects[f"{KB}Category/20/Sample-Services"] = login
    site.redirects[f"{KB}Article/101/Sample-Reset-Password"] = login
    report = run(polite, tmp_path)

    assert not any(path.startswith("/TDClient/Login") for path in site.paths())
    assert sorted(load_manifest(tmp_path)) == [102, 103]
    assert report.articles_not_found == [101]  # 104 is only linked from category 20


# --- Limit and resume ------------------------------------------------------------


def test_limit_stops_after_n_new_articles(setup: Setup, tmp_path: Path) -> None:
    polite, site, _ = setup()
    report = run(polite, tmp_path, limit=1)

    assert report.articles_saved == 1
    assert len(list(tmp_path.glob("*.html"))) == 1
    # It stopped early instead of visiting every category.
    assert f"{KB}Category/20/Sample-Services" not in site.paths()


def test_resume_skips_articles_already_saved(setup: Setup, tmp_path: Path) -> None:
    polite, _, _ = setup()
    run(polite, tmp_path, limit=2)
    first = load_manifest(tmp_path)
    assert len(first) == 2

    polite, site, _ = setup()
    report = run(polite, tmp_path)

    assert report.articles_skipped_existing == 2
    assert report.articles_saved == 1
    for article_id in first:
        assert not any(f"/Article/{article_id}/" in p for p in site.paths())
    assert sorted(load_manifest(tmp_path)) == [101, 102, 103]
