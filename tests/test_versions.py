"""Versioned data, staged refreshes, diffs and the staff data pages."""

import io
import json

from app.config import BASE_DIR
from app.extensions import db
from app.models import Course, CourseVersion, Meta, ScrapeRun
from app.services import data_loader, refresh, scraper
from app.services.diff import field_diffs, word_diff
from app.services.engine import get_engine

UPDATE_FILE = BASE_DIR / "data" / "sample_update_example.json"


def update_records():
    return json.loads(UPDATE_FILE.read_text(encoding="utf-8"))["courses"]


def login(client):
    client.post("/admin/login", data={"password": "test-password"})


def test_trusted_load_records_history(app):
    assert CourseVersion.query.filter_by(status="approved", change="added").count() == 53
    c = Course.query.filter_by(code="SX-ICT101").first().as_dict()
    c["credits"] = 6
    data_loader.load_courses([c], source="sample")
    v = CourseVersion.query.filter_by(code="SX-ICT101", change="updated").one()
    assert v.status == "approved" and v.previous["credits"] == 5 and v.data["credits"] == 6


def test_staging_does_not_change_live_data(app):
    before = Meta.get("data_version")
    run = refresh.refresh_from_records(update_records(), "import", full_snapshot=False)
    assert run.status == "done"
    assert (run.added, run.changed, run.removed, run.unchanged) == (1, 2, 0, 0)
    assert Course.query.filter_by(code="SX-DAT250").first() is None
    assert "gradient boosting" not in Course.query.filter_by(code="SX-DAT210").first().content
    assert Meta.get("data_version") == before
    assert CourseVersion.query.filter_by(status="pending").count() == 3


def test_same_change_is_not_queued_twice(app):
    refresh.refresh_from_records(update_records(), "import", full_snapshot=False)
    run = refresh.refresh_from_records(update_records(), "import", full_snapshot=False)
    assert CourseVersion.query.filter_by(status="pending").count() == 3
    assert (run.added, run.changed) == (0, 0)


def test_unchanged_courses_get_a_new_checked_date(app):
    course = Course.query.filter_by(code="SX-ICT101").first()
    old = course.last_checked
    run = refresh.refresh_sample()
    assert run.unchanged == 53 and run.added == run.changed == run.removed == 0
    assert course.last_checked > old


def test_full_snapshot_detects_removed_courses(app):
    records = [c for c in data_loader.read_sample() if c["code"] != "SX-GEN110"]
    run = refresh.refresh_from_records(records, "import", full_snapshot=True)
    assert run.removed == 1
    v = CourseVersion.query.filter_by(status="pending", change="removed").one()
    assert v.code == "SX-GEN110"


def test_approve_applies_and_reindexes(app):
    refresh.refresh_from_records(update_records(), "import", full_snapshot=False)
    engine_before = get_engine()
    new = CourseVersion.query.filter_by(code="SX-DAT250", status="pending").one()
    data_loader.approve(new)
    course = Course.query.filter_by(code="SX-DAT250").one()
    assert course.source == "scraped"  # imported data counts as real data
    engine = get_engine()
    assert engine is not engine_before
    assert engine.search("EU AI Act", k=1)[0].course["code"] == "SX-DAT250"


def test_approve_removal_and_reject(app):
    records = [c for c in data_loader.read_sample() if c["code"] != "SX-GEN110"]
    refresh.refresh_from_records(records, "import", full_snapshot=True)
    data_loader.approve(CourseVersion.query.filter_by(change="removed", status="pending").one())
    assert Course.query.filter_by(code="SX-GEN110").first() is None

    refresh.refresh_from_records(update_records(), "import", full_snapshot=False)
    v = CourseVersion.query.filter_by(code="SX-ICT131", status="pending").one()
    data_loader.reject(v)
    assert v.status == "rejected"
    assert "SX-ICT120" not in Course.query.filter_by(code="SX-ICT131").one().prerequisite_codes


def test_bad_import_fails_cleanly(app):
    run = refresh.refresh_from_records([{"code": "X1"}], "import", full_snapshot=False)
    assert run.status == "failed" and "missing" in run.message
    assert CourseVersion.query.filter_by(status="pending").count() == 0


def test_word_diff_marks_and_escapes():
    html = str(word_diff("trees and forests", "trees, forests and <script>"))
    assert "<del>" in html and "<ins>" in html
    assert "<script>" not in html and "&lt;script&gt;" in html


def test_field_diffs_lists_only_changes():
    old = {"name": "A", "credits": 5.0, "prerequisite_codes": ["X1"]}
    new = {"name": "A", "credits": 6.0, "prerequisite_codes": ["X1", "X2"]}
    assert [d["field"] for d in field_diffs(old, new)] == ["credits", "prerequisite_codes"]


# --- live scrape (scraper replaced with a fake) --------------------------

def fake_scrape(result):
    def _scrape(max_pages=50, **kw):
        return result
    return _scrape


def test_live_scrape_blocked(app, monkeypatch):
    monkeypatch.setattr(scraper, "scrape", fake_scrape(
        scraper.ScrapeResult([], 1, True, "blocked: the study guide answered with a browser check")))
    run = refresh.start_live_scrape(background=False)
    db.session.refresh(run)
    assert run.status == "blocked" and "browser check" in run.message


def test_live_scrape_success_is_staged(app, monkeypatch):
    monkeypatch.setattr(scraper, "scrape", fake_scrape(
        scraper.ScrapeResult(update_records(), 3, False, "fetched 3 pages, parsed 3 courses")))
    run = refresh.start_live_scrape(background=False)
    db.session.refresh(run)
    assert run.status == "done" and run.added == 1 and run.changed == 2
    assert CourseVersion.query.filter_by(status="pending", source="live").count() == 3


# --- admin pages ---------------------------------------------------------

def test_data_pages_need_login(client):
    assert client.get("/admin/data").status_code == 302
    assert client.post("/admin/data/refresh", data={"source": "sample"}).status_code == 302


def test_import_review_approve_flow(client):
    login(client)
    r = client.post("/admin/data/refresh", data={
        "source": "import", "file": (io.BytesIO(UPDATE_FILE.read_bytes()), "update.json")},
        content_type="multipart/form-data", follow_redirects=True)
    html = r.get_data(as_text=True)
    assert "1 new, 2 changed" in html
    assert "Waiting for review (3)" in html

    v = CourseVersion.query.filter_by(code="SX-DAT210", status="pending").one()
    page = client.get(f"/admin/data/change/{v.id}").get_data(as_text=True)
    assert "<ins>" in page and "gradient" in page

    client.post(f"/admin/data/change/{v.id}", data={"action": "approve"})
    assert "gradient boosting" in Course.query.filter_by(code="SX-DAT210").one().content
    assert "gradient boosting" in client.get("/course/SX-DAT210").get_data(as_text=True)

    client.post("/admin/data/approve-all")
    assert CourseVersion.query.filter_by(status="pending").count() == 0
    hist = client.get("/admin/data/course/SX-DAT210").get_data(as_text=True)
    assert hist.count("approved") >= 2
    # The file says {"sample": true}, so the approved courses are still labelled sample data.
    assert Course.query.filter_by(code="SX-DAT250").one().source == "sample"
    assert "54 invented courses" in client.get("/").get_data(as_text=True)


def test_import_without_sample_flag_counts_as_real_data(client):
    login(client)
    real = [dict(update_records()[2], code="TX00AB12")]
    client.post("/admin/data/refresh", data={
        "source": "import", "file": (io.BytesIO(json.dumps({"courses": real}).encode()), "r.json")},
        content_type="multipart/form-data")
    client.post("/admin/data/approve-all")
    assert Course.query.filter_by(code="TX00AB12").one().source == "scraped"
    html = client.get("/").get_data(as_text=True)
    assert "of which 53 are labelled" in html and "partly invented" in html


def test_import_rejects_bad_files(client):
    login(client)
    r = client.post("/admin/data/refresh", data={
        "source": "import", "file": (io.BytesIO(b"not json"), "x.json")},
        content_type="multipart/form-data", follow_redirects=True)
    assert "Could not read that file" in r.get_data(as_text=True)
    assert ScrapeRun.query.count() == 0


def test_live_scrape_from_admin_page(client, monkeypatch):
    class InlineThread:
        def __init__(self, target, **kw):
            self.target = target

        def start(self):
            self.target()

    monkeypatch.setattr(refresh.threading, "Thread", InlineThread)
    monkeypatch.setattr(scraper, "scrape", fake_scrape(
        scraper.ScrapeResult([], 1, True, "blocked: HTTP 403 for sitemap")))
    login(client)
    html = client.post("/admin/data/refresh", data={"source": "live"},
                       follow_redirects=True).get_data(as_text=True)
    assert "Live re-scrape started" in html
    assert "blocked" in html and "HTTP 403" in html


def test_last_checked_table(client):
    login(client)
    html = client.get("/admin/data").get_data(as_text=True)
    assert "When each course was last checked" in html
    assert html.count("/admin/data/course/") == 53
