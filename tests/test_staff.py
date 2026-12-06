"""Feedback, send-to-staff, admin login, dashboard, review queue, CSV export."""

import re

import pytest

from app import create_app
from app.config import TestConfig
from app.extensions import db
from app.models import Feedback, QuestionLog, StaffRequest
from app.services.privacy import scrub


def ask(client, q):
    r = client.post("/ask", data={"question": q})
    m = re.search(r'name="log_id" value="([^"]+)"', r.get_data(as_text=True))
    return m.group(1) if m else None


def login(client, password="test-password"):
    return client.post("/staff/login", data={"password": password})


# --- privacy -------------------------------------------------------------

@pytest.mark.parametrize("raw,expected", [
    ("mail me at anna.k@metropolia.fi please", "mail me at [email] please"),
    ("call +358 40 123 4567", "call [phone]"),
    ("my id is 010203A123B", "my id is [id]"),
    ("student number 2214567", "student number [number]"),
    ("see https://example.com/x?a=1", "see [link]"),
    ("SX-ICT101 is 5 credits", "SX-ICT101 is 5 credits"),
])
def test_scrub(raw, expected):
    assert scrub(raw) == expected


# --- logging and feedback ------------------------------------------------

def test_questions_are_logged_anonymously(client):
    ask(client, "Which courses teach machine learning? my email is x@y.fi")
    log = QuestionLog.query.one()
    assert log.status == "answered" and log.top_code == "SX-DAT210"
    assert "[email]" in log.question and "x@y.fi" not in log.question
    # Nothing that identifies the person is stored.
    columns = {c.name for c in QuestionLog.__table__.columns}
    assert not columns & {"ip", "ip_address", "user_agent", "session_id", "user_id"}


def test_feedback(client):
    log_id = ask(client, "Which courses teach machine learning?")
    r = client.post("/feedback", data={"log_id": log_id, "helpful": "no",
                                       "comment": "wrong course, mail me a@b.fi"})
    assert r.status_code == 303
    fb = Feedback.query.one()
    assert fb.helpful is False and "[email]" in fb.comment
    assert "Thanks for the feedback" in client.get("/").get_data(as_text=True)


def test_feedback_validation(client):
    log_id = ask(client, "machine learning")
    assert client.post("/feedback", data={"log_id": "nope", "helpful": "yes"}).status_code == 404
    assert client.post("/feedback", data={"log_id": log_id, "helpful": "maybe"}).status_code == 400


def test_send_to_staff_from_refusal(client):
    r = client.post("/ask", data={"question": "Is there a course on blockchain?"})
    html = r.get_data(as_text=True)
    assert "Send this question to staff" in html
    log_id = re.search(r'name="log_id" value="([^"]+)"', html).group(1)
    r = client.post("/send-to-staff", data={"log_id": log_id}, follow_redirects=True)
    assert "they cannot reply to you" in r.get_data(as_text=True)
    assert StaffRequest.query.one().question == "Is there a course on blockchain?"
    client.post("/send-to-staff", data={"log_id": log_id})
    assert StaffRequest.query.count() == 1  # no duplicates


# --- admin ---------------------------------------------------------------

def test_admin_pages_need_login(client):
    for path in ("/staff/", "/staff/queue", "/staff/export.csv"):
        r = client.get(path)
        assert r.status_code == 302 and "/staff/login" in r.headers["Location"]


def test_login_wrong_and_right(client):
    assert login(client, "wrong").status_code == 401
    r = login(client)
    assert r.status_code == 302 and r.headers["Location"].endswith("/staff/")
    page = client.get("/staff/")
    assert page.status_code == 200 and b"Dashboard" in page.data
    assert page.headers["Cache-Control"] == "no-store"


def test_login_next_cannot_leave_admin(client):
    r = client.post("/staff/login?next=https://evil.example/", data={"password": "test-password"})
    assert r.headers["Location"].endswith("/staff/")
    r = client.post("/staff/login?next=/staff/queue", data={"password": "test-password"})
    assert r.headers["Location"].endswith("/staff/queue")


def test_logout(client):
    login(client)
    client.post("/staff/logout")
    assert client.get("/staff/").status_code == 302


def test_password_is_hashed_not_kept_plain(app):
    assert "ADMIN_PASSWORD" not in app.config
    assert app.config["ADMIN_PASSWORD_HASH"].startswith(("scrypt:", "pbkdf2:"))


def test_admin_disabled_without_password(embed_cache):
    class NoAdmin(TestConfig):
        ADMIN_PASSWORD = None
        EMBEDDING_CACHE_DIR = embed_cache

    app = create_app(NoAdmin)
    with app.app_context():
        db.create_all()
        r = app.test_client().post("/staff/login", data={"password": ""})
        assert r.status_code == 401 and b"not configured" in r.data
        db.session.remove()
        db.drop_all()
        db.engine.dispose()


def test_dashboard_numbers(client):
    for q in ("Which courses teach machine learning?", "machine learning courses",
              "Is there a course on blockchain?", "is there a course on blockchain",
              "What is the weather tomorrow?"):
        ask(client, q)
    log_id = QuestionLog.query.first().public_id
    client.post("/feedback", data={"log_id": log_id, "helpful": "yes"})
    login(client)
    html = client.get("/staff/?days=all").get_data(as_text=True)
    assert re.search(r'stat-value">5<', html)          # questions
    assert re.search(r'stat-value">60 %<', html)       # 3 of 5 refused
    assert "Machine Learning" in html                  # top topic
    assert re.search(r"<td>Is there a course on blockchain\?</td><td>2</td>", html)  # biggest gap
    assert re.search(r'stat-value">100 %<', html)      # helpful rate


def test_review_queue_resolve_with_note(client):
    log_id = ask(client, "Is there a course on blockchain?")
    client.post("/send-to-staff", data={"log_id": log_id})
    item = StaffRequest.query.one()
    login(client)
    assert "blockchain" in client.get("/staff/queue").get_data(as_text=True)
    r = client.post(f"/staff/queue/{item.id}", data={"action": "resolve", "note": "Not offered."})
    assert r.status_code == 302
    db.session.refresh(item)
    assert item.status == "resolved" and item.staff_note == "Not offered." and item.resolved_at
    assert "blockchain" not in client.get("/staff/queue?show=open").get_data(as_text=True)
    client.post(f"/staff/queue/{item.id}", data={"action": "reopen", "note": "Not offered."})
    db.session.refresh(item)
    assert item.status == "open" and item.resolved_at is None


def test_csv_export(client):
    ask(client, "=HYPERLINK('x') machine learning")
    ask(client, "Which courses teach machine learning?")
    login(client)
    r = client.get("/staff/export.csv")
    assert r.mimetype == "text/csv"
    lines = r.get_data(as_text=True).splitlines()
    assert lines[0].startswith("date,question,language")
    assert len(lines) == 3
    assert "'=HYPERLINK" in lines[1]  # formula neutralised


def test_csrf_is_enforced_when_enabled(embed_cache):
    class WithCsrf(TestConfig):
        WTF_CSRF_ENABLED = True
        EMBEDDING_CACHE_DIR = embed_cache

    app = create_app(WithCsrf)
    with app.app_context():
        db.create_all()
        c = app.test_client()
        assert c.post("/staff/login", data={"password": "test-password"}).status_code == 400
        page = c.get("/staff/login").get_data(as_text=True)
        token = re.search(r'name="csrf_token" value="([^"]+)"', page).group(1)
        r = c.post("/staff/login", data={"password": "test-password", "csrf_token": token})
        assert r.status_code == 302
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
