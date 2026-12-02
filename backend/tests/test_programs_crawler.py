"""Tests for the programme-page crawler (T-060).

No network: a fake website (httpx.MockTransport) serves fictional pages, and a
fake clock replaces real waiting. The test host stands in for www.westcliff.edu.
"""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest

from app.crawl_programs import DEFAULT_OUT_DIR
from app.services import programs_crawler
from app.services.kb_crawler import MIN_DELAY_SECONDS, CrawlStoppedError, PoliteClient
from app.services.programs_crawler import (
    SITE_URL,
    USER_AGENT,
    crawl_programs,
    load_manifest,
    page_title,
    parse_sitemap,
    program_slug,
)

BASE = SITE_URL
ROBOTS = "User-agent: *\nDisallow: /wp-\nDisallow: /academics/college-of-art/closed/\n"


def page(title: str) -> str:
    return (
        f"<html><head><title>{title} | Test U</title></head>"
        f"<body><nav>Menu</nav><h1>{title}</h1><p>Requirements text.</p></body></html>"
    )


def sitemap(*paths: str) -> str:
    locs = "".join(f"<url><loc>{BASE}{p}</loc></url>" for p in paths)
    return f'<?xml version="1.0"?><urlset>{locs}</urlset>'


PROGRAMS = (
    "/academics/college-of-art/bachelor-of-arts/",
    "/academics/college-of-art/master-of-arts/",
    "/academics/college-of-art/closed/",  # disallowed by robots.txt
    "/academics/college-of-art/moved/",  # redirects
)


class FakeSite:
    def __init__(self, pages: dict[str, tuple[int, str]]) -> None:
        self.pages = pages
        self.requested: list[str] = []
        self.user_agents: set[str] = set()

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requested.append(request.url.path)
        self.user_agents.add(request.headers.get("User-Agent", ""))
        status, body = self.pages.get(request.url.path, (404, "missing"))
        if status == 301:
            return httpx.Response(301, headers={"Location": f"{BASE}/login"})
        return httpx.Response(status, text=body)


def default_pages() -> dict[str, tuple[int, str]]:
    return {
        "/robots.txt": (200, ROBOTS),
        "/programs-sitemap.xml": (200, sitemap(*PROGRAMS)),
        PROGRAMS[0]: (200, page("Bachelor of Arts")),
        PROGRAMS[1]: (200, page("Master of Arts")),
        PROGRAMS[2]: (200, page("Closed")),
        PROGRAMS[3]: (301, ""),
    }


class Clock:
    def __init__(self) -> None:
        self.now = 0.0
        self.waits: list[float] = []

    def sleep(self, seconds: float) -> None:
        self.waits.append(seconds)
        self.now += seconds

    def __call__(self) -> float:
        return self.now


def polite_for(site: FakeSite, clock: Clock) -> PoliteClient:
    client = httpx.Client(
        transport=httpx.MockTransport(site.handler),
        headers={"User-Agent": USER_AGENT},
        follow_redirects=False,
    )
    return PoliteClient(
        client, base_url=BASE, sleep=clock.sleep, clock=clock, user_agent=USER_AGENT
    )


# --- Pure helpers ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        (
            f"{BASE}/academics/college-of-art/master-of-arts/",
            ("college-of-art", "master-of-arts"),
        ),
        (
            f"{BASE}/academics/college-of-art/master-of-arts",
            ("college-of-art", "master-of-arts"),
        ),
        ("https://other.example.test/academics/a/b/", None),  # another host
        (BASE.replace("https", "http") + "/academics/a/b/", None),  # not https
        (f"{BASE}/academics/a/", None),  # a college page, not a programme
        (f"{BASE}/academics/a/b/c/", None),  # too deep
        (f"{BASE}/about/a/b/", None),  # outside /academics/
        (f"{BASE}/academics/a/b/?s=x", None),  # query
        (f"{BASE}/academics/a/B_C/", None),  # unexpected characters
    ],
)
def test_program_slug(url: str, expected: tuple[str, str] | None) -> None:
    assert program_slug(url) == expected


def test_parse_sitemap_keeps_programme_pages_once_in_order() -> None:
    xml = (
        sitemap(
            "/academics/x/one/",
            "/about-us/",
            "/academics/x/two/",
            "/academics/x/one/",
        )
        + "<loc>https://evil.example.test/academics/x/three/</loc>"
    )
    assert parse_sitemap(xml) == [
        f"{BASE}/academics/x/one/",
        f"{BASE}/academics/x/two/",
    ]


def test_parse_sitemap_does_not_expand_entities() -> None:
    xml = '<!DOCTYPE x [<!ENTITY e "/academics/x/evil/">]><loc>&e;</loc>'
    assert parse_sitemap(xml) == []


def test_page_title_prefers_h1_then_title() -> None:
    assert page_title(page("Master of Arts")) == "Master of Arts"
    assert page_title("<title> Only  title </title>") == "Only title"
    assert page_title("<p>none</p>") == ""


def test_default_output_is_the_git_ignored_raw_folder() -> None:
    assert DEFAULT_OUT_DIR.parts[-3:] == ("data", "raw", "programs")


# --- Crawl -----------------------------------------------------------------------


def test_crawl_saves_listed_pages_and_skips_disallowed_and_redirects(
    tmp_path: Path,
) -> None:
    site, clock = FakeSite(default_pages()), Clock()
    report = crawl_programs(polite_for(site, clock), tmp_path)

    assert (report.listed, report.saved) == (4, 2)
    assert report.not_found == ["closed", "moved"]
    assert sorted(p.name for p in tmp_path.glob("*.html")) == [
        "bachelor-of-arts.html",
        "master-of-arts.html",
    ]
    manifest = load_manifest(tmp_path)
    assert manifest["master-of-arts"].title == "Master of Arts"
    assert manifest["master-of-arts"].college == "college-of-art"
    assert manifest["master-of-arts"].url == f"{BASE}{PROGRAMS[1]}"
    # The disallowed page is never requested; the redirect is not followed.
    assert PROGRAMS[2] not in site.requested
    assert "/login" not in site.requested


def test_crawl_reads_robots_first_waits_and_identifies_itself(tmp_path: Path) -> None:
    site, clock = FakeSite(default_pages()), Clock()
    crawl_programs(polite_for(site, clock), tmp_path)
    assert site.requested[:2] == ["/robots.txt", "/programs-sitemap.xml"]
    assert clock.waits and all(w >= MIN_DELAY_SECONDS for w in clock.waits)
    assert site.user_agents == {USER_AGENT}


def test_crawl_uses_a_robots_group_for_this_crawler(tmp_path: Path) -> None:
    pages = default_pages()
    pages["/robots.txt"] = (
        200,
        "User-agent: *\nDisallow: /\n\n"
        "User-agent: KnowledgeOps-programs-crawler\nAllow: /\nCrawl-delay: 8\n",
    )
    site, clock = FakeSite(pages), Clock()
    report = crawl_programs(polite_for(site, clock), tmp_path)
    assert report.saved == 3  # "closed" is allowed by this group
    assert min(clock.waits) >= 8


def test_crawl_stops_without_robots_or_sitemap(tmp_path: Path) -> None:
    pages = default_pages()
    del pages["/programs-sitemap.xml"]
    with pytest.raises(CrawlStoppedError, match="programs-sitemap"):
        crawl_programs(polite_for(FakeSite(pages), Clock()), tmp_path)
    pages = default_pages()
    del pages["/robots.txt"]
    with pytest.raises(CrawlStoppedError, match="robots"):
        crawl_programs(polite_for(FakeSite(pages), Clock()), tmp_path)


def test_crawl_stops_when_the_site_refuses(tmp_path: Path) -> None:
    pages = default_pages()
    pages[PROGRAMS[1]] = (429, "slow down")
    with pytest.raises(CrawlStoppedError, match="429"):
        crawl_programs(polite_for(FakeSite(pages), Clock()), tmp_path)
    # The page saved before the refusal is kept, so the run can be resumed.
    assert list(load_manifest(tmp_path)) == ["bachelor-of-arts"]


def test_limit_and_resume(tmp_path: Path) -> None:
    first = crawl_programs(
        polite_for(FakeSite(default_pages()), Clock()), tmp_path, limit=1
    )
    assert first.saved == 1
    site = FakeSite(default_pages())
    second = crawl_programs(polite_for(site, Clock()), tmp_path)
    assert (second.saved, second.skipped_existing) == (1, 1)
    assert PROGRAMS[0] not in site.requested  # already saved, not downloaded again
    rows = json.loads((tmp_path / programs_crawler.MANIFEST_NAME).read_text("utf-8"))
    assert [row["slug"] for row in rows] == ["bachelor-of-arts", "master-of-arts"]
