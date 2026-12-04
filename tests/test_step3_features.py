"""Chat memory, filters, course pages and compare."""

import pytest

from app.services.answer import answer_question
from app.services.text import is_followup


@pytest.mark.parametrize("q", [
    "and its prerequisites?", "How many credits?", "Is it taught in English?",
    "entä esitiedot?", "how is it assessed", "What about the credits?",
])
def test_followups_detected(q):
    assert is_followup(q)


@pytest.mark.parametrize("q", [
    "Which courses teach machine learning?", "Where can I learn Finnish?",
    "prerequisites for deep learning", "Mitä kursseja on tietoturvasta?",
])
def test_new_questions_are_not_followups(q):
    assert not is_followup(q)


def test_followup_uses_context(engine):
    a = answer_question(engine, "and its prerequisites?", context_code="SX-DAT220")
    assert a.status == "answered"
    assert a.items[0].code == "SX-DAT220"
    assert a.signals["follow_up_of"] == "SX-DAT220"
    assert a.prerequisites[0]["code"] == "SX-DAT210"


def test_followup_without_context_is_not_guessed(engine):
    assert answer_question(engine, "and its prerequisites?").refused


def test_new_topic_ignores_context(engine):
    a = answer_question(engine, "Which courses teach video editing?", context_code="SX-DAT220")
    assert a.items[0].code == "SX-MED120"
    assert "follow_up_of" not in a.signals


def test_chat_memory_across_requests(client):
    client.post("/ask", data={"question": "Tell me about deep learning and neural networks"})
    r = client.post("/ask", data={"question": "and its prerequisites?"})
    html = r.get_data(as_text=True)
    assert "follow-up about SX-DAT220" in html
    assert "/course/SX-DAT210" in html
    assert "This conversation" in html


def test_chat_keeps_last_five_turns(client):
    for i in range(7):
        client.post("/ask", data={"question": f"machine learning question {i}"})
    with client.session_transaction() as s:
        turns = s["chat"]
    assert len(turns) == 5
    assert turns[0]["q"] == "machine learning question 2"


def test_clear_chat(client):
    client.post("/ask", data={"question": "machine learning"})
    client.post("/chat/clear")
    with client.session_transaction() as s:
        assert "chat" not in s


def test_ask_with_filters(client):
    r = client.post("/ask", data={"question": "programming", "programme": "Media and Design"})
    html = r.get_data(as_text=True)
    assert "/course/SX-MED130" in html  # game development, the Media course with programming
    assert "/course/SX-ICT101" not in html


def test_bad_filter_values_are_ignored(client):
    r = client.post("/ask", data={"question": "machine learning", "programme": "<script>",
                                  "min_credits": "lots"})
    assert r.status_code == 200
    assert "/course/SX-DAT210" in r.get_data(as_text=True)


def test_courses_page_filters(client):
    html = client.get("/courses?language=Finnish").get_data(as_text=True)
    assert "SX-NUR140" in html and "SX-GEN102" in html
    assert "SX-ICT101" not in html
    html = client.get("/courses?min_credits=15").get_data(as_text=True)
    assert "2 courses" in html  # the 30-credit internship and the 15-credit thesis
    assert "SX-GEN260" in html and "SX-GEN270" in html
    html = client.get("/courses?term=Summer").get_data(as_text=True)
    assert "SX-GEN260" in html and "1 course" in html and "1 courses" not in html


def test_course_page_shows_courses_building_on_it(client):
    html = client.get("/course/SX-ICT101").get_data(as_text=True)
    assert "Courses that build on this" in html
    for code in ("SX-ICT102", "SX-ICT110", "SX-DAT200"):
        assert f"/course/{code}" in html


def test_compare_two_and_three(client):
    r = client.get("/compare?code=SX-DAT210&code=SX-DAT220")
    assert r.status_code == 200
    html = r.get_data(as_text=True)
    assert "Machine Learning" in html and "Deep Learning" in html
    assert "Total: 10 ECTS" in html
    r = client.get("/compare?code=SX-DAT210&code=SX-DAT220&code=SX-DAT240")
    assert "Total: 15 ECTS" in r.get_data(as_text=True)


def test_compare_validation(client):
    # An empty or one-course compare page is a normal page (nav link, "compare with another").
    assert client.get("/compare").status_code == 200
    r = client.get("/compare?code=SX-DAT210")
    assert r.status_code == 200 and "Pick at least two" in r.get_data(as_text=True)
    r = client.get("/compare?" + "&".join(f"code=SX-GEN2{n}0" for n in range(1, 6)))
    assert r.status_code == 400
    r = client.get("/compare?code=SX-DAT210&code=NOPE999")
    assert "NOPE999 is not in the data" in r.get_data(as_text=True)
