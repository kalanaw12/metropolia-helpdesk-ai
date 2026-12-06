"""Helpdesk: home screen, FAQ, service request form and the PWA files. The chat is in app/chat."""

import re

from flask import (
    current_app,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)

from ..extensions import db, limiter
from ..i18n import tp
from ..services import question_log, tickets
from ..services.accounts import current_user
from ..services.helpdesk import CATEGORIES, faq_by_category
from .routes import bp

MAX_MESSAGE = 500
EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,190}\.[A-Za-z]{2,}$")


def _cat_key(category):
    return {"IT": "it", "Study Affairs": "study", "Library": "library",
            "International Office": "international", "Student Wellbeing": "wellbeing"}.get(category, "study")


@bp.get("/")
def home():
    groups = faq_by_category()
    return render_template("home.html", groups=groups, categories=CATEGORIES, cat_key=_cat_key)


@bp.get("/faq")
def faq():
    return render_template("faq.html", groups=faq_by_category(), categories=CATEGORIES, cat_key=_cat_key)


@bp.route("/request", methods=["GET", "POST"])
@limiter.limit("10 per minute", methods=["POST"])
def staff_request():
    """Service request form. Prefilled from a chat answer via ?category=&message=&log=."""
    src = request.form if request.method == "POST" else request.args
    user = current_user()
    form = {
        "name": (src.get("name") or (user.name if user else "")).strip(),
        "email": (src.get("email") or (user.email if user and "@" in user.email and "." in user.email.split("@")[-1]
                                       else "")).strip(),
        "category": src.get("category") if src.get("category") in CATEGORIES else "",
        "message": (src.get("message") or "").strip()[:MAX_MESSAGE],
        "log": (src.get("log") or "").strip()[:32],
    }
    entry = question_log.find(form["log"]) if form["log"] else None
    if entry is not None and entry.source != "chat":
        entry = None
    errors = {}
    if request.method == "POST":
        if not form["name"] or len(form["name"]) > 100:
            errors["name"] = tp("err_name")
        if user is not None and not form["email"]:
            pass  # logged in: staff reply in My requests, an email is optional
        elif not EMAIL_RE.match(form["email"]) or len(form["email"]) > 200:
            errors["email"] = tp("err_email")
        if not form["category"]:
            errors["category"] = tp("err_category")
        if len(form["message"]) < 5:
            errors["message"] = tp("err_message")
        if not errors:
            req = question_log.create_request(
                name=form["name"], email=form["email"] or (user.email if user else ""), category=form["category"],
                message=form["message"], source="chat" if entry else "form", entry=entry,
                user_id=user.id if user else None)
            try:
                tickets.save_attachments(req, request.files.getlist("files"))
            except tickets.AttachmentError as exc:
                db.session.delete(req)
                db.session.commit()
                errors["files"] = tp(str(exc))
            else:
                db.session.commit()
                session["last_request"] = {"ref": req.ref, "category": req.category, "id": req.id}
                return redirect(url_for("public.request_sent"), code=303)
    return render_template("request.html", form=form, errors=errors, categories=CATEGORIES,
                           cat_key=_cat_key, from_chat=entry is not None, user=user), (400 if errors else 200)


@bp.get("/request/sent")
def request_sent():
    last = session.pop("last_request", None)
    if not last:
        return redirect(url_for("public.staff_request"))
    return render_template("request_sent.html", ref=last["ref"], category=last["category"],
                           cat_key=_cat_key, req_id=last.get("id"), user=current_user())


# --- PWA --------------------------------------------------------------------

@bp.get("/manifest.webmanifest")
def manifest():
    return send_from_directory(current_app.static_folder, "manifest.webmanifest",
                               mimetype="application/manifest+json", max_age=3600)


@bp.get("/sw.js")
def service_worker():
    # Served from the root so it may control the whole app.
    resp = send_from_directory(current_app.static_folder, "sw.js", mimetype="text/javascript", max_age=0)
    resp.headers["Service-Worker-Allowed"] = "/"
    return resp

