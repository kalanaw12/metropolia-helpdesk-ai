"""Chat features: safety, urgency, confidence, screenshots, rewrites and the AI-drafted staff request."""

import base64
import json

from app.models import StaffRequest
from tests.test_helpdesk import GOOD, FakeGemini, use

PNG = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"\x00" * 64).decode()


def test_crisis_message_shows_help_and_skips_the_ai(app, client):
    fake = FakeGemini(GOOD)
    use(app, fake)
    data = client.post("/chat/message", json={"message": "I want to die, I can't do this anymore"}).get_json()
    assert data["kind"] == "safety" and data["urgent"] is True
    assert any(c["url"] == "tel:112" for c in data["contacts"])
    assert "112" in data["answer"] and fake.streams == []  # the AI never handles it alone
    assert data["category"] == "Student Wellbeing"


def test_crisis_works_in_finnish_and_without_a_key(app, client):
    use(app, None)
    data = client.post("/chat/message", json={"message": "en halua elää enää"}).get_json()
    assert data["kind"] == "safety"


def test_deadline_words_mark_the_reply_urgent(app, client):
    use(app, FakeGemini(GOOD))
    urgent = client.post("/chat/message",
                         json={"message": "My thesis deadline is tomorrow and I am locked out"}).get_json()
    calm = client.post("/chat/message", json={"message": "What is on the lunch menu today?"}).get_json()
    assert urgent["urgent"] is True and calm["urgent"] is False


def test_confidence_label(app, client):
    use(app, FakeGemini(rounds=[[{"text": "[[ANSWER]] Reset it in the password service."}],
                                [{"text": "[[ANSWER:UNSURE]] It might be on the second floor."}]]))
    sure = client.post("/chat/message", json={"message": "How do I reset my password?"}).get_json()
    unsure = client.post("/chat/message", json={"message": "Where is the printer?"}).get_json()
    assert sure["confidence"] == "sure" and unsure["confidence"] == "unsure"
    assert unsure["answer"] == "It might be on the second floor."


def test_screenshot_goes_to_gemini(app, client):
    fake = FakeGemini(rounds=[[{"text": "[[ANSWER]] The error says your session expired. Log in again."}]])
    use(app, fake)
    data = client.post("/chat/message", json={"message": "", "image": {"data": PNG}}).get_json()
    assert data["answer"].startswith("The error says")
    last = fake.streams[0][1][-1]
    assert last["image"][1] == "image/png" and last["image"][0].startswith(b"\x89PNG")


def test_screenshot_must_be_an_image(app, client):
    use(app, FakeGemini(GOOD))
    not_allowed = base64.b64encode(b"MZ an exe, not an image or a PDF").decode()
    r = client.post("/chat/message", json={"message": "what is this", "image": {"data": not_allowed}})
    assert r.status_code == 400
    big = base64.b64encode(b"\x89PNG" + b"\x00" * 1_600_000).decode()
    assert client.post("/chat/stream", json={"message": "x", "image": {"data": big}}).status_code in (400, 413)


def test_explain_simpler_and_translate_stream(app, client):
    fake = FakeGemini(rounds=[[{"text": "Short words: "}, {"text": "reset your password online."}],
                              [{"text": "Vaihda salasanasi verkossa."}]])
    use(app, fake)
    r = client.post("/chat/rewrite", json={"text": "Use the password reset service.", "mode": "simplify"})
    events = [json.loads(line) for line in r.get_data(as_text=True).splitlines() if line]
    assert events[-1] == {"type": "done", "kind": "rewrite", "text": "Short words: reset your password online."}
    client.post("/chat/rewrite", json={"text": "Use the password reset service.", "mode": "translate"})
    assert "into Finnish" in fake.streams[1][0]
    assert client.post("/chat/rewrite", json={"text": "x", "mode": "rap"}).status_code == 400


def test_ai_drafts_the_staff_request_with_priority(app, client):
    use(app, FakeGemini({"summary": "Locked out before an exam.", "category": "IT", "priority": "normal"}))
    history = [{"role": "user", "text": "I can't log in and my exam is tomorrow, deadline stress!"}]
    d = client.post("/chat/draft", json={"history": history}).get_json()
    assert d["summary"] == "Locked out before an exam." and d["category"] == "IT"
    assert d["priority"] == "high" and d["urgent"] is True  # stress words raise it


def test_escalate_keeps_the_edited_draft(app, client):
    use(app, FakeGemini(GOOD))
    history = [{"role": "user", "text": "My grade is missing"}, {"role": "assistant", "text": "Staff can check."}]
    r = client.post("/chat/escalate", json={"name": "Aino", "email": "aino@student.example", "history": history,
                                            "summary": "Grade missing from records", "category": "Study Affairs",
                                            "priority": "high"})
    assert r.get_json()["ok"]
    req = StaffRequest.query.one()
    assert (req.ai_summary, req.category, req.priority) == ("Grade missing from records", "Study Affairs", "high")


def test_pdf_goes_to_gemini(app, client):
    fake = FakeGemini(rounds=[[{"text": "[[ANSWER]] The letter says your residence permit was approved."}]])
    use(app, fake)
    pdf = base64.b64encode(b"%PDF-1.7\n" + b"0" * 200).decode()
    data = client.post("/chat/message", json={"message": "", "image": {"data": pdf}}).get_json()
    assert data["answer"].startswith("The letter says")
    last = fake.streams[0][1][-1]
    assert last["image"][1] == "application/pdf" and last["text"] == "Explain this document."


def test_pdf_size_limit(app, client):
    use(app, FakeGemini(GOOD))
    big = base64.b64encode(b"%PDF-1.7\n" + b"0" * (5 * 1024 * 1024)).decode()
    assert client.post("/chat/message", json={"message": "x", "image": {"data": big}}).status_code == 400
