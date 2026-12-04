import json

from flask import abort, flash, redirect, render_template, request, url_for

from ..extensions import db
from ..models import Course, CourseVersion, ScrapeRun
from ..services import data_loader, refresh
from ..services.diff import field_diffs
from .auth import admin_required
from .routes import bp


@bp.get("/data")
@admin_required
def data():
    runs = ScrapeRun.query.order_by(ScrapeRun.id.desc()).limit(10).all()
    pending = (CourseVersion.query.filter_by(status="pending")
               .order_by(CourseVersion.created_at, CourseVersion.code).all())
    courses = Course.query.order_by(Course.last_checked, Course.code).all()
    return render_template("admin/data.html", runs=runs, pending=pending, courses=courses,
                           live_running=refresh.running_live_scrape())


@bp.post("/data/refresh")
@admin_required
def data_refresh():
    source = request.form.get("source")
    if source == "live":
        run = refresh.start_live_scrape()
        flash(f"Live re-scrape started (run {run.id}). It waits at least 10 seconds between pages, "
              "so reload this page to see the result.")
    elif source == "sample":
        run = refresh.refresh_sample()
        flash(f"Sample file re-checked: {run.message}")
    elif source == "import":
        upload = request.files.get("file")
        if not upload or not upload.filename:
            flash("Choose a JSON file to import.")
            return redirect(url_for("admin.data"))
        try:
            payload = json.loads(upload.read().decode("utf-8"))
            records = payload["courses"] if isinstance(payload, dict) else payload
            if not isinstance(records, list):
                raise ValueError("expected a list of courses")
        except (UnicodeDecodeError, json.JSONDecodeError, KeyError, ValueError) as exc:
            flash(f"Could not read that file: {exc}")
            return redirect(url_for("admin.data"))
        # A file that says {"sample": true} holds invented courses and keeps that label.
        is_sample = isinstance(payload, dict) and payload.get("sample") is True
        run = refresh.refresh_from_records(records, "import",
                                           full_snapshot=request.form.get("full") == "1",
                                           sample=is_sample)
        flash(f"Import {'failed' if run.status == 'failed' else 'checked'}: {run.message}")
    else:
        abort(400)
    return redirect(url_for("admin.data"))


@bp.get("/data/change/<int:version_id>")
@admin_required
def data_change(version_id):
    version = db.get_or_404(CourseVersion, version_id)
    diffs = field_diffs(version.previous if version.change != "added" else None,
                        version.data if version.change != "removed" else {})
    return render_template("admin/change.html", v=version, diffs=diffs)


@bp.post("/data/change/<int:version_id>")
@admin_required
def data_change_decide(version_id):
    version = db.get_or_404(CourseVersion, version_id)
    action = request.form.get("action")
    try:
        if action == "approve":
            data_loader.approve(version)
            flash(f"Approved: {version.code} ({version.change}). Students see it now.")
        elif action == "reject":
            data_loader.reject(version)
            flash(f"Rejected: {version.code} ({version.change}).")
        else:
            abort(400)
    except ValueError as exc:
        flash(str(exc))
    return redirect(url_for("admin.data"))


@bp.post("/data/approve-all")
@admin_required
def data_approve_all():
    pending = CourseVersion.query.filter_by(status="pending").order_by(CourseVersion.id).all()
    for version in pending:
        data_loader.approve(version)
    flash(f"Approved {len(pending)} change(s).")
    return redirect(url_for("admin.data"))


@bp.get("/data/course/<code>")
@admin_required
def data_history(code):
    versions = (CourseVersion.query.filter_by(code=code.upper())
                .order_by(CourseVersion.created_at.desc(), CourseVersion.id.desc()).all())
    if not versions:
        abort(404)
    course = Course.query.filter_by(code=code.upper()).first()
    return render_template("admin/history.html", code=code.upper(), versions=versions, course=course)
