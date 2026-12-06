"""Staff side: analytics, queue filters and search, AI-suggested reply, assignment, FAQ editing, CSV."""

from app.extensions import db
from app.models import FaqEntry, QuestionLog, StaffRequest, User
from app.services import helpdesk, question_log
from app.services.accounts import ensure_demo_accounts
from tests.test_helpdesk import GOOD, FakeGemini, use
from tests.test_requests import login


def staff_login(client):
    ensure_demo_accounts()
    login(client, "staff@demo")


def make_ticket(question="My grade is missing", category="Study Affairs", priority="normal", name="Aino"):
    return question_log.create_request(name=name, email="aino@student.example", category=category,
                                       message=question, source="form", priority=priority)


def test_staff_account_opens_dashboard_with_charts(app, client):
    staff_login(client)
    html = client.get("/staff/").get_data(as_text=True)
    assert "AI solve rate" in html and 'id="chart-daily"' in html and "vendor/chart.umd.min.js" in html
    assert client.get("/static/vendor/chart.umd.min.js").status_code == 200


def test_students_cannot_open_staff_pages(app, client):
    ensure_demo_accounts()
    login(client)
    assert client.get("/staff/").status_code == 302
    assert client.get("/staff/faq").status_code == 302


def test_queue_filters_and_search(app, client):
    staff_login(client)
    a = make_ticket("Wifi does not work", "IT", "high")
    b = make_ticket("Library card lost", "Library", "low")
    b.status = "resolved"
    db.session.commit()
    page = client.get("/staff/queue").get_data(as_text=True)
    assert a.ref in page and b.ref not in page  # default: sent + in progress
    assert b.ref in client.get("/staff/queue?show=resolved").get_data(as_text=True)
    page = client.get("/staff/queue?show=all&category=IT").get_data(as_text=True)
    assert a.ref in page and b.ref not in page
    assert b.ref in client.get("/staff/queue?show=all&priority=low").get_data(as_text=True)
    assert a.ref in client.get(f"/staff/queue?show=all&q={a.ref}").get_data(as_text=True)
    assert a.ref in client.get("/staff/queue?show=all&q=wifi").get_data(as_text=True)


def test_assign_ticket(app, client):
    staff_login(client)
    req = make_ticket()
    client.post(f"/staff/tickets/{req.id}/assign", data={"assigned_to": "me"})
    db.session.refresh(req)
    assert req.assigned_to.email == "staff@demo"
    assert req.ref in client.get("/staff/queue?assigned=me").get_data(as_text=True)
    other = User.query.filter_by(email="staff2@demo").one()
    client.post(f"/staff/tickets/{req.id}/assign", data={"assigned_to": str(other.id)})
    db.session.refresh(req)
    assert req.assigned_to_id == other.id
    student = User.query.filter_by(email="student@demo").one()
    assert client.post(f"/staff/tickets/{req.id}/assign", data={"assigned_to": str(student.id)}).status_code == 400


def test_ai_suggested_reply(app, client):
    staff_login(client)
    req = make_ticket("I forgot my password")
    use(app, FakeGemini({"reply": "Hi Aino, reset it at the password service. Best regards, Helpdesk"}))
    page = client.post(f"/staff/tickets/{req.id}/suggest").get_data(as_text=True)
    assert "reset it at the password service" in page and "Drafted by the AI" in page
    use(app, None)
    page = client.post(f"/staff/tickets/{req.id}/suggest").get_data(as_text=True)
    assert "closest FAQ answer" in page and "password reset service" in page


def test_faq_editing_changes_the_assistant(app, client):
    staff_login(client)
    assert len(helpdesk.load_faq()) == 20  # the sample FAQ
    r = client.post("/staff/faq/new", data={"category": "IT", "q": "How do I print on campus?",
                                            "a": "Send the file to the campus print queue and log in at any printer."})
    assert r.status_code == 303 and FaqEntry.query.count() == 21
    assert any(i["q"] == "How do I print on campus?" for i in helpdesk.load_faq())
    fake = FakeGemini(GOOD)
    use(app, fake)
    client.post("/chat/message", json={"message": "printing?"})
    assert "How do I print on campus?" in fake.streams[0][0]  # the system prompt has the new entry
    entry = FaqEntry.query.filter_by(q="How do I print on campus?").one()
    client.post(f"/staff/faq/{entry.id}/delete")
    assert not any(i["q"] == "How do I print on campus?" for i in helpdesk.load_faq())
    assert client.post("/staff/faq/new", data={"category": "Nope", "q": "x", "a": "y"}).status_code == 400


def test_unanswered_list_links_to_add_to_faq(app, client):
    staff_login(client)
    use(app, None)
    client.post("/chat/message", json={"message": "Where can I park my bike overnight?"})
    assert QuestionLog.query.filter_by(source="chat").count() == 1
    page = client.get("/staff/unanswered").get_data(as_text=True)
    assert "Where can I park my bike overnight?" in page and "/staff/faq/new?q=" in page


def test_csv_reports(app, client):
    staff_login(client)
    make_ticket("=cmd|' /C calc'!A0")
    r = client.get("/staff/export/tickets.csv")
    assert r.mimetype == "text/csv" and "HD-00001" in r.get_data(as_text=True)
    assert "'=cmd" in r.get_data(as_text=True)  # no spreadsheet formulas
    a = client.get("/staff/export/analytics.csv").get_data(as_text=True)
    assert a.startswith("metric,value") and "ai_solve_rate" in a
    assert StaffRequest.query.count() == 1
