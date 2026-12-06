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
    status = db.Column(db.String(10), nullable=False, default="open", index=True)  # open / resolved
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

    log = db.relationship("QuestionLog")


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
