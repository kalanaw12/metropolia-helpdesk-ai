"""Numbers for the staff dashboard."""

import re
from collections import Counter
from datetime import timedelta

from sqlalchemy import func

from ..extensions import db
from ..models import Course, Feedback, QuestionLog, StaffRequest, utcnow


def _normalise(question):
    return re.sub(r"[^\w\s]", "", question.lower()).strip()


def dashboard(days=30):
    since = utcnow() - timedelta(days=days) if days else None
    q = QuestionLog.query
    if since:
        q = q.filter(QuestionLog.created_at >= since)
    logs = q.all()
    total = len(logs)
    refused = [log for log in logs if log.status == "refused"]
    answered = [log for log in logs if log.status == "answered"]

    names = dict(db.session.query(Course.code, Course.name).all())
    top_courses = [
        {"code": code, "name": names.get(code, code), "count": n}
        for code, n in Counter(log.top_code for log in answered if log.top_code).most_common(8)
    ]
    intents = Counter(log.intent for log in logs).most_common()
    reasons = Counter(log.reason for log in refused).most_common()

    # Content gaps: the same refused question asked again and again.
    grouped = {}
    for log in refused:
        key = _normalise(log.question)
        item = grouped.setdefault(key, {"question": log.question, "count": 0, "last": log.created_at})
        item["count"] += 1
        item["last"] = max(item["last"], log.created_at)
    gaps = sorted(grouped.values(), key=lambda g: (-g["count"], g["question"]))[:10]

    fb_q = db.session.query(Feedback.helpful, func.count()).join(QuestionLog)
    if since:
        fb_q = fb_q.filter(QuestionLog.created_at >= since)
    fb = dict(fb_q.group_by(Feedback.helpful).all())
    fb_total = fb.get(True, 0) + fb.get(False, 0)

    today = utcnow().date()
    span = min(days or 14, 14)
    per_day = Counter(log.created_at.date() for log in logs)
    daily = [{"day": today - timedelta(days=i), "count": per_day.get(today - timedelta(days=i), 0)}
             for i in range(span - 1, -1, -1)]

    # Helpdesk: requests per category and what the assistant solved without a ticket.
    from .helpdesk import CATEGORIES

    req_q = StaffRequest.query
    if since:
        req_q = req_q.filter(StaffRequest.created_at >= since)
    requests = req_q.all()
    by_cat = Counter(r.category or "Not set" for r in requests)
    by_source = Counter(r.source for r in requests)
    chat = [log for log in logs if log.source == "chat"]
    ticket_logs = {r.log_id for r in StaffRequest.query.filter(StaffRequest.log_id.isnot(None))}
    chat_answered = [log for log in chat if log.status == "answered"]
    solved = [log for log in chat_answered if log.id not in ticket_logs]
    helped = [log for log in solved if any(f.helpful for f in log.feedback)]

    # Analytics for the charts: what is asked, how fast staff answer, how people rate it.
    top_questions = Counter()
    shown = {}
    for log in chat:
        key = _normalise(log.question)
        if key and key != "screenshot":
            top_questions[key] += 1
            shown.setdefault(key, log.question)
    chat_cats = Counter(log.category for log in chat if log.category)
    replied = [r for r in requests if r.first_reply_at]
    response_hours = (sum((r.first_reply_at - r.created_at).total_seconds() for r in replied) / len(replied) / 3600
                      if replied else None)
    ratings_q = db.session.query(Feedback.rating).join(QuestionLog).filter(Feedback.rating.isnot(None))
    if since:
        ratings_q = ratings_q.filter(QuestionLog.created_at >= since)
    chat_ratings = [r for (r,) in ratings_q.all()]
    staff_ratings = [r.staff_rating for r in requests if r.staff_rating]
    per_day_chat = Counter(log.created_at.date() for log in chat)
    per_day_tickets = Counter(r.created_at.date() for r in requests)

    return {
        "top_questions": [{"question": shown[k], "count": n} for k, n in top_questions.most_common(8)],
        "busiest": [{"category": c, "chat": chat_cats.get(c, 0), "tickets": by_cat.get(c, 0)} for c in CATEGORIES],
        "ai_solve_rate": round(len(solved) / len(chat), 3) if chat else None,
        "avg_response_hours": round(response_hours, 1) if response_hours is not None else None,
        "replied_total": len(replied),
        "chat_rating_avg": round(sum(chat_ratings) / len(chat_ratings), 2) if chat_ratings else None,
        "chat_ratings": [chat_ratings.count(n) for n in range(1, 6)],
        "staff_rating_avg": round(sum(staff_ratings) / len(staff_ratings), 2) if staff_ratings else None,
        "staff_ratings": [staff_ratings.count(n) for n in range(1, 6)],
        "by_status": {st: sum(1 for r in requests if r.status == st) for st in ("open", "in_progress", "resolved")},
        "by_priority": {pr: sum(1 for r in requests if r.priority == pr) for pr in ("high", "normal", "low")},
        "series": [{"day": d["day"].isoformat(), "chat": per_day_chat.get(d["day"], 0),
                    "tickets": per_day_tickets.get(d["day"], 0)} for d in daily],
        "requests_total": len(requests),
        "requests_by_category": [(c, by_cat.get(c, 0)) for c in CATEGORIES]
        + ([("Not set", by_cat["Not set"])] if by_cat.get("Not set") else []),
        "requests_by_source": [(s, by_source.get(s, 0)) for s in ("form", "chat", "refusal")],
        "requests_max": max([n for n in by_cat.values()] + [1]),
        "chat_total": len(chat),
        "chat_answered": len(chat_answered),
        "ai_solved": len(solved),
        "ai_helped": len(helped),
        "days": days,
        "total": total,
        "answered": len(answered),
        "refused": len(refused),
        "refusal_rate": round(len(refused) / total, 3) if total else None,
        "avg_confidence": round(sum(log.confidence for log in answered) / len(answered), 3)
        if answered else None,
        "avg_latency_ms": round(sum(log.latency_ms for log in logs) / total) if total else None,
        "finnish_share": round(sum(1 for log in logs if log.lang == "fi") / total, 3) if total else None,
        "top_courses": top_courses,
        "intents": intents,
        "refusal_reasons": reasons,
        "gaps": gaps,
        "feedback_total": fb_total,
        "helpful_rate": round(fb.get(True, 0) / fb_total, 3) if fb_total else None,
        "open_requests": StaffRequest.query.filter_by(status="open").count(),
        "daily": daily,
        "daily_max": max([d["count"] for d in daily] + [1]),
    }
