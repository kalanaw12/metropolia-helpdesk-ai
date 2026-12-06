"""Account and trust: staff login with an account, profile, data download, deleting chats and the account."""

import io

from app.models import PlannedCourse, StaffRequest, User
from app.services.accounts import ensure_demo_accounts
from tests.test_requests import PNG, login, new_request


def test_staff_login_with_account_and_shared_password(app, client):
    ensure_demo_accounts()
    r = client.post("/staff/login", data={"email": "staff@demo", "password": "demo123"})
    assert r.status_code == 302 and client.get("/staff/").status_code == 200
    client.post("/staff/logout")
    assert client.post("/staff/login", data={"email": "student@demo", "password": "demo123"}).status_code == 401
    assert client.post("/staff/login", data={"password": "test-password"}).status_code == 302


def test_profile_updates_recommendations(app, client):
    ensure_demo_accounts()
    login(client)
    r = client.post("/profile", data={"name": "Aino S.", "programme": "Nursing", "year": "1",
                                      "interests": "patient care"})
    assert r.status_code == 303
    user = User.query.filter_by(email="student@demo").one()
    assert (user.name, user.programme, user.year, user.interests) == ("Aino S.", "Nursing", 1, "patient care")
    page = client.get("/my-plan?term=Spring").get_data(as_text=True)
    assert "SX-NUR" in page  # recommendations follow the new programme
    assert client.post("/profile", data={"name": "A", "programme": "Wizardry", "year": "9"}).status_code == 400


def test_download_my_data(app, client):
    ensure_demo_accounts()
    login(client)
    new_request(client, files=[(io.BytesIO(PNG), "screen.png")])
    client.post("/my-plan/add", data={"code": "SX-ICT101", "term": "Autumn"})
    r = client.get("/account/data.json")
    data = r.get_json()
    assert r.headers["Content-Disposition"].endswith("my-helpdesk-data.json")
    assert data["profile"]["email"] == "student@demo" and data["requests"][0]["attachments"][0]["name"] == "screen.png"
    assert data["plan"] == [{"course": "SX-ICT101", "term": "Autumn", "status": "planned"}]


def test_delete_account_anonymises_requests(app, client):
    ensure_demo_accounts()
    login(client)
    new_request(client, message="My card does not open the door, name Aino Student")
    client.post("/my-plan/add", data={"code": "SX-ICT101", "term": "Autumn"})
    r = client.post("/account/delete", data={"password": "wrong"})
    assert r.status_code == 303 and User.query.filter_by(email="student@demo").count() == 1
    client.post("/account/delete", data={"password": "demo123"})
    assert User.query.filter_by(email="student@demo").count() == 0 and PlannedCourse.query.count() == 0
    req = StaffRequest.query.one()
    assert req.user_id is None and req.email == "" and "Aino" not in req.question and req.attachments == []
    assert client.get("/requests").status_code == 302  # logged out


def test_profile_has_privacy_controls_and_ai_screens_offer_a_person(app, client):
    ensure_demo_accounts()
    login(client)
    page = client.get("/profile").get_data(as_text=True)
    assert "data-delete-chats" in page and "data-download-chats" in page and "/account/data.json" in page
    assert "class=\"human-option\"" in client.get("/ask").get_data(as_text=True).split("</title>")[1]
    assert "AI can be wrong" in client.get("/").get_data(as_text=True)  # the chat panel note
    assert "Book a study counsellor" in client.get("/my-plan").get_data(as_text=True)


def test_seed_demo_is_idempotent(app):
    from app.services.demo_seed import seed

    assert seed() == 1
    assert StaffRequest.query.filter(StaffRequest.user_id.isnot(None)).count() == 3
    assert seed() == 0 and StaffRequest.query.count() == 3


def test_about_page_explains_the_demo(client):
    html = client.get("/about").get_data(as_text=True)
    for text in ("The problem", "The solution", "How the AI decides what to do", "Tech stack", "search_courses"):
        assert text in html
