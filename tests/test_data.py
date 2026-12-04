import pytest

from app.extensions import db
from app.models import Course, Meta
from app.services import scraper
from app.services.data_loader import data_status, load_courses, load_sample


def test_sample_loaded_and_labelled(app):
    status = data_status()
    assert status["source"] == "sample"
    assert status["count"] == 53
    assert all(c.code.startswith("SX-") for c in Course.query.all())


def test_reload_is_idempotent(app):
    counts = load_sample()
    assert counts == {"added": 0, "updated": 0, "unchanged": 53}


def test_changed_course_is_updated(app):
    before = int(Meta.get("data_version"))
    c = Course.query.filter_by(code="SX-ICT101").first().as_dict()
    c["credits"] = 6
    counts = load_courses([c], source="sample")
    assert counts["updated"] == 1
    assert db.session.get(Course, Course.query.filter_by(code="SX-ICT101").first().id).credits == 6
    assert int(Meta.get("data_version")) == before + 1


def test_missing_fields_rejected(app):
    with pytest.raises(ValueError):
        load_courses([{"code": "X1", "name": ""}], source="sample")


# --- scraper -------------------------------------------------------------

CHALLENGE = '<html><p id="m">Tarkistetaan selainta</p><script>document.cookie = "_pk_ses=1"</script></html>'

COURSE_HTML = """
<html><body>
<h1>Machine Vision TX00AB12</h1>
<dl>
  <dt>Credits</dt><dd>5 cr</dd>
  <dt>Language of instruction</dt><dd>English</dd>
</dl>
<h2>Objectives</h2><p>Students learn image processing.</p>
<h2>Prerequisites</h2><p>Programming TX00AA01 recommended.</p>
</body></html>
"""


def test_challenge_detection():
    assert scraper.is_challenge(CHALLENGE)
    assert not scraper.is_challenge(COURSE_HTML)


def test_sitemap_filtering():
    xml = (
        "<urlset><url><loc>https://x/88094/en/29/70419?lang=en</loc></url>"
        "<url><loc>https://x/88094/fi/29/70419?lang=fi</loc></url>"
        "<url><loc>https://x/88094/en/29?lang=en</loc></url></urlset>"
    )
    assert scraper.course_urls_from_sitemap(xml) == ["https://x/88094/en/29/70419?lang=en"]


def test_parse_course_page():
    c = scraper.parse_course_page(COURSE_HTML, "https://x/1")
    assert c["code"] == "TX00AB12"
    assert c["name"] == "Machine Vision"
    assert c["credits"] == 5.0
    assert c["language"] == "English"
    assert c["prerequisite_codes"] == ["TX00AA01"]
    assert scraper.parse_course_page("<html><p>hi</p></html>", "u") is None


class FakeResponse:
    def __init__(self, text, status=200):
        self.text, self.status_code = text, status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


class FakeHttp:
    def __init__(self, pages):
        self.pages, self.headers, self.requested = pages, {}, []

    def get(self, url, timeout=None):
        self.requested.append(url)
        for key, resp in self.pages.items():
            if url.endswith(key):
                return resp
        return FakeResponse("", 404)


def make_session(tmp_path, pages):
    return scraper.PoliteSession(delay=0, cache_dir=tmp_path, http=FakeHttp(pages))


def test_scrape_stops_at_browser_check(tmp_path):
    sitemap = "<urlset><url><loc>https://opinto-opas.metropolia.fi/1/en/2/3?lang=en</loc></url></urlset>"
    session = make_session(tmp_path, {
        "/robots.txt": FakeResponse("User-agent: *\nAllow: /\nCrawl-delay: 0\n"),
        "/sitemap.xml": FakeResponse(sitemap),
        "?lang=en": FakeResponse(CHALLENGE),
    })
    result = scraper.scrape(session=session)
    assert result.blocked and result.courses == []
    assert "browser check" in result.message


def test_scrape_respects_robots_disallow(tmp_path):
    session = make_session(tmp_path, {
        "/robots.txt": FakeResponse("User-agent: *\nDisallow: /\n"),
    })
    result = scraper.scrape(session=session)
    assert result.blocked and "disallows" in result.message
    assert session.http.requested == ["https://opinto-opas.metropolia.fi/robots.txt"]


def test_scrape_success_path_and_cache(tmp_path):
    sitemap = "<urlset><url><loc>https://opinto-opas.metropolia.fi/1/en/2/3?lang=en</loc></url></urlset>"
    pages = {
        "/robots.txt": FakeResponse("User-agent: *\nAllow: /\n"),
        "/sitemap.xml": FakeResponse(sitemap),
        "?lang=en": FakeResponse(COURSE_HTML),
    }
    result = scraper.scrape(session=make_session(tmp_path, pages))
    assert not result.blocked and result.courses[0]["code"] == "TX00AB12"
    # Second run is served from the cache: only robots.txt is requested again.
    session = make_session(tmp_path, pages)
    scraper.scrape(session=session)
    assert session.http.requested == ["https://opinto-opas.metropolia.fi/robots.txt"]


def test_scrape_http_403_is_a_block(tmp_path):
    session = make_session(tmp_path, {
        "/robots.txt": FakeResponse("User-agent: *\nAllow: /\n"),
        "/sitemap.xml": FakeResponse("", 403),
    })
    assert scraper.scrape(session=session).blocked
