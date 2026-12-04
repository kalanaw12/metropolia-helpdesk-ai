"""Fill the question log with realistic demo activity, for the dashboard demo and screenshots.

    python scripts/demo_data.py --reset

Asks every evaluation question once through the app (as a student would), adds some
feedback votes and sends a few refused questions to the staff queue. With --reset, old
question logs, feedback and staff requests are deleted first. Course data is not touched.
"""

import argparse
import logging
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app  # noqa: E402
from app.config import Config  # noqa: E402
from app.extensions import db  # noqa: E402
from app.models import Feedback, QuestionLog, StaffRequest  # noqa: E402
from app.services.evaluation import load_questions  # noqa: E402


class DemoConfig(Config):
    WTF_CSRF_ENABLED = False
    RATELIMIT_ENABLED = False


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--reset", action="store_true")
    args = p.parse_args()
    logging.disable(logging.INFO)
    rng = random.Random(7)

    app = create_app(DemoConfig)
    with app.app_context():
        if args.reset:
            Feedback.query.delete()
            StaffRequest.query.delete()
            QuestionLog.query.delete()
            db.session.commit()
        client = app.test_client()
        log_ids = []
        questions = load_questions()
        # Popular topics get asked more than once, like in real use.
        repeats = [1, 1, 1, 2, 3, 3, 9, 25, 26, 37, 46, 46, 51]
        for q in questions + [q for q in questions if q["id"] in repeats]:
            html = client.post("/ask", data={"question": q["question"]}).get_data(as_text=True)
            m = re.search(r'name="log_id" value="([^"]+)"', html)
            log_ids.append((q, m.group(1)))
            client.post("/chat/clear")
        for q, log_id in log_ids:
            if q["expected"] and rng.random() < 0.4:
                client.post("/feedback", data={"log_id": log_id, "helpful": "yes" if rng.random() < 0.85 else "no"})
            if not q["expected"] and q["kind"] == "trick" and rng.random() < 0.5:
                client.post("/send-to-staff", data={"log_id": log_id})
        print(f"questions: {QuestionLog.query.count()}, feedback: {Feedback.query.count()}, "
              f"staff requests: {StaffRequest.query.count()}")


if __name__ == "__main__":
    main()
