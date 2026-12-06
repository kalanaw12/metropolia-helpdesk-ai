"""Staff editing of the FAQ. The first edit copies the sample FAQ into the database (copy on write);
every change bumps Meta "faq_version" so all workers reload the FAQ and its search index."""

import re
import secrets

from ..extensions import db
from ..models import FaqEntry, Meta, QuestionLog, utcnow
from .helpdesk import CATEGORIES, sample_faq


def ensure_seeded():
    if FaqEntry.query.count() == 0:
        for item in sample_faq():
            db.session.add(FaqEntry(item_id=item["id"], category=item["category"], q=item["q"], a=item["a"],
                                    source="sample"))
        db.session.commit()


def _bump():
    Meta.set("faq_version", secrets.token_hex(6))
    db.session.commit()


def entries():
    ensure_seeded()
    return FaqEntry.query.order_by(FaqEntry.category, FaqEntry.id).all()


def validate(category, q, a):
    errors = {}
    if category not in CATEGORIES:
        errors["category"] = "Choose a category."
    if not 5 <= len(q) <= 300:
        errors["q"] = "Write the question (5-300 characters)."
    if not 10 <= len(a) <= 2000:
        errors["a"] = "Write the answer (10-2000 characters)."
    return errors


def save(entry_id, category, q, a):
    ensure_seeded()
    if entry_id:
        entry = db.get_or_404(FaqEntry, entry_id)
    else:
        prefix = re.sub(r"[^a-z]", "", category.lower())[:6] or "faq"
        entry = FaqEntry(item_id=f"{prefix}-{secrets.token_hex(3)}", source="staff")
        db.session.add(entry)
    entry.category, entry.q, entry.a, entry.updated_at = category, q.strip(), a.strip(), utcnow()
    db.session.commit()
    _bump()
    return entry


def delete(entry_id):
    ensure_seeded()
    entry = db.get_or_404(FaqEntry, entry_id)
    db.session.delete(entry)
    db.session.commit()
    _bump()


def unanswered(limit=40):
    """Chat questions the AI could not answer well: no answer, sent to staff, or rated low. Grouped."""
    from collections import OrderedDict

    from .assistant import is_smalltalk

    logs = QuestionLog.query.filter(QuestionLog.source == "chat").filter(
        (QuestionLog.status == "refused") | (QuestionLog.confidence < 0.5)).order_by(
        QuestionLog.created_at.desc()).limit(500).all()
    grouped = OrderedDict()
    for log in logs:
        key = re.sub(r"[^\w\s]", "", log.question.lower()).strip()
        if not key or key == "screenshot" or is_smalltalk(log.question):
            continue
        g = grouped.setdefault(key, {"question": log.question, "count": 0, "last": log.created_at,
                                     "category": log.category, "reason": log.reason or "low confidence"})
        g["count"] += 1
    return sorted(grouped.values(), key=lambda g: (-g["count"], -g["last"].timestamp()))[:limit]
