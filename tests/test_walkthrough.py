"""The first-login walkthrough: five screens, shown once per student, again from How it works."""

from app.models import User
from app.services.accounts import ensure_demo_accounts
from tests.test_requests import login


def test_walkthrough_on_first_login_only(app, client):
    ensure_demo_accounts()
    login(client)
    html = client.get("/").get_data(as_text=True)
    assert 'id="walkthrough"' in html and 'data-auto="1"' in html
    assert html.count("data-wt-slide=") == 5 and "/static/onboarding/en/1.webp" in html
    for title in ("Ask the AI assistant", "Find and compare courses", "Plan your studies", "Send a request to staff",
                  "re ready"):
        assert title in html
    assert client.post("/walkthrough/seen").get_json()["ok"]
    assert User.query.filter_by(email="student@demo").one().walkthrough_seen_at is not None
    assert 'id="walkthrough"' not in client.get("/").get_data(as_text=True)


def test_walkthrough_is_not_for_staff_or_guests(app, client):
    assert 'id="walkthrough"' not in client.get("/").get_data(as_text=True)
    ensure_demo_accounts()
    login(client, "staff@demo")
    assert 'id="walkthrough"' not in client.get("/").get_data(as_text=True)


def test_how_it_works_shows_it_again(app, client):
    html = client.get("/how-it-works").get_data(as_text=True)
    assert "Show walkthrough again" in html and "data-open-walkthrough" in html and 'data-auto="0"' in html
    for n in range(1, 6):
        assert client.get(f"/static/onboarding/en/{n}.webp").status_code == 200
        assert client.get(f"/static/onboarding/fi/{n}.webp").status_code == 200


def test_walkthrough_in_finnish(app, client):
    client.set_cookie("lang", "fi")
    html = client.get("/how-it-works").get_data(as_text=True)
    assert "Näytä esittely uudelleen" in html and "Kysy tekoälyavustajalta" in html and "/onboarding/fi/1.webp" in html


def test_seen_needs_login(client):
    assert client.post("/walkthrough/seen").status_code == 302
