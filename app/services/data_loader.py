"""Writes course records into the database and tracks where the data came from."""

import json
import logging
from datetime import datetime
from pathlib import Path

from ..config import BASE_DIR
from ..extensions import db
from ..models import Course, Meta, utcnow

log = logging.getLogger("studyguide.data")

SAMPLE_PATH = BASE_DIR / "data" / "sample_courses.json"
REQUIRED = ("code", "name", "credits", "programme", "language", "term")


def normalise(raw):
    missing = [f for f in REQUIRED if raw.get(f) in (None, "")]
    if missing:
        raise ValueError(f"course {raw.get('code', '?')} is missing {', '.join(missing)}")
    return {
        "code": str(raw["code"]).strip().upper(),
        "name": str(raw["name"]).strip(),
        "credits": float(raw["credits"]),
        "programme": str(raw["programme"]).strip(),
        "language": str(raw["language"]).strip(),
        "term": str(raw["term"]).strip(),
        "objectives": (raw.get("objectives") or "").strip(),
        "content": (raw.get("content") or "").strip(),
        "prerequisites_text": (raw.get("prerequisites_text") or "").strip(),
        "prerequisite_codes": [c.strip().upper() for c in raw.get("prerequisite_codes") or []],
        "assessment": (raw.get("assessment") or "").strip(),
        "url": (raw.get("url") or "").strip(),
    }


def load_courses(records, source, checked_at=None):
    """Insert or update courses. Returns counts of added/updated/unchanged."""
    checked_at = checked_at or utcnow()
    counts = {"added": 0, "updated": 0, "unchanged": 0}
    for raw in records:
        data = normalise(raw)
        new_hash = Course.hash_fields(data)
        course = Course.query.filter_by(code=data["code"]).first()
        if course is None:
            course = Course(code=data["code"])
            db.session.add(course)
            counts["added"] += 1
        elif course.content_hash == new_hash:
            course.last_checked = checked_at
            counts["unchanged"] += 1
            continue
        else:
            counts["updated"] += 1
        for key, value in data.items():
            if key != "code":
                setattr(course, key, value)
        course.source = source
        course.content_hash = new_hash
        course.last_checked = checked_at

    Meta.set("data_source", source)
    Meta.set("data_loaded_at", checked_at.isoformat(timespec="seconds"))
    bump_data_version()
    db.session.commit()
    log.info("courses loaded", extra={"fields": {"source": source, **counts}})
    return counts


def bump_data_version():
    current = int(Meta.get("data_version", "0"))
    Meta.set("data_version", str(current + 1))


def load_sample(path=SAMPLE_PATH):
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    return load_courses(payload["courses"], source="sample")


def data_status():
    loaded = Meta.get("data_loaded_at")
    return {
        "source": Meta.get("data_source", "none"),
        "loaded_at": datetime.fromisoformat(loaded) if loaded else None,
        "count": Course.query.count(),
    }
