"""Helpdesk: home screen, AI chat, FAQ, service request form and the PWA files."""

import re
import time

from flask import (
    abort,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)

from ..extensions import limiter
from ..i18n import tp
from ..services import question_log
from ..services.engine import get_assistant, get_embedder
from ..services.helpdesk import CATEGORIES, faq_by_category
from ..services.helpdesk import ask as helpdesk_ask
from ..services.text import detect_language
from .routes import bp

HISTORY_KEY = "hd"
MAX_TURNS = 5
MAX_MESSAGE = 500
EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,190}\.[A-Za-z]{2,}$")


def _history():
    return session.get(HISTORY_KEY, [])


def _remember(question, reply_text, log_id, category):
    turns = _history()
    turns.append({"role": "user", "text": question[:400]})
    turns.append({"role": "assistant", "text": reply_text[:600], "log_id": log_id, "category": category})
    session[HISTORY_KEY] = turns[-2 * MAX_TURNS:]


def _answer(question):
    """Ask the assistant, log the turn and build what the page or the panel shows."""
    started = time.perf_counter()
    reply = helpdesk_ask(question, _history(), get_assistant(), get_embedder())
    took = (time.perf_counter() - started) * 1000
    entry = question_log.log_helpdesk(question, reply, detect_language(question), took)
    if reply.source == "gemini":
        intro = ""
    elif reply.source == "faq":
        intro = tp("hd_faq_intro_nokey") if reply.notice == "no_key" else tp("hd_faq_intro_error")
    else:
        intro = tp("hd_unavailable_nokey") if reply.notice == "no_key" else (
            tp("hd_unavailable_error") if reply.notice == "error" else tp("hd_no_answer"))
    _remember(question, reply.answer or intro, entry.public_id, reply.category)
    return {
        "ok": reply.source != "none",
        "source": reply.source,
        "notice": reply.notice,
        "intro": intro,
        "answer": reply.answer,
        "category": reply.category,
        "category_label": tp("cat_" + _cat_key(reply.category)),
        "confidence": reply.confidence,
        "confidence_label": tp("conf_" + reply.confidence),
        "summary": reply.summary,
        "log_id": entry.public_id,
        "request_url": url_for("public.staff_request", category=reply.category, message=question,
                               log=entry.public_id),
    }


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


@bp.route("/chat", methods=["GET", "POST"])
@limiter.limit("30 per minute", methods=["POST"])
def chat_page():
    """Full-page chat. The pop-up panel uses /chat/message; this page works without JavaScript."""
    error = None
    if request.method == "POST":
        question = " ".join((request.form.get("message") or "").split())
        if not question:
            error = tp("err_empty")
        elif len(question) > MAX_MESSAGE:
            error = tp("err_long", n=MAX_MESSAGE)
        else:
            _answer(question)
            return redirect(url_for("public.chat_page") + "#latest", code=303)
    return render_template("chat_page.html", turns=_history(), error=error), (400 if error else 200)


@bp.post("/chat/message")
@limiter.limit("30 per minute")
def chat_message():
    data = request.get_json(silent=True) or {}
    question = " ".join(str(data.get("message") or "").split())
    if not question:
        return jsonify({"error": tp("err_empty")}), 400
    if len(question) > MAX_MESSAGE:
        return jsonify({"error": tp("err_long", n=MAX_MESSAGE)}), 400
    return jsonify(_answer(question))


@bp.post("/chat/helped")
@limiter.limit("30 per minute")
def chat_helped():
    data = request.get_json(silent=True) or request.form
    entry = question_log.find(data.get("log_id"))
    if entry is None or entry.source != "chat":
        abort(404)
    if not any(f.helpful for f in entry.feedback):
        question_log.add_feedback(entry, True)
    if request.is_json:
        return jsonify({"ok": True, "message": tp("hd_thanks")})
    flash(tp("hd_thanks"))
    return redirect(url_for("public.chat_page"), code=303)


@bp.post("/chat/reset")
def chat_reset():
    session.pop(HISTORY_KEY, None)
    return redirect(url_for("public.chat_page"), code=303)


@bp.route("/request", methods=["GET", "POST"])
@limiter.limit("10 per minute", methods=["POST"])
def staff_request():
    """Service request form. Prefilled from a chat answer via ?category=&message=&log=."""
    src = request.form if request.method == "POST" else request.args
    form = {
        "name": (src.get("name") or "").strip(),
        "email": (src.get("email") or "").strip(),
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
        if not EMAIL_RE.match(form["email"]) or len(form["email"]) > 200:
            errors["email"] = tp("err_email")
        if not form["category"]:
            errors["category"] = tp("err_category")
        if len(form["message"]) < 5:
            errors["message"] = tp("err_message")
        if not errors:
            req = question_log.create_request(
                name=form["name"], email=form["email"], category=form["category"],
                message=form["message"], source="chat" if entry else "form", entry=entry)
            session["last_request"] = {"ref": f"HD-{req.id:05d}", "category": req.category}
            return redirect(url_for("public.request_sent"), code=303)
    return render_template("request.html", form=form, errors=errors, categories=CATEGORIES,
                           cat_key=_cat_key, from_chat=entry is not None), (400 if errors else 200)


@bp.get("/request/sent")
def request_sent():
    last = session.pop("last_request", None)
    if not last:
        return redirect(url_for("public.staff_request"))
    return render_template("request_sent.html", ref=last["ref"], category=last["category"],
                           cat_key=_cat_key)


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

