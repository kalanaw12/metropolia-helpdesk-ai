"""Writes course records into the database, with version history.

Two ways in:
- load_courses(): trusted loads from the command line (scrape.py, the sample
  file). Changes are applied at once and recorded as approved versions.
- stage_courses(): refreshes started by staff in the admin area. Changes are
  stored as pending versions and only reach students after staff approve them.
"""

import json
import logging
from datetime import datetime
from pathlib import Path

from ..config import BASE_DIR
from ..extensions import db
from ..models import Course, CourseVersion, Meta, utcnow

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


def snapshot(course):
    """The content of a course as a plain dict, the same shape normalise() returns."""
    data = {f: getattr(course, f) for f in Course.CONTENT_FIELDS}
    data["code"] = course.code
    return data


def _apply(course, data, source, checked_at):
    for key, value in data.items():
        if key != "code":
            setattr(course, key, value)
    course.source = source
    course.content_hash = Course.hash_fields(data)
    course.last_checked = checked_at


def _version(data, change, status, source, previous=None, run=None):
    return CourseVersion(
        code=data["code"], change=change, status=status, source=source, run=run,
        data_json=json.dumps(data, ensure_ascii=False),
        previous_json=json.dumps(previous, ensure_ascii=False) if previous else None,
        content_hash=Course.hash_fields(data),
        reviewed_at=utcnow() if status == "approved" else None,
    )


def load_courses(records, source, checked_at=None):
    """Trusted load: insert or update now. Returns counts of added/updated/unchanged."""
    checked_at = checked_at or utcnow()
    counts = {"added": 0, "updated": 0, "unchanged": 0}
    for raw in records:
        data = normalise(raw)
        course = Course.query.filter_by(code=data["code"]).first()
        if course is None:
            course = Course(code=data["code"])
            db.session.add(course)
            db.session.add(_version(data, "added", "approved", source))
            counts["added"] += 1
        elif course.content_hash == Course.hash_fields(data):
            course.last_checked = checked_at
            counts["unchanged"] += 1
            continue
        else:
            db.session.add(_version(data, "updated", "approved", source, previous=snapshot(course)))
            counts["updated"] += 1
        _apply(course, data, source, checked_at)

    Meta.set("data_source", source)
    Meta.set("data_loaded_at", checked_at.isoformat(timespec="seconds"))
    bump_data_version()
    db.session.commit()
    log.info("courses loaded", extra={"fields": {"source": source, **counts}})
    return counts


def stage_courses(records, source, run, full_snapshot=False, checked_at=None):
    """Compare a fresh batch with the live data; queue differences for review."""
    checked_at = checked_at or utcnow()
    seen = set()
    for raw in records:
        data = normalise(raw)
        seen.add(data["code"])
        new_hash = Course.hash_fields(data)
        course = Course.query.filter_by(code=data["code"]).first()
        if course is not None and course.content_hash == new_hash:
            course.last_checked = checked_at
            run.unchanged += 1
            continue
        if _already_pending(data["code"], new_hash):
            continue
        if course is None:
            db.session.add(_version(data, "added", "pending", source, run=run))
            run.added += 1
        else:
            db.session.add(_version(data, "updated", "pending", source,
                                    previous=snapshot(course), run=run))
            run.changed += 1
    if full_snapshot:
        for course in Course.query.filter(Course.code.notin_(seen)).all():
            data = snapshot(course)
            if not _already_pending(course.code, "removed"):
                v = _version(data, "removed", "pending", source, previous=data, run=run)
                v.content_hash = "removed"
                db.session.add(v)
                run.removed += 1
    db.session.commit()
    return run


def _already_pending(code, content_hash):
    return CourseVersion.query.filter_by(code=code, status="pending",
                                         content_hash=content_hash).first() is not None


def approve(version):
    if version.status != "pending":
        raise ValueError("only pending changes can be approved")
    course = Course.query.filter_by(code=version.code).first()
    if version.change == "removed":
        if course is not None:
            db.session.delete(course)
    else:
        if course is None:
            course = Course(code=version.code)
            db.session.add(course)
        # Live and imported data are real course data; only the sample file is "sample".
        _apply(course, version.data, "sample" if version.source == "sample" else "scraped",
               version.created_at)
    version.status = "approved"
    version.reviewed_at = utcnow()
    bump_data_version()
    db.session.commit()


def reject(version):
    if version.status != "pending":
        raise ValueError("only pending changes can be rejected")
    version.status = "rejected"
    version.reviewed_at = utcnow()
    db.session.commit()


def bump_data_version():
    current = int(Meta.get("data_version", "0"))
    Meta.set("data_version", str(current + 1))


def read_sample(path=SAMPLE_PATH):
    return json.loads(Path(path).read_text(encoding="utf-8"))["courses"]


def load_sample(path=SAMPLE_PATH):
    return load_courses(read_sample(path), source="sample")


def data_status():
    """What the students are looking at, worked out from the courses themselves.

    source is "sample", "scraped", "mixed" or "none".
    """
    from sqlalchemy import func

    counts = dict(db.session.query(Course.source, func.count()).group_by(Course.source).all())
    total = sum(counts.values())
    sample = counts.get("sample", 0)
    if not total:
        source = "none"
    elif sample == total:
        source = "sample"
    elif sample == 0:
        source = "scraped"
    else:
        source = "mixed"
    loaded = Meta.get("data_loaded_at")
    return {
        "source": source,
        "loaded_at": datetime.fromisoformat(loaded) if loaded else None,
        "count": total,
        "sample_count": sample,
    }
