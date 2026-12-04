from collections import Counter

from app.services import evaluation
from app.services.answer import answer_question


def test_question_set_shape():
    qs = evaluation.load_questions()
    assert len(qs) >= 40
    kinds = Counter(q["kind"] for q in qs)
    langs = Counter(q["lang"] for q in qs)
    assert kinds["offtopic"] >= 5 and kinds["trick"] >= 5
    assert langs["fi"] >= 10
    assert len({q["id"] for q in qs}) == len(qs)
    for q in qs:
        assert bool(q["expected"]) == (q["kind"] == "answerable")


def test_expected_codes_exist(sample_courses):
    codes = {c["code"] for c in sample_courses}
    for q in evaluation.load_questions():
        assert set(q["expected"]) <= codes, q


def test_run_and_summary(engine):
    qs = [q for q in evaluation.load_questions() if q["id"] in (1, 25, 37, 47)]
    result = evaluation.run(engine, qs)
    s = result["summary"]
    assert s["questions"] == 4 and s["answerable"] == 2
    assert s["top3_hit_rate"] == 1.0
    assert s["correct_refusals"] == 1.0
    assert s["wrong_refusals"] == 0.0


def test_full_eval_meets_bar(engine):
    s = evaluation.run(engine, evaluation.load_questions())["summary"]
    assert s["top3_hit_rate"] >= 0.9
    assert s["correct_refusals"] >= 0.85
    assert s["wrong_refusals"] <= 0.1


def test_pick_threshold_takes_middle_of_best_plateau():
    sweep = [{"threshold": t / 100, "tune": score, "test": 0}
             for t, score in [(30, 0.9), (32, 1.0), (34, 1.0), (36, 1.0), (38, 0.9)]]
    assert evaluation.pick_threshold(sweep) == (0.34, 1.0)


def test_not_in_data_questions_are_refused(engine):
    for q in ("Who teaches the Machine Learning course?", "Kuka opettaa koneoppimista?",
              "When is the exam date for Databases?", "How much is the tuition fee?"):
        a = answer_question(engine, q)
        assert a.refused and a.reason == "not_in_data", q


def test_application_as_a_topic_is_not_refused(engine):
    a = answer_question(engine, "Is there a course on mobile application development?")
    assert not a.refused
    assert a.items[0].code == "SX-ICT150"
