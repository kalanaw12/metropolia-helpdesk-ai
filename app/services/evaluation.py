"""Runs the evaluation questions and reports how well search and refusal work.

Metrics:
- top-3 hit rate: for answerable questions, an expected course is among the
  first three search results.
- answer accuracy: the question was answered and the answer cites an expected course.
- correct refusals: share of unanswerable questions (off-topic, trick) refused.
- wrong refusals: share of answerable questions refused.

Questions with an odd id are the tuning half, even ids the held-out half.
"""

import json
from pathlib import Path

from ..config import BASE_DIR
from .answer import answer_question, retrieve_codes

QUESTIONS_PATH = BASE_DIR / "eval" / "questions.json"


def load_questions(path=QUESTIONS_PATH):
    return json.loads(Path(path).read_text(encoding="utf-8"))["questions"]


def evaluate_one(engine, q, threshold=None):
    answer = answer_question(engine, q["question"], threshold=threshold)
    top3 = retrieve_codes(engine, q["question"], k=3)
    expected = set(q["expected"])
    answerable = bool(expected)
    cited = [i.code for i in answer.items]
    row = {
        "id": q["id"],
        "kind": q["kind"],
        "lang": q["lang"],
        "question": q["question"],
        "expected": q["expected"],
        "top3": top3,
        "hit": answerable and bool(expected & set(top3)),
        "answered": not answer.refused,
        "cited": cited,
        "reason": answer.reason,
        "confidence": answer.confidence,
    }
    if answerable:
        row["correct"] = row["answered"] and bool(expected & set(cited))
    else:
        row["correct"] = answer.refused
    return row


def summarise(rows):
    answerable = [r for r in rows if r["expected"]]
    unanswerable = [r for r in rows if not r["expected"]]

    def share(items, key):
        return round(sum(1 for r in items if r[key]) / len(items), 3) if items else None

    summary = {
        "questions": len(rows),
        "answerable": len(answerable),
        "unanswerable": len(unanswerable),
        "top3_hit_rate": share(answerable, "hit"),
        "answer_accuracy": share(answerable, "correct"),
        "correct_refusals": share(unanswerable, "correct"),
        "wrong_refusals": (
            round(sum(1 for r in answerable if not r["answered"]) / len(answerable), 3)
            if answerable else None
        ),
        "overall_accuracy": share(rows, "correct"),
    }
    for lang in ("en", "fi"):
        subset = [r for r in answerable if r["lang"] == lang]
        summary[f"top3_hit_rate_{lang}"] = share(subset, "hit")
    return summary


def run(engine, questions, threshold=None):
    rows = [evaluate_one(engine, q, threshold) for q in questions]
    return {"summary": summarise(rows), "rows": rows}


def balanced_score(rows):
    """Mean of answer accuracy and correct refusals: both kinds of mistake count the same."""
    s = summarise(rows)
    return round(((s["answer_accuracy"] or 0) + (s["correct_refusals"] or 0)) / 2, 3)


def sweep_threshold(engine, questions, start=0.20, stop=0.70, step=0.02):
    """Balanced score at each threshold, for the tuning and the held-out halves."""
    tune = [q for q in questions if q["id"] % 2 == 1]
    test = [q for q in questions if q["id"] % 2 == 0]
    results = []
    t = start
    while t <= stop + 1e-9:
        t = round(t, 2)
        tune_rows = [evaluate_one(engine, q, t) for q in tune]
        test_rows = [evaluate_one(engine, q, t) for q in test]
        results.append({"threshold": t, "tune": balanced_score(tune_rows),
                        "test": balanced_score(test_rows)})
        t += step
    return results


def pick_threshold(sweep):
    """Middle of the widest run of best tuning scores, to stay away from the edges."""
    best = max(r["tune"] for r in sweep)
    runs, current = [], []
    for r in sweep:
        if r["tune"] == best:
            current.append(r["threshold"])
        elif current:
            runs.append(current)
            current = []
    if current:
        runs.append(current)
    widest = max(runs, key=len)
    return round(widest[len(widest) // 2], 2), best
