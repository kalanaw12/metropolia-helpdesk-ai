import pytest

from app.config import REFUSAL_THRESHOLD
from app.services.answer import answer_question, badge_for


def test_good_question_is_answered_with_sources(engine):
    a = answer_question(engine, "Which courses teach machine learning?")
    assert a.status == "answered"
    assert a.confidence >= REFUSAL_THRESHOLD
    assert a.items[0].code == "SX-DAT210"
    # Every line of the answer is copied from that course's own text.
    for item in a.items:
        course = engine.courses[engine.course_index(item.code)]
        haystack = " ".join(str(v) for v in course.values())
        assert item.text in haystack


@pytest.mark.parametrize("question", [
    "What is the weather in Helsinki tomorrow?",
    "Who won the football world cup?",
    "recipe for pizza",
    "Is there a course on blockchain?",
    "Tell me about quantum computing courses",
    "How do I apply for a student apartment?",
])
def test_off_topic_questions_are_refused(engine, question):
    a = answer_question(engine, question)
    assert a.refused, (question, a.confidence, a.signals)
    assert a.badge == "low"
    assert a.items == []


def test_unknown_course_code_is_refused(engine):
    a = answer_question(engine, "What is TX00AB12 about?")
    assert a.refused and a.reason == "unknown_code"
    assert a.signals["codes"] == ["TX00AB12"]


def test_known_code_answers_exactly(engine):
    a = answer_question(engine, "What are the prerequisites for SX-DAT220?")
    assert a.status == "answered" and a.badge == "high"
    assert a.items[0].code == "SX-DAT220"
    assert a.prerequisites == [
        {"code": "SX-DAT210", "name": "Machine Learning", "in_data": True}
    ]


def test_prerequisites_by_name(engine):
    a = answer_question(engine, "What are the prerequisites for Deep Learning and Neural Networks?")
    assert a.intent == "prerequisites"
    assert a.items[0].code == "SX-DAT220"


def test_credits_question(engine):
    a = answer_question(engine, "How many credits is the internship?")
    assert a.items[0].code == "SX-GEN260"
    assert a.items[0].text == "30 ECTS credits."


def test_finnish_question_answered(engine):
    a = answer_question(engine, "Mitä kursseja on tietoturvasta?")
    assert a.lang == "fi" and a.status == "answered"
    assert a.items[0].code == "SX-ICT131"


def test_empty_question_refused(engine):
    assert answer_question(engine, "   ").reason == "empty"


def test_filters_that_exclude_everything(engine):
    a = answer_question(engine, "machine learning", filters={"min_credits": 100})
    assert a.refused and a.reason == "no_results"


def test_badges():
    assert badge_for(0.9) == "high"
    assert badge_for(REFUSAL_THRESHOLD) == "medium"
    assert badge_for(REFUSAL_THRESHOLD - 0.01) == "low"
