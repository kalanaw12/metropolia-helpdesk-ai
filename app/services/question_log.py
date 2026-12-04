"""Anonymous question logging, feedback and send-to-staff."""

import secrets

from ..extensions import db
from ..models import Feedback, QuestionLog, StaffRequest
from .privacy import scrub


def log_answer(answer, latency_ms):
    entry = QuestionLog(
        public_id=secrets.token_urlsafe(12),
        question=scrub(answer.question),
        lang=answer.lang,
        intent=answer.intent,
        status=answer.status,
        reason=answer.reason or "",
        confidence=answer.confidence,
        top_code=answer.items[0].code if answer.items else None,
        latency_ms=int(latency_ms),
    )
    db.session.add(entry)
    db.session.commit()
    return entry


def find(public_id):
    if not public_id or len(public_id) > 32:
        return None
    return QuestionLog.query.filter_by(public_id=public_id).first()


def add_feedback(entry, helpful, comment=""):
    fb = Feedback(log=entry, helpful=bool(helpful), comment=scrub(comment))
    db.session.add(fb)
    db.session.commit()
    return fb


def send_to_staff(entry):
    """Queue the question for staff. One request per logged question."""
    existing = StaffRequest.query.filter_by(log_id=entry.id).first()
    if existing:
        return existing, False
    req = StaffRequest(log=entry, question=entry.question)
    db.session.add(req)
    db.session.commit()
    return req, True
