"""API, OpenAPI docs, English/Finnish interface, security headers, rate limits, retention."""

from datetime import timedelta

import pytest

from app import create_app
from app.config import TestConfig
from app.extensions import db
from app.models import Feedback, QuestionLog, SavedPlan, StaffRequest, utcnow
from app.services import question_log, retention

# --- API -----------------------------------------------------------------


def test_health(client):
    body = client.get("/api/v1/health").get_json()
    assert body["status"] == "ok" and body["courses"] == 53 and body["data"] == "sample"


def test_api_ask_answered(client):
    r = client.post("/api/v1/ask", json={"question": "Which courses teach machine learning?"})
    body = r.get_json()
    assert r.status_code == 200 and body["status"] == "answered"
    assert body["items"][0]["code"] == "SX-DAT210" and body["items"][0]["source"] == "sample"
    assert body["badge"] in ("high", "medium")
    assert QuestionLog.query.count() == 1  # API questions are logged too (anonymously)


def test_api_ask_refused_finnish(client):
    body = client.post("/api/v1/ask", json={"question": "Millainen sää on huomenna Helsingissä?"}).get_json()
    assert body["status"] == "refused" and body["items"] == []
    assert body["contact_url"].endswith("/fi/metropoliasta/yhteystiedot")


def test_api_ask_followup_and_filters(client):
    body = client.post("/api/v1/ask", json={"question": "and its prerequisites?",
                                            "context_code": "SX-DAT220"}).get_json()
    assert body["items"][0]["code"] == "SX-DAT220"
    body = client.post("/api/v1/ask", json={"question": "programming",
                                            "filters": {"programme": "Media and Design"}}).get_json()
    assert all(i["code"].startswith("SX-MED") for i in body["items"])


@pytest.mark.parametrize("payload", [{}, {"question": ""}, {"question": "x" * 501},
                                     {"question": "ok", "filters": {"min_credits": -1}}])
def test_api_ask_validation(client, payload):
    r = client.post("/api/v1/ask", json=payload)
    assert r.status_code == 422 and r.get_json()["code"] == 422


def test_api_courses(client):
    all_courses = client.get("/api/v1/courses").get_json()
    assert len(all_courses) == 53
    finnish = client.get("/api/v1/courses?language=Finnish").get_json()
    assert {c["code"] for c in finnish} == {"SX-NUR140", "SX-GEN102", "SX-GEN110"}
    ranked = client.get("/api/v1/courses?q=video editing").get_json()
    assert ranked[0]["code"] == "SX-MED120"


def test_api_course_detail_and_json_404(client):
    body = client.get("/api/v1/courses/sx-ict101").get_json()
    assert "SX-ICT102" in body["building_on"]
    r = client.get("/api/v1/courses/NOPE1")
    assert r.status_code == 404 and r.is_json and "NOPE1" in r.get_json()["message"]


def test_api_plan(client):
    body = client.post("/api/v1/plan", json={"interests": "web development and databases",
                                             "term": "Autumn", "completed": ["SX-ICT101"]}).get_json()
    assert "SX-ICT120" in [c["code"] for c in body["courses"]]
    assert body["total_credits"] == sum(c["credits"] for c in body["courses"])
    assert client.post("/api/v1/plan", json={"interests": "x", "term": "Winter"}).status_code == 422


def test_openapi_spec_and_docs(client):
    spec = client.get("/api/v1/openapi.json").get_json()
    assert spec["info"]["title"].startswith("Metropolia")
    assert {"/api/v1/ask", "/api/v1/courses", "/api/v1/courses/{code}", "/api/v1/plan",
            "/api/v1/health"} <= set(spec["paths"])
    docs = client.get("/api/v1/docs")
    assert docs.status_code == 200 and b"<script>" not in docs.data  # no inline script
    assert "cdn.jsdelivr.net" in docs.headers["Content-Security-Policy"]


def test_html_errors_stay_html(client):
    r = client.get("/no-such-page")
    assert r.status_code == 404 and r.mimetype == "text/html" and b"Page not found" in r.data


# --- language ------------------------------------------------------------

def test_default_language_follows_browser(client):
    assert b'<html lang="en"' in client.get("/").data
    r = client.get("/", headers={"Accept-Language": "fi-FI,fi;q=0.9"})
    assert b'<html lang="fi"' in r.data and "Opiskelijapalvelujen helpdesk" in r.get_data(as_text=True)


def test_language_switch_is_remembered(client):
    r = client.get("/lang/fi?next=/courses")
    assert r.status_code == 302 and r.headers["Location"].endswith("/courses")
    assert "lang=fi" in r.headers["Set-Cookie"]
    html = client.get("/planner").get_data(as_text=True)
    assert "Opintojen suunnittelija" in html and "In English" in html
    html = client.post("/ask", data={"question": "Mikä on sää huomenna?"}).get_data(as_text=True)
    assert "En ole varma" in html and "/fi/metropoliasta/yhteystiedot" in html
    client.get("/lang/en")
    assert "Study planner" in client.get("/planner").get_data(as_text=True)


@pytest.mark.parametrize("target", ["https://evil.example/", "//evil.example/", "javascript:alert(1)"])
def test_language_switch_cannot_redirect_away(client, target):
    r = client.get("/lang/fi", query_string={"next": target})
    assert r.headers["Location"].endswith("/")
    assert "evil" not in r.headers["Location"]


def test_unknown_language_is_404(client):
    assert client.get("/lang/sv").status_code == 404


def test_every_string_has_both_languages():
    from app.i18n import STRINGS

    for key, pair in STRINGS.items():
        assert len(pair) == 2 and all(pair), key
        assert pair[0].count("{") == pair[1].count("{"), key  # same placeholders


# --- security ------------------------------------------------------------

def test_security_headers(client):
    h = client.get("/").headers
    assert "default-src 'self'" in h["Content-Security-Policy"]
    assert "script-src 'self';" in h["Content-Security-Policy"]  # no inline scripts allowed
    assert h["X-Frame-Options"] == "DENY" and h["X-Content-Type-Options"] == "nosniff"
    assert h["Referrer-Policy"] == "same-origin"


def test_no_inline_scripts_or_styles_in_pages(client):
    client.post("/ask", data={"question": "machine learning"})
    for path in ("/", "/courses", "/course/SX-DAT210", "/compare?code=SX-DAT210&code=SX-DAT220",
                 "/planner", "/about", "/privacy"):
        html = client.get(path).get_data(as_text=True)
        assert "<script>" not in html and " style=" not in html and "onclick" not in html, path


def make(cfg_overrides, embed_cache):
    cfg = type("Cfg", (TestConfig,), dict(cfg_overrides, EMBEDDING_CACHE_DIR=embed_cache))
    app = create_app(cfg)
    ctx = app.app_context()
    ctx.push()
    db.create_all()
    from app.services.data_loader import load_sample

    load_sample()
    return app, ctx


def close(ctx):
    db.session.remove()
    db.drop_all()
    db.engine.dispose()
    ctx.pop()


def test_rate_limit(embed_cache):
    app, ctx = make({"RATELIMIT_ENABLED": True}, embed_cache)
    try:
        c = app.test_client()
        codes = [c.post("/ask", data={"question": "machine learning"}).status_code for _ in range(31)]
        assert codes[:30] == [200] * 30 and codes[30] == 429
        r = c.post("/api/v1/ask", json={"question": "x"})
        for _ in range(30):
            r = c.post("/api/v1/ask", json={"question": "machine learning"})
        assert r.status_code == 429 and r.is_json
        assert [c.post("/staff/login", data={"password": "no"}).status_code for _ in range(11)][-1] == 429
    finally:
        close(ctx)


def test_api_works_with_csrf_on(embed_cache):
    app, ctx = make({"WTF_CSRF_ENABLED": True}, embed_cache)
    try:
        c = app.test_client()
        assert c.post("/api/v1/ask", json={"question": "machine learning"}).status_code == 200
        assert c.post("/ask", data={"question": "machine learning"}).status_code == 400
    finally:
        close(ctx)


# --- privacy -------------------------------------------------------------

def test_privacy_page(client):
    html = client.get("/privacy").get_data(as_text=True)
    assert "180 days" in html and "No IP address" in html


def test_retention_purge(app, client):
    client.post("/ask", data={"question": "Is there a course on blockchain?"})
    old = QuestionLog.query.one()
    question_log.add_feedback(old, True, "ok")
    question_log.send_to_staff(old)
    db.session.add(SavedPlan(token="oldplan", term="Autumn", codes_json='["SX-ICT101"]',
                             created_at=utcnow() - timedelta(days=400)))
    db.session.commit()
    client.post("/ask", data={"question": "machine learning"})  # a fresh one stays
    for obj in (old, StaffRequest.query.one()):
        obj.created_at = utcnow() - timedelta(days=200)
    db.session.commit()

    counts = retention.purge()
    assert counts == {"staff_requests": 1, "questions": 1, "plans": 1}
    assert QuestionLog.query.count() == 1 and Feedback.query.count() == 0
    assert SavedPlan.query.count() == 0
    assert retention.purge_if_due() is None  # already ran today
