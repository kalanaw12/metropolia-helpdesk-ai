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
