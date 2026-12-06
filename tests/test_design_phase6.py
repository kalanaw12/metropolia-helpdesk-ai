"""Design and mobile: theme and accessibility settings, bottom navigation, onboarding, offline page, Web Push."""

from app.models import PushSubscription, StaffRequest
from app.services import push, question_log
from app.services.accounts import ensure_demo_accounts
from tests.test_requests import login


def test_dark_mode_follows_the_system_by_default(client):
    html = client.get("/").get_data(as_text=True)
    assert "data-theme=" not in html and 'media="(prefers-color-scheme: dark)"' in html


def test_settings_set_theme_text_and_contrast(client):
    r = client.post("/settings", data={"theme": "dark", "text": "large", "contrast": "high"})
    assert r.status_code == 303 and "prefs=theme-dark.text-large.contrast-high" in r.headers["Set-Cookie"]
    html = client.get("/").get_data(as_text=True)
    assert 'data-theme="dark"' in html and 'data-text="large"' in html and 'data-contrast="high"' in html
    client.post("/settings", data={"theme": "purple"})  # unknown values are ignored
    assert 'data-theme="dark"' in client.get("/").get_data(as_text=True)


def test_quick_theme_toggle_cycles(client):
    client.post("/settings/theme", data={"next": "/faq"})
    assert 'data-theme="dark"' in client.get("/").get_data(as_text=True)
    r = client.post("/settings/theme", data={"next": "https://evil.example/"})
    assert r.headers["Location"].endswith("/settings")  # no open redirect
    assert 'data-theme="light"' in client.get("/").get_data(as_text=True)


def test_bottom_navigation_and_onboarding_on_student_pages(app, client):
    html = client.get("/").get_data(as_text=True)
    assert 'class="bottom-nav"' in html and "data-open-menu" in html
    assert 'id="walkthrough"' not in html  # the walkthrough is for a student's first login
    for label in ("Home", "Ask AI", "Courses", "Planner", "More"):
        assert f"<span>{label}</span>" in html
    ensure_demo_accounts()
    login(client, "staff@demo")
    assert 'class="bottom-nav"' not in client.get("/staff/").get_data(as_text=True)


def test_more_settings_and_offline_pages(client):
    assert "Settings" in client.get("/more").get_data(as_text=True)
    assert "Bigger text" in client.get("/settings").get_data(as_text=True)
    assert "You are offline" in client.get("/offline").get_data(as_text=True)
    sw = client.get("/sw.js").get_data(as_text=True)
    assert '"/offline"' in sw and 'addEventListener("push"' in sw and "notificationclick" in sw


def test_manifest_is_installable(client):
    m = client.get("/manifest.webmanifest").get_json()
    assert m["display"] in ("standalone", "fullscreen") and any(i["sizes"] == "512x512" for i in m["icons"])


def test_push_subscription_and_send(app, client, monkeypatch):
    ensure_demo_accounts()
    login(client)
    sub = {"endpoint": "https://push.example.com/abc", "keys": {"p256dh": "BKey", "auth": "auth"}}
    assert client.post("/push/subscribe", json=sub).get_json()["ok"]
    assert client.post("/push/subscribe", json={"endpoint": "http://insecure"}).status_code == 400
    assert PushSubscription.query.count() == 1
    sent = []
    monkeypatch.setattr(push, "send_async", lambda user_id, title, body, url="": sent.append((user_id, body, url)))
    req = question_log.create_request(name="Aino", email="", category="IT", message="Wifi broken", source="form",
                                      user_id=PushSubscription.query.one().user_id)
    client.post("/logout")
    login(client, "staff@demo")
    client.post(f"/staff/tickets/{req.id}", data={"message": "Try eduroam again.", "status": "in_progress"})
    assert sent and "replied" in sent[0][1] and sent[0][2] == f"/requests/{req.id}"
    assert StaffRequest.query.count() == 1


def test_push_unsubscribe(app, client):
    ensure_demo_accounts()
    login(client)
    sub = {"endpoint": "https://push.example.com/x", "keys": {"p256dh": "k", "auth": "a"}}
    client.post("/push/subscribe", json=sub)
    client.post("/push/unsubscribe", json={"endpoint": "https://push.example.com/x"})
    assert PushSubscription.query.count() == 0
