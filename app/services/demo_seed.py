"""`flask seed-demo`: realistic demo content for reviewers (only when DEMO_ACCOUNTS is on).

Gives student@demo three requests (solved, in progress, urgent from the chat), a plan, a room booking and
notifications; adds course reviews; and spreads two weeks of anonymous chat activity so the staff
dashboard charts have something to show. Running it again changes nothing.
"""

import random
from datetime import timedelta

from ..extensions import db
from ..models import (
    Appointment,
    ChecklistDone,
    CourseReview,
    Favourite,
    Feedback,
    Notification,
    PlannedCourse,
    QuestionLog,
    RoomBooking,
    StaffRequest,
    User,
    utcnow,
)
from . import tickets
from .accounts import ensure_demo_accounts

CHAT_QUESTIONS = [
    ("How do I reset my password?", "IT"), ("Wifi does not work on my laptop", "IT"),
    ("What IT courses can I take?", "Study Affairs"), ("When does spring enrolment close?", "Study Affairs"),
    ("How do I get a transcript of records?", "Study Affairs"), ("Can I book a group study room?", "Library"),
    ("How long can I borrow a book?", "Library"), ("How do I apply for an exchange?", "International Office"),
    ("Residence permit letter", "International Office"), ("I feel stressed about exams", "Student Wellbeing"),
    ("Which machine learning courses are there?", "Study Affairs"), ("Where do I print on campus?", "IT"),
]


def seed():
    if not ensure_demo_accounts() and StaffRequest.query.filter(StaffRequest.user_id.isnot(None)).count():
        return 0
    student = User.query.filter_by(email="student@demo").first()
    other = User.query.filter_by(email="student2@demo").first()
    staff = User.query.filter_by(email="staff@demo").first()
    if student is None or StaffRequest.query.filter_by(user_id=student.id).count():
        return 0
    now = utcnow()

    def request(question, category, status, priority, source, days_ago, summary="", transcript=""):
        r = StaffRequest(name=student.name, email="", category=category, question=question, source=source,
                         priority=priority, ai_summary=summary or question, transcript=transcript, user_id=student.id,
                         created_at=now - timedelta(days=days_ago, hours=2))
        db.session.add(r)
        db.session.flush()
        return r

    solved = request("My student card does not open the library door.", "Library", "open", "normal", "form", 6)
    msg = tickets.add_message(solved, "staff", staff.name, "Thanks! Please bring the card to the info desk; "
                              "we re-activate it in a minute.")
    msg.created_at = now - timedelta(days=5, hours=20)
    solved.first_reply_at = msg.created_at
    solved.status, solved.resolved_at, solved.staff_rating = "resolved", now - timedelta(days=5), 5
    solved.assigned_to = staff

    permit = request("Can I get a certificate of studies in English for my residence permit?", "International Office",
                     "open", "normal", "chat", 2,
                     summary="Needs an English certificate of studies for a residence permit renewal.",
                     transcript="Student: How do I get a residence permit letter?\n"
                                "Assistant: You can ask the International Office for a certificate of studies.")
    msg = tickets.add_message(permit, "staff", staff.name, "Yes. I'll prepare it today: do you need it in paper "
                              "or as a PDF?")
    msg.created_at = now - timedelta(days=1, hours=22)
    permit.first_reply_at, permit.status, permit.assigned_to = msg.created_at, "in_progress", staff

    request("I'm locked out of Moodle and my exam is tomorrow.", "IT", "open", "high", "chat", 0,
            summary="Locked out of Moodle the day before an exam; password reset did not help.",
            transcript="Student: I'm locked out of Moodle and my exam is tomorrow\n"
                       "Assistant: Try the password reset service. This sounds urgent: a person can help.")
    db.session.add_all([PlannedCourse(user_id=student.id, code="SX-ICT101", term="Autumn", status="completed"),
                        PlannedCourse(user_id=student.id, code="SX-ICT102", term="Spring")])
    student.extra_credits = 55
    for user, code, stars, text in ((other, "SX-ICT101", 5, "Clear weekly tasks and friendly labs."),
                                    (other, "SX-DAT210", 4, "Lots of work but you learn a lot.")):
        if user:
            db.session.add(CourseReview(user_id=user.id, code=code, rating=stars, text=text))
    tickets.notify(student.id, f"Staff replied to {permit.ref}", f"/requests/{permit.id}")
    tickets.notify(student.id, f"{solved.ref} is now: Solved", f"/requests/{solved.id}")
    _bookings_and_saved(student, now)

    rng = random.Random(7)
    for day in range(14):
        for _ in range(rng.randint(3, 9)):
            q, cat = rng.choice(CHAT_QUESTIONS)
            refused = rng.random() < 0.12
            log = QuestionLog(public_id=f"demo{day}{rng.randint(0, 10**8)}", question=q, lang="en", intent="helpdesk",
                              status="refused" if refused else "answered", reason="error" if refused else "",
                              confidence=0.3 if refused else 0.9, latency_ms=rng.randint(900, 3500), source="chat",
                              category=cat, summary=q, created_at=now - timedelta(days=day, hours=rng.randint(0, 10)))
            db.session.add(log)
            if not refused and rng.random() < 0.35:
                stars = rng.choice((5, 5, 4, 4, 3))
                db.session.add(Feedback(log=log, helpful=stars >= 4, rating=stars, comment=""))
    db.session.commit()
    return 1


def _bookings_and_saved(student, now):
    """A study room booking, an appointment, saved courses, checklist ticks and an older read notification."""
    from . import campus

    days = campus.booking_days()
    weekdays = [d for d in days if d.weekday() < 5 and d > now.date()]
    if weekdays:
        db.session.add(RoomBooking(user_id=student.id, room_id="room-b", day=weekdays[0], hour=14))
    slots = campus.appointment_slots("counsellor")
    if slots:
        day = sorted(slots)[0]
        db.session.add(Appointment(user_id=student.id, service="counsellor", day=day, time=slots[day][0], mode="online",
                                   topic="Choosing electives for spring"))
    db.session.add_all([Favourite(user_id=student.id, code=c) for c in ("SX-DAT210", "SX-ICT120")])
    db.session.add_all([ChecklistDone(user_id=student.id, item_id=i)
                        for i in ("enrol", "it-account", "moodle", "kela")])
    db.session.add(Notification(user_id=student.id, text="Welcome! Ask the AI assistant anything about your studies.",
                                url="/", read=True, created_at=now - timedelta(days=7)))
