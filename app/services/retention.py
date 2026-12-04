"""Deletes old question logs, feedback, staff requests and saved plans.

Runs once a day at most (checked when the app starts and when staff open the
dashboard), and on demand with `python -m flask --app app purge-old-data`.
"""

import logging
from datetime import datetime, timedelta

from flask import current_app

from ..extensions import db
from ..models import Meta, QuestionLog, SavedPlan, StaffRequest, utcnow

log = logging.getLogger("studyguide.retention")


def purge(now=None):
    now = now or utcnow()
    cfg = current_app.config
    log_cutoff = now - timedelta(days=cfg["RETENTION_DAYS"])
    plan_cutoff = now - timedelta(days=cfg["PLAN_RETENTION_DAYS"])

    old_ids = [i for (i,) in db.session.query(QuestionLog.id).filter(QuestionLog.created_at < log_cutoff)]
    if old_ids:
        StaffRequest.query.filter(StaffRequest.log_id.in_(old_ids)).update(
            {StaffRequest.log_id: None}, synchronize_session=False)
    counts = {
        "staff_requests": StaffRequest.query.filter(StaffRequest.created_at < log_cutoff)
        .delete(synchronize_session=False),
        "questions": 0,
        "plans": SavedPlan.query.filter(SavedPlan.created_at < plan_cutoff).delete(synchronize_session=False),
    }
    # ORM delete so feedback rows go with their question (cascade).
    for entry in QuestionLog.query.filter(QuestionLog.id.in_(old_ids)).all():
        db.session.delete(entry)
        counts["questions"] += 1
    Meta.set("last_purge", now.isoformat(timespec="seconds"))
    db.session.commit()
    log.info("old data purged", extra={"fields": counts})
    return counts


def purge_if_due(now=None):
    now = now or utcnow()
    last = Meta.get("last_purge")
    if last and now - datetime.fromisoformat(last) < timedelta(days=1):
        return None
    return purge(now)
