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


CONFIDENCE_SCORE = {"high": 0.9, "medium": 0.6, "low": 0.3}


def log_helpdesk(question, reply, lang, latency_ms):
    """Log one helpdesk chat answer (anonymous, scrubbed like every other question)."""
    answered = reply.source in ("gemini", "faq")
    entry = QuestionLog(
        public_id=secrets.token_urlsafe(12),
        question=scrub(question),
        lang=lang,
        intent="helpdesk",
        status="answered" if answered else "refused",
        reason="" if reply.source == "gemini" else (reply.notice or reply.source),
        confidence=CONFIDENCE_SCORE.get(reply.confidence, 0.3) if answered else 0.0,
        latency_ms=int(latency_ms),
        source="chat",
        category=reply.category,
        summary=scrub(reply.summary, limit=200),
    )
    db.session.add(entry)
    db.session.commit()
    return entry


def create_request(*, name, email, category, message, source, entry=None):
    """Save a request from the staff form. A request started from a chat answer links to it."""
    req = StaffRequest(
        log=entry,
        name=name.strip()[:100],
        email=email.strip()[:200],
        category=category,
        # Written to staff together with the contact details the student chose to give: not scrubbed.
        question=message.strip()[:500],
        ai_summary=(entry.summary if entry is not None else "")[:300],
        source=source,
    )
    db.session.add(req)
    db.session.commit()
    return req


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
