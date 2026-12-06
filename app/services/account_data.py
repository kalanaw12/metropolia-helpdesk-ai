"""A student's own data: download everything as JSON, or delete the account.

Chats with the assistant are kept in the student's browser, not on the server (the server keeps only
anonymous, scrubbed question logs that are not linked to anyone). Deleting the account removes the
profile, plan, reviews, favourites, bookings, checklist, notifications and push subscriptions, and
anonymises the student's requests so staff statistics stay correct.
"""

import os

from ..extensions import db
from ..models import (
    Appointment,
    ChecklistDone,
    CourseReview,
    Favourite,
    Notification,
    PlannedCourse,
    PushSubscription,
    RoomBooking,
    StaffRequest,
)
from .tickets import attachment_path


def _iso(value):
    return value.isoformat() if value else None


def export(user):
    reqs = StaffRequest.query.filter_by(user_id=user.id).order_by(StaffRequest.created_at).all()
    return {
        "exported_from": "Helpdesk AI (student project demo)",
        "note": "Chats with the AI assistant are stored only in your browser. Use 'Download chats on this device'.",
        "profile": {"name": user.name, "email": user.email, "programme": user.programme, "year": user.year,
                    "interests": user.interests, "extra_credits": user.extra_credits, "created": _iso(user.created_at)},
        "requests": [{
            "ticket": r.ref, "created": _iso(r.created_at), "status": r.status, "category": r.category,
            "priority": r.priority, "question": r.question, "ai_summary": r.ai_summary, "chat_transcript": r.transcript,
            "rating_of_staff_answer": r.staff_rating,
            "timeline": [{"time": _iso(m.created_at), "from": m.author_role, "type": m.kind, "text": m.body}
                         for m in r.messages if m.kind != "note"],
            "attachments": [{"name": a.filename, "type": a.mime, "bytes": a.size} for a in r.attachments],
        } for r in reqs],
        "plan": [{"course": p.code, "term": p.term, "status": p.status} for p in
                 PlannedCourse.query.filter_by(user_id=user.id)],
        "favourite_courses": [f.code for f in Favourite.query.filter_by(user_id=user.id)],
        "course_reviews": [{"course": r.code, "stars": r.rating, "text": r.text, "date": _iso(r.created_at)}
                           for r in CourseReview.query.filter_by(user_id=user.id)],
        "room_bookings": [{"room": b.room_id, "day": _iso(b.day), "hour": b.hour}
                          for b in RoomBooking.query.filter_by(user_id=user.id)],
        "appointments": [{"service": a.service, "day": _iso(a.day), "time": a.time, "mode": a.mode, "topic": a.topic}
                         for a in Appointment.query.filter_by(user_id=user.id)],
        "checklist_done": [c.item_id for c in ChecklistDone.query.filter_by(user_id=user.id)],
        "notifications": [{"time": _iso(n.created_at), "text": n.text, "read": n.read}
                          for n in Notification.query.filter_by(user_id=user.id)],
        "push_subscriptions": PushSubscription.query.filter_by(user_id=user.id).count(),
    }


def delete_account(user):
    """Remove the account and everything linked to it; requests stay for statistics, anonymised."""
    for r in StaffRequest.query.filter_by(user_id=user.id).all():
        for a in r.attachments:
            try:
                os.remove(attachment_path(a))
            except OSError:
                pass
            db.session.delete(a)
        r.name, r.email, r.transcript, r.user_id = "Deleted account", "", "", None
        r.question = "[removed at the student's request]"
        for m in r.messages:
            if m.author_role == "student":
                m.body, m.author_name = "[removed]", ""
    for model in (PlannedCourse, Favourite, CourseReview, RoomBooking, Appointment, ChecklistDone, Notification,
                  PushSubscription):
        model.query.filter_by(user_id=user.id).delete()
    db.session.delete(user)
    db.session.commit()
