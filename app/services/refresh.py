"""Data refreshes started by staff. Results are staged for review, never applied directly."""

import logging
import threading

from flask import current_app

from ..extensions import db
from ..models import ScrapeRun, utcnow
from . import scraper
from .data_loader import read_sample, stage_courses

log = logging.getLogger("studyguide.refresh")


def _finish(run, status, message):
    run.status = status
    run.message = message
    run.finished_at = utcnow()
    db.session.commit()


def refresh_from_records(records, source, full_snapshot, sample=False):
    """Stage a batch of course records.

    sample=True keeps the "sample data" label on the courses after approval,
    so invented courses can never pass as real ones.
    """
    run = ScrapeRun(source=source, full_snapshot=full_snapshot)
    db.session.add(run)
    db.session.commit()
    try:
        stage_courses(records, "sample" if sample else source, run, full_snapshot=full_snapshot)
    except (ValueError, KeyError, TypeError) as exc:
        db.session.rollback()
        _finish(run, "failed", f"Could not read the data: {exc}")
        return run
    _finish(run, "done", f"{run.added} new, {run.changed} changed, {run.removed} removed, "
                         f"{run.unchanged} unchanged. New and changed courses wait for review.")
    return run


def refresh_sample():
    return refresh_from_records(read_sample(), "sample", full_snapshot=True, sample=True)


def running_live_scrape():
    return ScrapeRun.query.filter_by(source="live", status="running").first()


def start_live_scrape(max_pages=50, background=True):
    """Start a live scrape. It waits >= 10 s between pages, so it runs in a thread."""
    existing = running_live_scrape()
    if existing:
        return existing
    run = ScrapeRun(source="live", full_snapshot=False)
    db.session.add(run)
    db.session.commit()
    app = current_app._get_current_object()
    run_id = run.id

    def work():
        with app.app_context():
            r = db.session.get(ScrapeRun, run_id)
            try:
                result = scraper.scrape(max_pages=max_pages)
                if result.blocked:
                    _finish(r, "blocked", result.message + ". Nothing changed. Use an import file "
                                                           "or the sample data instead.")
                    return
                stage_courses(result.courses, "live", r)
                _finish(r, "done", f"{result.message}. {r.added} new, {r.changed} changed, "
                                   f"{r.unchanged} unchanged.")
            except Exception as exc:  # keep the run record honest whatever happens
                log.exception("live scrape failed")
                db.session.rollback()
                _finish(r, "failed", f"Scrape failed: {exc}")

    if background:
        threading.Thread(target=work, name=f"scrape-{run_id}", daemon=True).start()
    else:
        work()
    return run
