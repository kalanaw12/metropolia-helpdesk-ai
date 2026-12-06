"""Student requests: login, My requests, timeline, replies, attachments, notifications, rating."""

import io

from app.extensions import db
from app.models import Attachment, Notification, StaffRequest
from app.services.accounts import ensure_demo_accounts
from tests.test_helpdesk import GOOD, FakeGemini, use

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
PDF = b"%PDF-1.7\n" + b"0" * 100


def login(client, email="student@demo", password="demo123"):
    return client.post("/login", data={"email": email, "password": password})


def new_request(client, message="My student card does not open the library door", files=None):
    data = {"name": "Aino Student", "email": "aino@student.example", "category": "Library", "message": message}
    if files:
        data["files"] = files
    return client.post("/request", data=data, content_type="multipart/form-data")


def test_demo_accounts_and_login(app, client):
    ensure_demo_accounts()
    assert login(client, password="wrong").status_code == 401
    r = login(client)
    assert r.status_code == 303 and r.headers["Location"].endswith("/requests")
    assert "Aino Student" in client.get("/requests").get_data(as_text=True)


def test_passwords_are_hashed(app):
    from app.models import User
    ensure_demo_accounts()
    user = User.query.filter_by(email="student@demo").one()
    assert user.password_hash != "demo123" and user.password_hash.startswith(("scrypt:", "pbkdf2:"))


def test_my_requests_needs_login(client):
    r = client.get("/requests")
    assert r.status_code == 302 and "/login" in r.headers["Location"]


def test_request_with_attachments_shows_in_my_requests(app, client):
    ensure_demo_accounts()
    login(client)
    r = new_request(client, files=[(io.BytesIO(PNG), "error screen.png"), (io.BytesIO(PDF), "../../etc/passwd.pdf")])
    assert r.status_code == 303
    req = StaffRequest.query.one()
    assert req.user.email == "student@demo" and len(req.attachments) == 2
    names = sorted(a.filename for a in req.attachments)
    assert names == ["error_screen.png", "etc_passwd.pdf"]  # safe filenames
    page = client.get("/requests").get_data(as_text=True)
    assert req.ref in page and "Sent" in page
    detail = client.get(f"/requests/{req.id}").get_data(as_text=True)
    assert "error_screen.png" in detail
    att = Attachment.query.filter_by(mime="image/png").one()
    r = client.get(f"/attachments/{att.id}")
    assert r.status_code == 200 and r.data == PNG and r.headers["X-Content-Type-Options"] == "nosniff"


def test_attachments_are_checked(app, client):
    r = new_request(client, files=[(io.BytesIO(b"MZ\x90\x00 an exe"), "photo.png")])
    assert r.status_code == 400 and StaffRequest.query.count() == 0
    big = PNG + b"\x00" * (5 * 1024 * 1024)
    assert new_request(client, files=[(io.BytesIO(big), "big.png")]).status_code == 400
    four = [(io.BytesIO(PNG), f"{i}.png") for i in range(4)]
    assert new_request(client, files=four).status_code == 400


def test_other_students_cannot_see_a_ticket(app, client):
    ensure_demo_accounts()
    login(client)
    new_request(client, files=[(io.BytesIO(PNG), "a.png")])
    req = StaffRequest.query.one()
    att = req.attachments[0]
    client.post("/logout")
    login(client, "student2@demo")
    assert client.get(f"/requests/{req.id}").status_code == 404
    assert client.get(f"/attachments/{att.id}").status_code == 404


def test_staff_reply_status_and_notifications(app, client):
    ensure_demo_accounts()
    login(client)
    new_request(client)
    req = StaffRequest.query.one()
    client.post("/logout")
    login(client, "staff@demo")
    r = client.post(f"/staff/tickets/{req.id}",
                    data={"message": "Please visit the info desk.", "status": "in_progress"})
    assert r.status_code == 303
    client.post(f"/staff/tickets/{req.id}", data={"message": "", "status": "resolved"})
    db.session.refresh(req)
    assert req.status == "resolved" and req.first_reply_at is not None
    assert [m.kind for m in req.messages] == ["message", "status", "status"]
    client.post("/logout")
    login(client)
    assert client.get("/notifications/count").get_json()["unread"] == 2
    detail = client.get(f"/requests/{req.id}").get_data(as_text=True)
    assert "Please visit the info desk." in detail and "Solved" in detail
    assert Notification.query.filter_by(read=False).count() == 0  # opening the ticket reads them


def test_student_reply_reopens_and_rating(app, client):
    ensure_demo_accounts()
    login(client)
    new_request(client)
    req = StaffRequest.query.one()
    req.status = "resolved"
    db.session.commit()
    assert client.post(f"/requests/{req.id}/rate", data={"rating": "4", "comment": "Quick help"}).status_code == 303
    assert (req.staff_rating, req.staff_rating_comment) == (4, "Quick help")
    r = client.post(f"/requests/{req.id}/reply", data={"message": "It broke again"}, content_type="multipart/form-data")
    assert r.status_code == 303
    db.session.refresh(req)
    assert req.status == "open" and req.messages[0].body == "It broke again"


def test_similar_solved_questions(app, client):
    items = client.get("/requests/similar?q=I forgot my password and cannot log in").get_json()["items"]
    assert items and "password" in items[0]["q"].lower()
    assert client.get("/requests/similar?q=hi").get_json()["items"] == []


def test_chat_escalation_links_to_the_ticket(app, client):
    ensure_demo_accounts()
    use(app, FakeGemini(GOOD))
    login(client)
    data = client.post("/chat/escalate", json={"name": "Aino", "email": "aino@student.example",
                                               "history": [{"role": "user", "text": "My grade is missing"}]}).get_json()
    req = StaffRequest.query.one()
    assert data["url"] == f"/requests/{req.id}" and req.user.email == "student@demo"
    assert req.ref in data["message"]


def test_retention_removes_old_requests_with_timeline_and_files(app, client):
    import os
    from datetime import timedelta

    from app.models import TicketMessage, utcnow
    from app.services import retention, tickets

    ensure_demo_accounts()
    login(client)
    new_request(client, files=[(io.BytesIO(PNG), "old.png")])
    req = StaffRequest.query.one()
    tickets.add_message(req, "staff", "Sara", "Reply")
    req.created_at = utcnow() - timedelta(days=app.config["RETENTION_DAYS"] + 1)
    db.session.commit()
    path = tickets.attachment_path(req.attachments[0])
    assert os.path.exists(path)
    assert retention.purge()["staff_requests"] == 1
    assert StaffRequest.query.count() == 0 and TicketMessage.query.count() == 0 and Attachment.query.count() == 0
    assert not os.path.exists(path)
