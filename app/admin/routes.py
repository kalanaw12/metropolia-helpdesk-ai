import csv
import io

from flask import Blueprint, Response, abort, flash, redirect, render_template, request, url_for

from ..extensions import db, limiter
from ..models import QuestionLog, StaffRequest, utcnow
from ..services import accounts, retention, stats, tickets
from .auth import admin_enabled, admin_required, check_password, log_in, log_out, safe_next

bp = Blueprint("admin", __name__, url_prefix="/staff")


@bp.after_request
def no_cache(response):
    # Staff pages must not be cached by browsers or proxies.
    response.headers["Cache-Control"] = "no-store"
    return response


@bp.route("/login", methods=["GET", "POST"])
@limiter.limit("10 per minute", methods=["POST"])
def login():
    error = None
    if request.method == "POST":
        if check_password(request.form.get("password", "")):
            log_in()
            return redirect(safe_next(request.args.get("next")))
        error = "Wrong password." if admin_enabled() else "Admin login is not configured."
    status = 401 if error else 200
    return render_template("admin/login.html", error=error, enabled=admin_enabled()), status


@bp.post("/logout")
def logout():
    log_out()
    accounts.log_out()
    return redirect(url_for("public.home"))


def _staff_name():
    user = accounts.current_user()
    return user.name if user is not None and user.is_staff else "Helpdesk staff"


@bp.get("/tickets/<int:req_id>")
@admin_required
def ticket(req_id):
    req = db.get_or_404(StaffRequest, req_id)
    return render_template("admin/ticket.html", req=req, statuses=tickets.STATUSES, error=None)


@bp.post("/tickets/<int:req_id>")
@admin_required
def ticket_reply(req_id):
    """Staff reply and/or status change. The student sees it in the timeline and gets a notification."""
    req = db.get_or_404(StaffRequest, req_id)
    body = (request.form.get("message") or "").strip()
    status = request.form.get("status") or req.status
    if status not in tickets.STATUSES:
        abort(400)
    if body:
        tickets.staff_reply(req, _staff_name(), body, status if status != req.status else None)
        flash("Reply sent to the student.")
    elif status != req.status:
        tickets.set_status(req, status, _staff_name())
        flash("Status changed.")
    else:
        return render_template("admin/ticket.html", req=req, statuses=tickets.STATUSES,
                               error="Write a reply or choose a new status."), 400
    db.session.commit()
    return redirect(url_for("admin.ticket", req_id=req.id), code=303)


@bp.get("/")
@admin_required
def dashboard():
    days = request.args.get("days", "30")
    days = int(days) if days in ("7", "30", "365") else None
    retention.purge_if_due()
    return render_template("admin/dashboard.html", s=stats.dashboard(days))


@bp.get("/queue")
@admin_required
def queue():
    show = request.args.get("show", "open")
    q = StaffRequest.query
    if show in ("open", "resolved"):
        q = q.filter_by(status=show)
    items = q.order_by(StaffRequest.created_at.desc()).limit(200).all()
    return render_template("admin/queue.html", items=items, show=show)


@bp.post("/queue/<int:item_id>")
@admin_required
def queue_update(item_id):
    item = db.get_or_404(StaffRequest, item_id)
    item.staff_note = (request.form.get("note") or "").strip()[:2000]
    action = request.form.get("action")
    if action == "resolve":
        item.status, item.resolved_at = "resolved", utcnow()
        flash("Marked as resolved.")
    elif action == "reopen":
        item.status, item.resolved_at = "open", None
        flash("Reopened.")
    else:
        flash("Note saved.")
    db.session.commit()
    return redirect(url_for("admin.queue", show=request.form.get("show", "open")))


@bp.get("/export.csv")
@admin_required
def export_csv():
    """Anonymised question log. Questions were scrubbed of personal data when stored."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["date", "question", "language", "type", "status", "reason", "confidence",
                     "course", "ms", "helpful_votes", "unhelpful_votes"])
    for log in QuestionLog.query.order_by(QuestionLog.created_at).yield_per(500):
        up = sum(1 for f in log.feedback if f.helpful)
        down = sum(1 for f in log.feedback if not f.helpful)
        writer.writerow([log.created_at.date().isoformat(), _csv_safe(log.question), log.lang,
                         log.intent, log.status, log.reason, f"{log.confidence:.3f}",
                         log.top_code or "", log.latency_ms, up, down])
    return Response(buf.getvalue(), mimetype="text/csv; charset=utf-8", headers={
        "Content-Disposition": f'attachment; filename="question-log-{utcnow():%Y%m%d}.csv"'})


def _csv_safe(text):
    # Stop spreadsheet apps from running a question as a formula.
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text
