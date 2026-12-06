import csv
import io

from flask import Blueprint, Response, abort, current_app, flash, redirect, render_template, request, url_for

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
    """Staff login: a staff account (email + password) or the shared staff password from the environment."""
    accounts.ensure_demo_accounts()
    error = None
    if request.method == "POST":
        email = (request.form.get("email") or "").strip()
        password = request.form.get("password", "")
        if email:
            user = accounts.authenticate(email, password)
            if user is not None and user.is_staff:
                accounts.log_in(user)
                return redirect(safe_next(request.args.get("next")))
            error = "Wrong email or password, or not a staff account."
        elif check_password(password):
            log_in()
            return redirect(safe_next(request.args.get("next")))
        else:
            error = "Wrong password." if admin_enabled() else "Shared staff password is not configured."
    status = 401 if error else 200
    return render_template("admin/login.html", error=error, enabled=admin_enabled(),
                           demo=current_app.config.get("DEMO_ACCOUNTS")), status


@bp.post("/logout")
def logout():
    log_out()
    accounts.log_out()
    return redirect(url_for("public.home"))


def _staff_name():
    user = accounts.current_user()
    return user.name if user is not None and user.is_staff else "Helpdesk staff"


def _ticket_page(req, error=None, suggestion=None, status=200):
    from ..models import User

    staff = User.query.filter_by(role="staff").order_by(User.name).all()
    return render_template("admin/ticket.html", req=req, statuses=tickets.STATUSES, error=error,
                           suggestion=suggestion, staff=staff), status


@bp.get("/tickets/<int:req_id>")
@admin_required
def ticket(req_id):
    return _ticket_page(db.get_or_404(StaffRequest, req_id))


@bp.post("/tickets/<int:req_id>/suggest")
@admin_required
@limiter.limit("20 per minute")
def ticket_suggest(req_id):
    """The AI drafts a reply; staff edit it in the reply box before sending."""
    from ..services.engine import get_assistant, get_embedder
    from ..services.helpdesk import suggest_reply

    req = db.get_or_404(StaffRequest, req_id)
    text, source = suggest_reply(get_assistant(), req, get_embedder())
    return _ticket_page(req, suggestion={"text": text, "source": source})


@bp.post("/tickets/<int:req_id>/assign")
@admin_required
def ticket_assign(req_id):
    from ..models import User

    req = db.get_or_404(StaffRequest, req_id)
    value = request.form.get("assigned_to", "")
    if value == "me":
        me = accounts.current_user()
        value = str(me.id) if me is not None and me.is_staff else ""
    user = db.session.get(User, int(value)) if value.isdigit() else None
    if user is not None and not user.is_staff:
        abort(400)
    req.assigned_to = user
    if user is not None:
        tickets.add_message(req, "system", _staff_name(), f"Assigned to {user.name}", kind="note")
    db.session.commit()
    flash(f"Assigned to {user.name}." if user else "Unassigned.")
    return redirect(request.form.get("next") or url_for("admin.ticket", req_id=req.id), code=303)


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
        return _ticket_page(req, error="Write a reply or choose a new status.", status=400)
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
    """Ticket queue with filters (status, category, priority, assignee) and search."""
    from sqlalchemy import or_

    from ..models import User
    from ..services.helpdesk import CATEGORIES

    f = {k: request.args.get(k, "") for k in ("show", "category", "priority", "assigned", "q")}
    f["show"] = f["show"] or "active"
    q = StaffRequest.query
    if f["show"] == "active":
        q = q.filter(StaffRequest.status.in_(("open", "in_progress")))
    elif f["show"] in tickets.STATUSES:
        q = q.filter_by(status=f["show"])
    if f["category"] in CATEGORIES:
        q = q.filter_by(category=f["category"])
    if f["priority"] in ("high", "normal", "low"):
        q = q.filter_by(priority=f["priority"])
    me = accounts.current_user()
    if f["assigned"] == "me" and me is not None:
        q = q.filter_by(assigned_to_id=me.id)
    elif f["assigned"] == "none":
        q = q.filter(StaffRequest.assigned_to_id.is_(None))
    if f["q"]:
        term = f"%{f['q'][:100]}%"
        ref = f["q"].upper().removeprefix("HD-").lstrip("0")
        conds = [StaffRequest.question.ilike(term), StaffRequest.name.ilike(term), StaffRequest.email.ilike(term),
                 StaffRequest.ai_summary.ilike(term)]
        if ref.isdigit():
            conds.append(StaffRequest.id == int(ref))
        q = q.filter(or_(*conds))
    order = db.case({"high": 0, "normal": 1, "low": 2}, value=StaffRequest.priority)
    items = q.order_by(order, StaffRequest.created_at.desc()).limit(200).all()
    staff = User.query.filter_by(role="staff").order_by(User.name).all()
    return render_template("admin/queue.html", items=items, f=f, show=f["show"], categories=CATEGORIES,
                           staff=staff, me=me)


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


# --- FAQ editing and unanswered questions -------------------------------------------

@bp.get("/faq")
@admin_required
def faq_list():
    from ..services import faq_admin

    return render_template("admin/faq.html", entries=faq_admin.entries())


@bp.route("/faq/new", methods=["GET", "POST"])
@bp.route("/faq/<int:entry_id>/edit", methods=["GET", "POST"])
@admin_required
def faq_edit(entry_id=None):
    from ..models import FaqEntry
    from ..services import faq_admin
    from ..services.helpdesk import CATEGORIES

    entry = db.get_or_404(FaqEntry, entry_id) if entry_id else None
    src = request.form if request.method == "POST" else request.args
    form = {"category": src.get("category") or (entry.category if entry else ""),
            "q": (src.get("q") or (entry.q if entry else "")).strip(),
            "a": (src.get("a") or (entry.a if entry else "")).strip()}
    errors = {}
    if request.method == "POST":
        errors = faq_admin.validate(form["category"], form["q"], form["a"])
        if not errors:
            faq_admin.save(entry_id, form["category"], form["q"], form["a"])
            flash("FAQ saved. The assistant uses it from now on.")
            return redirect(url_for("admin.faq_list"), code=303)
    return render_template("admin/faq_edit.html", entry=entry, form=form, errors=errors,
                           categories=CATEGORIES), (400 if errors else 200)


@bp.post("/faq/<int:entry_id>/delete")
@admin_required
def faq_delete(entry_id):
    from ..services import faq_admin

    faq_admin.delete(entry_id)
    flash("FAQ entry deleted.")
    return redirect(url_for("admin.faq_list"), code=303)


@bp.get("/unanswered")
@admin_required
def unanswered():
    from ..services import faq_admin

    return render_template("admin/unanswered.html", items=faq_admin.unanswered())


# --- reports ---------------------------------------------------------------------

def _csv_response(rows, filename):
    buf = io.StringIO()
    writer = csv.writer(buf)
    for row in rows:
        writer.writerow([_csv_safe(str(v)) if isinstance(v, str) else v for v in row])
    return Response(buf.getvalue(), mimetype="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f"attachment; filename={filename}"})


@bp.get("/export/tickets.csv")
@admin_required
def export_tickets():
    rows = [["ticket", "created", "status", "priority", "category", "source", "assigned_to", "first_reply_hours",
             "staff_rating", "question", "ai_summary"]]
    for r in StaffRequest.query.order_by(StaffRequest.created_at).all():
        hours = round((r.first_reply_at - r.created_at).total_seconds() / 3600, 1) if r.first_reply_at else ""
        rows.append([r.ref, r.created_at.isoformat(timespec="minutes"), r.status, r.priority, r.category or "",
                     r.source, r.assigned_to.name if r.assigned_to else "", hours, r.staff_rating or "",
                     r.question, r.ai_summary])
    return _csv_response(rows, "tickets.csv")


@bp.get("/export/analytics.csv")
@admin_required
def export_analytics():
    days = request.args.get("days", "30")
    s = stats.dashboard(int(days) if days in ("7", "30", "365") else None)
    rows = [["metric", "value"],
            ["period_days", s["days"] or "all"], ["chat_questions", s["chat_total"]], ["ai_solved", s["ai_solved"]],
            ["ai_solve_rate", s["ai_solve_rate"] if s["ai_solve_rate"] is not None else ""],
            ["requests_to_staff", s["requests_total"]],
            ["avg_first_reply_hours", s["avg_response_hours"] if s["avg_response_hours"] is not None else ""],
            ["chat_rating_avg", s["chat_rating_avg"] or ""], ["staff_rating_avg", s["staff_rating_avg"] or ""]]
    rows += [[f"tickets_{k}", v] for k, v in s["by_status"].items()]
    rows += [[f"chat_category_{b['category']}", b["chat"]] for b in s["busiest"]]
    rows += [[f"tickets_category_{b['category']}", b["tickets"]] for b in s["busiest"]]
    rows += [[f"top_question_{i + 1}", f"{q['question']} ({q['count']})"] for i, q in enumerate(s["top_questions"])]
    return _csv_response(rows, "analytics.csv")
