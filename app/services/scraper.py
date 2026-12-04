"""Polite scraper for the public study guide.

Rules it follows: reads robots.txt and obeys it (including Crawl-delay), waits
between requests, sends a descriptive User-Agent, caches every page on disk,
and stops at the first sign that the site does not want automated clients.

Status (checked 2026-12-04): robots.txt allows crawling with a 10 s delay and
the sitemap is public, but every course page answers with a JavaScript
browser check ("Tarkistetaan selainta"). The scraper does not try to get
around that check. It reports the block, and the app falls back to the
labelled sample dataset. The page parser below is therefore written against
the field names the study guide shows, but it has NOT been tested on live
course pages.
"""

import hashlib
import logging
import re
import time
import urllib.robotparser
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from ..config import BASE_DIR, STUDY_GUIDE_URL

log = logging.getLogger("studyguide.scraper")

USER_AGENT = (
    "MetropoliaStudyGuideAssistant/1.0 (student coding assignment; "
    "polite crawler, obeys robots.txt and Crawl-delay)"
)
CACHE_DIR = BASE_DIR / "data" / "cache"
CACHE_MAX_AGE = 24 * 3600
MIN_DELAY = 10.0

# Signs of the JavaScript browser check served instead of real pages.
CHALLENGE_MARKERS = ("Tarkistetaan selainta", "_pk_ses=", "Sivusto vaatii JavaScriptin")


class ScrapeBlocked(Exception):
    """The site answered with a bot check or refused access."""


@dataclass
class ScrapeResult:
    courses: list
    pages_fetched: int
    blocked: bool
    message: str


class PoliteSession:
    def __init__(self, base_url=STUDY_GUIDE_URL, delay=MIN_DELAY, cache_dir=CACHE_DIR,
                 http=None):
        self.base_url = base_url
        self.http = http or requests.Session()
        self.http.headers["User-Agent"] = USER_AGENT
        self.cache_dir = Path(cache_dir)
        self.delay = delay
        self._last = 0.0
        self.robots = urllib.robotparser.RobotFileParser()
        self.pages_fetched = 0

    def load_robots(self):
        url = urljoin(self.base_url, "/robots.txt")
        resp = self.http.get(url, timeout=20)
        if resp.status_code >= 400:
            # No robots.txt: be conservative and keep our own delay.
            self.robots.parse([])
            return
        self.robots.parse(resp.text.splitlines())
        crawl_delay = self.robots.crawl_delay(USER_AGENT)
        if crawl_delay:
            self.delay = max(self.delay, float(crawl_delay))
        log.info("robots.txt read", extra={"fields": {"delay": self.delay}})

    def allowed(self, url):
        return self.robots.can_fetch(USER_AGENT, url)

    def get(self, url, use_cache=True):
        if not self.allowed(url):
            raise PermissionError(f"robots.txt disallows {url}")
        cache_file = self.cache_dir / (hashlib.sha1(url.encode()).hexdigest() + ".html")
        if use_cache and cache_file.exists() and time.time() - cache_file.stat().st_mtime < CACHE_MAX_AGE:
            return cache_file.read_text(encoding="utf-8")
        wait = self.delay - (time.monotonic() - self._last)
        if wait > 0:
            time.sleep(wait)
        resp = self.http.get(url, timeout=30)
        self._last = time.monotonic()
        self.pages_fetched += 1
        if resp.status_code in (401, 403, 429, 503):
            raise ScrapeBlocked(f"HTTP {resp.status_code} for {url}")
        resp.raise_for_status()
        text = resp.text
        if is_challenge(text):
            raise ScrapeBlocked("the study guide answered with a JavaScript browser check")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(text, encoding="utf-8")
        return text


def is_challenge(html):
    return any(marker in html for marker in CHALLENGE_MARKERS)


def course_urls_from_sitemap(xml_text, lang="en"):
    """English course page URLs: /<curriculum>/<lang>/<programme>/<course>?lang=en"""
    urls = re.findall(r"<loc>([^<]+)</loc>", xml_text)
    result = []
    for url in urls:
        parsed = urlparse(url)
        parts = [p for p in parsed.path.split("/") if p]
        if f"lang={lang}" in parsed.query and len(parts) == 4 and parts[1] == lang:
            result.append(url)
    return result


FIELD_LABELS = {
    "objectives": ("objectives", "learning outcomes"),
    "content": ("content",),
    "prerequisites_text": ("prerequisites", "prerequisite"),
    "assessment": ("assessment", "evaluation", "assessment criteria"),
    "language": ("language of instruction", "teaching language"),
    "credits": ("credits", "scope", "ects"),
    "term": ("timing", "term", "semester"),
    "programme": ("degree programme", "curriculum"),
}
CODE_IN_TITLE = re.compile(r"\b([A-Z]{2,}[0-9A-Z-]{3,})\b")


def parse_course_page(html, url, checked_at=None):
    """Read a rendered course page into a course dict, or None if it is not one.

    Not verified against live pages (they are behind the browser check).
    """
    soup = BeautifulSoup(html, "html.parser")
    title = soup.find("h1")
    if not title:
        return None
    title_text = " ".join(title.get_text(" ").split())
    code_match = CODE_IN_TITLE.search(title_text)
    if not code_match:
        return None
    data = {"code": code_match.group(1), "name": CODE_IN_TITLE.sub("", title_text).strip(" -,:"),
            "url": url}
    for heading in soup.find_all(["h2", "h3", "dt", "th"]):
        label = heading.get_text(" ").strip().lower().rstrip(":")
        for field, names in FIELD_LABELS.items():
            if label in names and field not in data:
                value = heading.find_next_sibling(["p", "div", "dd", "td", "ul"])
                if value:
                    data[field] = " ".join(value.get_text(" ").split())
    if "credits" in data:
        number = re.search(r"\d+(?:[.,]\d+)?", data["credits"])
        data["credits"] = float(number.group().replace(",", ".")) if number else None
    data["prerequisite_codes"] = sorted(set(CODE_IN_TITLE.findall(data.get("prerequisites_text", ""))))
    return data


def scrape(max_pages=50, delay=MIN_DELAY, session=None):
    """Try the live site. Never raises for a block; returns what happened."""
    session = session or PoliteSession(delay=delay)
    try:
        session.load_robots()
        sitemap_url = urljoin(STUDY_GUIDE_URL, "/sitemap.xml")
        sitemap = session.get(sitemap_url, use_cache=True)
        urls = course_urls_from_sitemap(sitemap)
        log.info("sitemap read", extra={"fields": {"course_urls": len(urls)}})
        courses = []
        for url in urls[:max_pages]:
            course = parse_course_page(session.get(url), url)
            if course:
                courses.append(course)
        return ScrapeResult(courses, session.pages_fetched, False,
                            f"fetched {session.pages_fetched} pages, parsed {len(courses)} courses")
    except ScrapeBlocked as exc:
        log.warning("scrape blocked: %s", exc)
        return ScrapeResult([], session.pages_fetched, True, f"blocked: {exc}")
    except (requests.RequestException, PermissionError) as exc:
        log.warning("scrape failed: %s", exc)
        return ScrapeResult([], session.pages_fetched, True, f"failed: {exc}")
