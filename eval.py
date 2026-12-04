"""Evaluate search and refusal on eval/questions.json.

    python eval.py                 report with the current settings
    python eval.py --tune          also sweep the refusal threshold and the hybrid weight
    python eval.py --save          write the result to eval/results/<time>.json
    python eval.py --min-hit 0.8   exit with an error if the top-3 hit rate is lower (for CI)

Uses the sample dataset directly, so no database is needed.
"""

import argparse
import json
import logging
import sys
import time
from datetime import datetime

from app.config import BASE_DIR, EMBEDDING_MODEL, HYBRID_WEIGHT, REFUSAL_THRESHOLD, Config
from app.services import evaluation
from app.services.data_loader import SAMPLE_PATH, normalise
from app.services.embeddings import Embedder
from app.services.search import HybridSearch


def build_engine(weight=HYBRID_WEIGHT, embeddings=True):
    raw = json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))["courses"]
    courses = [dict(normalise(c), source="sample") for c in raw]
    embedder = Embedder(EMBEDDING_MODEL, Config.EMBEDDING_CACHE_DIR) if embeddings else None
    return HybridSearch(courses, embedder, weight=weight)


def pct(value):
    return "-" if value is None else f"{value * 100:.1f} %"


def print_report(result, title):
    s = result["summary"]
    print(f"\n{title}")
    print("-" * len(title))
    print(f"questions            {s['questions']} ({s['answerable']} answerable, "
          f"{s['unanswerable']} should be refused)")
    print(f"top-3 hit rate       {pct(s['top3_hit_rate'])}  "
          f"(English {pct(s['top3_hit_rate_en'])}, Finnish {pct(s['top3_hit_rate_fi'])})")
    print(f"answer accuracy      {pct(s['answer_accuracy'])}")
    print(f"correct refusals     {pct(s['correct_refusals'])}")
    print(f"wrong refusals       {pct(s['wrong_refusals'])}")
    print(f"overall accuracy     {pct(s['overall_accuracy'])}")
    misses = [r for r in result["rows"] if not r["correct"]]
    if misses:
        print("\nmistakes:")
        for r in misses:
            what = "answered" if r["answered"] else f"refused ({r['reason']})"
            print(f"  #{r['id']:<3} {r['kind']:<10} conf={r['confidence']:.2f} {what}, "
                  f"cited={r['cited'] or '-'} expected={r['expected'] or 'refusal'} | {r['question']}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--tune", action="store_true")
    parser.add_argument("--save", action="store_true")
    parser.add_argument("--min-hit", type=float, default=None)
    parser.add_argument("--no-embeddings", action="store_true", help="BM25 only")
    args = parser.parse_args(argv)
    logging.disable(logging.INFO)

    engine = build_engine(embeddings=not args.no_embeddings)
    questions = evaluation.load_questions()
    engine.encode_query("warm up")  # load the model before timing

    started = time.perf_counter()
    result = evaluation.run(engine, questions)
    per_question_ms = (time.perf_counter() - started) * 1000 / len(questions)
    print_report(result, f"Evaluation (threshold {REFUSAL_THRESHOLD}, hybrid weight {engine.weight})")
    print(f"\naverage time per question: {per_question_ms:.0f} ms")

    if args.tune:
        print("\nHybrid weight (BM25 share) vs top-3 hit rate:")
        for w in (0.0, 0.2, 0.3, 0.4, 0.5, 0.6, 0.8, 1.0):
            engine.weight = w
            s = evaluation.run(engine, questions)["summary"]
            print(f"  weight {w:.1f}: hit {pct(s['top3_hit_rate'])}, overall {pct(s['overall_accuracy'])}")
        engine.weight = HYBRID_WEIGHT

        print("\nRefusal threshold sweep (balanced score = mean of answer accuracy and correct refusals)")
        print("  threshold  tuning half  held-out half")
        sweep = evaluation.sweep_threshold(engine, questions)
        for r in sweep:
            print(f"  {r['threshold']:.2f}       {r['tune']:.3f}        {r['test']:.3f}")
        best, score = evaluation.pick_threshold(sweep)
        held_out = next(r["test"] for r in sweep if r["threshold"] == best)
        print(f"\nsuggested threshold: {best:.2f} (tuning {score:.3f}, held-out {held_out:.3f}); "
              f"current: {REFUSAL_THRESHOLD}")

    if args.save:
        out_dir = BASE_DIR / "eval" / "results"
        out_dir.mkdir(parents=True, exist_ok=True)
        path = out_dir / f"{datetime.now():%Y%m%d-%H%M%S}.json"
        result["settings"] = {"threshold": REFUSAL_THRESHOLD, "weight": HYBRID_WEIGHT}
        path.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"\nsaved {path}")

    if args.min_hit is not None and (result["summary"]["top3_hit_rate"] or 0) < args.min_hit:
        print(f"\nFAIL: top-3 hit rate below {args.min_hit}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
