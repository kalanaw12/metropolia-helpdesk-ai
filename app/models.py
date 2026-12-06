import hashlib
import json
from datetime import UTC, datetime

from .extensions import db


def utcnow():
    return datetime.now(UTC).replace(tzinfo=None)


class Course(db.Model):
    __tablename__ = "course"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(32), unique=True, nullable=False, index=True)
    name = db.Column(db.String(255), nullable=False)
    credits = db.Column(db.Float, nullable=False)
    programme = db.Column(db.String(255), nullable=False)
    language = db.Column(db.String(64), nullable=False)
    term = db.Column(db.String(64), nullable=False)
    objectives = db.Column(db.Text, nullable=False, default="")
    content = db.Column(db.Text, nullable=False, default="")
    prerequisites_text = db.Column(db.Text, nullable=False, default="")
    # JSON list of course codes named as prerequisites.
    prerequisite_codes_json = db.Column(db.Text, nullable=False, default="[]")
    assessment = db.Column(db.Text, nullable=False, default="")
    url = db.Column(db.String(500), nullable=False)
    # "scraped" or "sample"
    source = db.Column(db.String(16), nullable=False, default="sample")
    last_checked = db.Column(db.DateTime, nullable=False, default=utcnow)
    content_hash = db.Column(db.String(64), nullable=False, default="")

    CONTENT_FIELDS = (
        "name", "credits", "programme", "language", "term", "objectives",
        "content", "prerequisites_text", "prerequisite_codes", "assessment", "url",
    )

    @property
    def prerequisite_codes(self):
        return json.loads(self.prerequisite_codes_json or "[]")

    @prerequisite_codes.setter
    def prerequisite_codes(self, codes):
        self.prerequisite_codes_json = json.dumps(list(codes))

    def as_dict(self):
        data = {f: getattr(self, f) for f in self.CONTENT_FIELDS}
        data["code"] = self.code
        data["source"] = self.source
        data["last_checked"] = self.last_checked.isoformat()
        return data

    @staticmethod
    def hash_fields(data):
        payload = json.dumps(
            {f: data.get(f) for f in Course.CONTENT_FIELDS}, sort_keys=True, ensure_ascii=False
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class ScrapeRun(db.Model):
    """One data refresh: a live scrape, a re-read of the sample file or an import."""

    __tablename__ = "scrape_run"

    id = db.Column(db.Integer, primary_key=True)
    started_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    finished_at = db.Column(db.DateTime, nullable=True)
    source = db.Column(db.String(16), nullable=False)  # live / sample / import
    status = db.Column(db.String(16), nullable=False, default="running")  # running/done/blocked/failed
    message = db.Column(db.Text, nullable=False, default="")
    full_snapshot = db.Column(db.Boolean, nullable=False, default=False)
    added = db.Column(db.Integer, nullable=False, default=0)
    changed = db.Column(db.Integer, nullable=False, default=0)
    removed = db.Column(db.Integer, nullable=False, default=0)
    unchanged = db.Column(db.Integer, nullable=False, default=0)

    versions = db.relationship("CourseVersion", backref="run", lazy="dynamic")


class CourseVersion(db.Model):
    """History of a course. Pending versions wait for staff approval."""

    __tablename__ = "course_version"

    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(32), nullable=False, index=True)
    run_id = db.Column(db.Integer, db.ForeignKey("scrape_run.id"), nullable=True, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    change = db.Column(db.String(10), nullable=False)  # added / updated / removed
    status = db.Column(db.String(10), nullable=False, index=True)  # pending/approved/rejected
    data_json = db.Column(db.Text, nullable=False)
    previous_json = db.Column(db.Text, nullable=True)
    content_hash = db.Column(db.String(64), nullable=False)
    source = db.Column(db.String(16), nullable=False)
    reviewed_at = db.Column(db.DateTime, nullable=True)

    @property
    def data(self):
        return json.loads(self.data_json)

    @property
    def previous(self):
        return json.loads(self.previous_json) if self.previous_json else None


class SavedPlan(db.Model):
    """A study plan saved for sharing. Holds no personal data, only course codes.

    The token is the only way to find a plan, so it is long and random.
    """

    __tablename__ = "saved_plan"

    id = db.Column(db.Integer, primary_key=True)
    token = db.Column(db.String(32), unique=True, nullable=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
    interests = db.Column(db.String(300), nullable=False, default="")
    term = db.Column(db.String(32), nullable=False)
    completed_json = db.Column(db.Text, nullable=False, default="[]")
    codes_json = db.Column(db.Text, nullable=False, default="[]")

    @property
    def completed(self):
        return json.loads(self.completed_json)

    @property
    def codes(self):
        return json.loads(self.codes_json)


class QuestionLog(db.Model):
    """One asked question. Anonymous: no IP, no session, no user agent.

    The question text is scrubbed of emails, phone numbers and ID numbers
    before it is stored (see services/privacy.py).
    """

    __tablename__ = "question_log"

    id = db.Column(db.Integer, primary_key=True)
    public_id = db.Column(db.String(32), unique=True, nullable=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
    question = db.Column(db.String(500), nullable=False)
    lang = db.Column(db.String(2), nullable=False)
    intent = db.Column(db.String(16), nullable=False)
    status = db.Column(db.String(10), nullable=False)  # answered / refused
    reason = db.Column(db.String(32), nullable=False, default="")
    confidence = db.Column(db.Float, nullable=False, default=0.0)
    top_code = db.Column(db.String(32), nullable=True)
    latency_ms = db.Column(db.Integer, nullable=False, default=0)
    # "ask" (course question), "chat" (helpdesk assistant) or "api"
    source = db.Column(db.String(10), nullable=False, default="ask", server_default="ask", index=True)
    category = db.Column(db.String(40), nullable=True, index=True)  # helpdesk category
    summary = db.Column(db.String(200), nullable=False, default="", server_default="")

    feedback = db.relationship("Feedback", backref="log", cascade="all, delete-orphan")


class Feedback(db.Model):
    __tablename__ = "feedback"

    id = db.Column(db.Integer, primary_key=True)
    log_id = db.Column(db.Integer, db.ForeignKey("question_log.id"), nullable=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    helpful = db.Column(db.Boolean, nullable=False)
    rating = db.Column(db.Integer, nullable=True)  # 1-5 stars from the chat; empty for thumbs votes
    comment = db.Column(db.String(500), nullable=False, default="")


class StaffRequest(db.Model):
    """A request to staff: from the service request form, from the chat or from a refused answer.

    Requests from the form hold the student's name and email so staff could reply. They are
    deleted after RETENTION_DAYS like everything else (services/retention.py).
    """

    __tablename__ = "staff_request"

    id = db.Column(db.Integer, primary_key=True)
    log_id = db.Column(db.Integer, db.ForeignKey("question_log.id", ondelete="SET NULL"),
                       nullable=True, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
    question = db.Column(db.String(500), nullable=False)
    # open ("Sent") / in_progress ("In progress") / resolved ("Solved")
    status = db.Column(db.String(12), nullable=False, default="open", index=True)
    staff_note = db.Column(db.Text, nullable=False, default="")
    resolved_at = db.Column(db.DateTime, nullable=True)
    name = db.Column(db.String(100), nullable=False, default="", server_default="")
    email = db.Column(db.String(200), nullable=False, default="", server_default="")
    category = db.Column(db.String(40), nullable=True, index=True)
    ai_summary = db.Column(db.String(300), nullable=False, default="", server_default="")
    transcript = db.Column(db.Text, nullable=False, default="", server_default="")  # the chat, from the chat
    priority = db.Column(db.String(10), nullable=False, default="normal", server_default="normal", index=True)
    # "form" (service request form), "chat" (from an AI answer) or "refusal" (an unanswered question)
    source = db.Column(db.String(10), nullable=False, default="refusal", server_default="refusal")
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="SET NULL"), nullable=True, index=True)
    assigned_to_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="SET NULL"), nullable=True, index=True)
    updated_at = db.Column(db.DateTime, nullable=True)
    first_reply_at = db.Column(db.DateTime, nullable=True)  # for the average response time
    staff_rating = db.Column(db.Integer, nullable=True)  # 1-5 from the student after "Solved"
    staff_rating_comment = db.Column(db.String(500), nullable=False, default="", server_default="")

    log = db.relationship("QuestionLog")
    user = db.relationship("User", foreign_keys=[user_id])
    assigned_to = db.relationship("User", foreign_keys=[assigned_to_id])
    messages = db.relationship("TicketMessage", back_populates="request", cascade="all, delete-orphan",
                               order_by="TicketMessage.created_at")
    attachments = db.relationship("Attachment", back_populates="request", cascade="all, delete-orphan",
                                  order_by="Attachment.created_at")

    @property
    def ref(self):
        return f"HD-{self.id:05d}"


class User(db.Model):
    """A student or a staff member. Passwords are stored as salted hashes only."""

    __tablename__ = "user"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(200), nullable=False, unique=True, index=True)
    name = db.Column(db.String(100), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(10), nullable=False, default="student", index=True)  # student / staff
    programme = db.Column(db.String(120), nullable=False, default="", server_default="")
    year = db.Column(db.Integer, nullable=True)
    interests = db.Column(db.String(300), nullable=False, default="", server_default="")
    extra_credits = db.Column(db.Integer, nullable=False, default=0, server_default="0")  # done before / elsewhere
    walkthrough_seen_at = db.Column(db.DateTime, nullable=True)  # the first-login walkthrough, shown once
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    @property
    def is_staff(self):
        return self.role == "staff"


class TicketMessage(db.Model):
    """One entry in a ticket's timeline: a message or a status change."""

    __tablename__ = "ticket_message"

    id = db.Column(db.Integer, primary_key=True)
    request_id = db.Column(db.Integer, db.ForeignKey("staff_request.id", ondelete="CASCADE"),
                           nullable=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    author_role = db.Column(db.String(10), nullable=False)  # student / staff / system
    author_name = db.Column(db.String(100), nullable=False, default="")
    kind = db.Column(db.String(10), nullable=False, default="message")  # message / status
    body = db.Column(db.Text, nullable=False, default="")

    request = db.relationship("StaffRequest", back_populates="messages")
    attachments = db.relationship("Attachment", back_populates="message")


class Attachment(db.Model):
    """A file on a request: an image or a PDF, stored under instance/uploads with a random name."""

    __tablename__ = "attachment"

    id = db.Column(db.Integer, primary_key=True)
    request_id = db.Column(db.Integer, db.ForeignKey("staff_request.id", ondelete="CASCADE"),
                           nullable=False, index=True)
    message_id = db.Column(db.Integer, db.ForeignKey("ticket_message.id", ondelete="SET NULL"), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    filename = db.Column(db.String(120), nullable=False)  # cleaned original name, shown to people
    stored_name = db.Column(db.String(64), nullable=False, unique=True)
    mime = db.Column(db.String(40), nullable=False)
    size = db.Column(db.Integer, nullable=False)

    request = db.relationship("StaffRequest", back_populates="attachments")
    message = db.relationship("TicketMessage", back_populates="attachments")


class Notification(db.Model):
    """In-app notification (the bell): a staff reply or a status change."""

    __tablename__ = "notification"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
    text = db.Column(db.String(300), nullable=False)
    url = db.Column(db.String(300), nullable=False, default="")
    read = db.Column(db.Boolean, nullable=False, default=False, index=True)
    key = db.Column(db.String(60), nullable=True, index=True)  # e.g. "deadline:<id>": sent once


class Meta(db.Model):
    """Small key/value table, e.g. where the current data came from."""

    __tablename__ = "meta"

    key = db.Column(db.String(64), primary_key=True)
    value = db.Column(db.Text, nullable=False)

    @staticmethod
    def get(key, default=None):
        row = db.session.get(Meta, key)
        return row.value if row else default

    @staticmethod
    def set(key, value):
        row = db.session.get(Meta, key)
        if row is None:
            db.session.add(Meta(key=key, value=value))
        else:
            row.value = value


class PlannedCourse(db.Model):
    """A course in a student's own plan: planned for a term, or already completed."""

    __tablename__ = "planned_course"
    __table_args__ = (db.UniqueConstraint("user_id", "code", name="uq_planned_user_code"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True)
    code = db.Column(db.String(20), nullable=False)
    term = db.Column(db.String(30), nullable=False, default="")
    status = db.Column(db.String(10), nullable=False, default="planned")  # planned / completed
    added_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class CourseReview(db.Model):
    """A student's star rating and short review of a course (one per student and course)."""

    __tablename__ = "course_review"
    __table_args__ = (db.UniqueConstraint("user_id", "code", name="uq_review_user_code"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True)
    code = db.Column(db.String(20), nullable=False, index=True)
    rating = db.Column(db.Integer, nullable=False)
    text = db.Column(db.String(1000), nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    user = db.relationship("User")


class Favourite(db.Model):
    """A saved (favourite) course."""

    __tablename__ = "favourite"
    __table_args__ = (db.UniqueConstraint("user_id", "code", name="uq_favourite_user_code"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True)
    code = db.Column(db.String(20), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class RoomBooking(db.Model):
    """A one-hour study room booking."""

    __tablename__ = "room_booking"
    __table_args__ = (db.UniqueConstraint("room_id", "day", "hour", name="uq_room_slot"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True)
    room_id = db.Column(db.String(30), nullable=False)
    day = db.Column(db.Date, nullable=False, index=True)
    hour = db.Column(db.Integer, nullable=False)  # start hour, 8-19
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class Appointment(db.Model):
    """An appointment with study affairs, a counsellor or the international office."""

    __tablename__ = "appointment"
    __table_args__ = (db.UniqueConstraint("service", "day", "time", name="uq_service_slot"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True)
    service = db.Column(db.String(30), nullable=False)
    day = db.Column(db.Date, nullable=False, index=True)
    time = db.Column(db.String(5), nullable=False)  # "09:30"
    mode = db.Column(db.String(10), nullable=False, default="campus")  # campus / online
    topic = db.Column(db.String(300), nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    user = db.relationship("User")


class ChecklistDone(db.Model):
    """A ticked item on the new student checklist."""

    __tablename__ = "checklist_done"
    __table_args__ = (db.UniqueConstraint("user_id", "item_id", name="uq_checklist_user_item"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True)
    item_id = db.Column(db.String(40), nullable=False)
    done_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class FaqEntry(db.Model):
    """An FAQ entry staff can edit. Empty table: the sample FAQ in data/faq.json is used."""

    __tablename__ = "faq_entry"

    id = db.Column(db.Integer, primary_key=True)
    item_id = db.Column(db.String(40), nullable=False, unique=True)
    category = db.Column(db.String(40), nullable=False)
    q = db.Column(db.String(300), nullable=False)
    a = db.Column(db.Text, nullable=False)
    source = db.Column(db.String(10), nullable=False, default="staff")  # sample / staff
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class PushSubscription(db.Model):
    """A browser's Web Push subscription for a user (phase 6)."""

    __tablename__ = "push_subscription"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id", ondelete="CASCADE"), nullable=False, index=True)
    endpoint = db.Column(db.String(600), nullable=False, unique=True)
    p256dh = db.Column(db.String(200), nullable=False)
    auth = db.Column(db.String(100), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
