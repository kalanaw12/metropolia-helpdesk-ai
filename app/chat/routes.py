"""Chat routes.

/chat            full-page chat that works without JavaScript (history in the session cookie)
/chat/stream     the reply as it is written, one JSON event per line (the pop-up panel)
/chat/message    the same reply as one JSON object
/chat/rewrite    "Explain simpler" / "Translate" for an earlier answer (streamed)
/chat/draft      the AI's draft of a staff request from the chat (summary, category, priority)
/chat/escalate   send the chat to staff: a ticket with the transcript and the AI summary
/chat/helped     the star rating
/chat/reset      new chat

How a reply is made is in services/assistant.py.
"""

import base64
import json
import re
import time

from flask import (
    Response,
    abort,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    stream_with_context,
    url_for,
)

from ..extensions import limiter
from ..i18n import get_lang, tp
from ..services import question_log
from ..services.accounts import current_user
from ..services.assistant import course_cards, is_smalltalk, is_urgent, rewrite, run_chat
from ..services.engine import get_assistant, get_embedder, get_engine
from ..services.helpdesk import CATEGORIES, PRIORITIES, HelpdeskReply, draft_request, guess_category
from ..services.text import detect_language
from . import bp

HISTORY_KEY = "hd"
MAX_TURNS = 6
MAX_MESSAGE = 500
MAX_IMAGE = 1_500_000  # bytes, after decoding; the page shrinks screenshots before sending
MAX_PDF = 5 * 1024 * 1024
EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]{1,190}\.[A-Za-z]{2,}$")
IMAGE_TYPES = {b"\x89PNG": "image/png", b"\xff\xd8\xff": "image/jpeg", b"RIFF": "image/webp"}


# --- helpers ---------------------------------------------------------------------

def _history():
    return session.get(HISTORY_KEY, [])


def _remember(question, reply_text, log_id, codes=()):
    """History for the full-page chat (no JavaScript). The panel keeps its own history in the browser."""
    turns = _history()
    turns.append({"role": "user", "text": question[:400]})
    turns.append({"role": "assistant", "text": reply_text[:600], "log_id": log_id, "codes": list(codes)[:6]})
    session[HISTORY_KEY] = turns[-2 * MAX_TURNS:]


@bp.app_context_processor
def _chat_helpers():
    return {"chat_course_cards": lambda codes: course_cards(get_engine(), codes)}


def _history_from(data):
    history = data.get("history")
    return history if isinstance(history, list) else []


def _valid_question(text, allow_empty=False):
    question = " ".join(str(text or "").split())
    if not question and not allow_empty:
        return None, tp("err_empty")
    if len(question) > MAX_MESSAGE:
        return None, tp("err_long", n=MAX_MESSAGE)
    return question, None


def _image_from(data):
    """(bytes, mime) of an attached screenshot or PDF, checked by its first bytes, or None."""
    raw = data.get("image")
    if not isinstance(raw, dict) or not raw.get("data"):
        return None, None
    try:
        blob = base64.b64decode(str(raw["data"]).split(",")[-1], validate=True)
    except (ValueError, TypeError):
        return None, tp("err_image")
    if blob.startswith(b"%PDF-"):
        return ((blob, "application/pdf"), None) if len(blob) <= MAX_PDF else (None, tp("err_image_size"))
    if len(blob) > MAX_IMAGE:
        return None, tp("err_image_size")
    for magic, mime in IMAGE_TYPES.items():
        if blob.startswith(magic) and (mime != "image/webp" or blob[8:12] == b"WEBP"):
            return (blob, mime), None
    return None, tp("err_image")


def _chat_events(question, history, image=None):
    """run_chat() plus logging: the final "done" event gets the log id and the staff link."""
    started = time.perf_counter()
    logged_question = question or ("[pdf]" if image and image[1] == "application/pdf" else "[screenshot]")
    for ev in run_chat(question, history, get_assistant(), get_engine(), get_embedder(), get_lang(), image):
        if ev["type"] != "done":
            yield ev
            continue
        kind, text, codes = ev["kind"], ev["text"], ev["codes"]
        category = "Study Affairs" if codes else (
            "Student Wellbeing" if kind == "safety" else guess_category(f"{question} {text}"))
        source = {"gemini": "gemini", "search": "gemini"}.get(ev["source"], ev["source"])
        confident = ev.get("confidence") == "sure" or kind in ("smalltalk", "decline")
        reply = HelpdeskReply(text, category, "high" if confident else "low",
                              logged_question[:160], source, ev.get("notice", ""), courses=list(codes))
        entry = question_log.log_helpdesk(logged_question, reply, detect_language(logged_question),
                                          (time.perf_counter() - started) * 1000)
        real = kind in ("answer", "staff") and not is_smalltalk(question)
        yield {"type": "done", "kind": kind, "real": real, "codes": codes, "log_id": entry.public_id,
               "category": category, "text": text, "notice": ev.get("notice", ""),
               "confidence": ev.get("confidence", "unsure"), "urgent": bool(ev.get("urgent")),
               "request_url": url_for("public.staff_request", category=category, message=logged_question,
                                      log=entry.public_id)}


def _collect(events):
    """The whole reply at once, for /chat/message and the page without JavaScript."""
    out = {"answer": "", "courses": [], "see_all": None, "sources": [], "links": [], "contacts": []}
    for ev in events:
        if ev["type"] == "courses":
            out["courses"], out["see_all"] = ev["courses"], ev["see_all"]
        elif ev["type"] == "sources":
            out["sources"] = ev["sources"]
        elif ev["type"] == "links":
            out["links"] = ev["links"]
        elif ev["type"] == "safety":
            out["contacts"] = ev["contacts"]
        elif ev["type"] == "done":
            out.update({k: v for k, v in ev.items() if k != "type"})
            out["answer"] = ev["text"]
    return out


def _ndjson(events):
    def lines():
        try:
            for ev in events:
                yield json.dumps(ev, ensure_ascii=False) + "\n"
        except Exception:  # never leave the page waiting
            current_app.logger.exception("chat stream failed")
            yield json.dumps({"type": "error", "error": tp("hd_unavailable_error")}) + "\n"

    return Response(stream_with_context(lines()), mimetype="application/x-ndjson",
                    headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})


def _transcript(turns):
    return "\n".join(
        f"{'Student' if t.get('role') == 'user' else 'Assistant'}: {' '.join(str(t['text']).split())[:1500]}"
        for t in turns)


def _chat_turns(data):
    return [t for t in _history_from(data)[-30:] if isinstance(t, dict) and str(t.get("text") or "").strip()]


# --- routes ----------------------------------------------------------------------

@bp.route("/chat", methods=["GET", "POST"])
@limiter.limit("30 per minute", methods=["POST"])
def page():
    """Full-page chat. The pop-up panel streams from /chat/stream; this page works without JavaScript."""
    error = None
    if request.method == "POST":
        question, error = _valid_question(request.form.get("message"))
        if question:
            history = [{"role": t["role"], "text": t["text"], "codes": t.get("codes")} for t in _history()]
            reply = _collect(_chat_events(question, history))
            _remember(question, reply["answer"], reply["log_id"], reply["codes"])
            return redirect(url_for("chat.page") + "#latest", code=303)
    return render_template("chat_page.html", turns=_history(), error=error), (400 if error else 200)


@bp.post("/chat/message")
@limiter.limit("30 per minute")
def message():
    """The whole reply as one JSON object (same steps as /chat/stream)."""
    data = request.get_json(silent=True) or {}
    image, image_error = _image_from(data)
    question, error = _valid_question(data.get("message"), allow_empty=image is not None)
    if error or image_error:
        return jsonify({"error": error or image_error}), 400
    return jsonify(dict(_collect(_chat_events(question, _history_from(data), image)), ok=True))


@bp.post("/chat/stream")
@limiter.limit("30 per minute")
def stream():
    """The reply as it is written: one JSON event per line (see services/assistant.py)."""
    data = request.get_json(silent=True) or {}
    image, image_error = _image_from(data)
    question, error = _valid_question(data.get("message"), allow_empty=image is not None)
    if error or image_error:
        return jsonify({"error": error or image_error}), 400
    return _ndjson(_chat_events(question, _history_from(data), image))


@bp.post("/chat/rewrite")
@limiter.limit("20 per minute")
def rewrite_answer():
    """Explain an earlier answer more simply, or translate it (English <-> Finnish)."""
    data = request.get_json(silent=True) or {}
    text = str(data.get("text") or "").strip()[:3000]
    mode = data.get("mode")
    if not text or mode not in ("simplify", "translate"):
        return jsonify({"error": tp("err_empty")}), 400
    assistant = get_assistant()
    if assistant is None:
        return jsonify({"error": tp("hd_unavailable_nokey")}), 503
    return _ndjson(rewrite(assistant, text, mode, get_lang()))


@bp.post("/chat/draft")
@limiter.limit("10 per minute")
def draft():
    """The AI drafts the staff request; the student can edit it before sending."""
    data = request.get_json(silent=True) or {}
    turns = _chat_turns(data)
    if not any(t.get("role") == "user" for t in turns):
        return jsonify({"error": tp("err_message")}), 400
    last_question = next(str(t["text"]) for t in reversed(turns) if t.get("role") == "user")
    urgent = any(is_urgent(str(t["text"])) for t in turns if t.get("role") == "user")
    result = draft_request(get_assistant(), _transcript(turns), last_question, urgent)
    result["category_label"] = tp("cat_" + cat_key(result["category"]))
    return jsonify(dict(result, ok=True, urgent=urgent))


@bp.post("/chat/escalate")
@limiter.limit("5 per minute")
def escalate():
    """"Send to staff instead": a ticket with the chat transcript and the (edited) AI draft."""
    data = request.get_json(silent=True) or {}
    name = " ".join(str(data.get("name") or "").split())
    email = str(data.get("email") or "").strip()
    errors = {}
    if not name or len(name) > 100:
        errors["name"] = tp("err_name")
    user = current_user()
    if user is not None and not email:
        email = user.email  # logged in: the reply comes to My requests
    elif not EMAIL_RE.match(email) or len(email) > 200:
        errors["email"] = tp("err_email")
    turns = _chat_turns(data)
    if not any(t.get("role") == "user" for t in turns):
        errors["chat"] = tp("err_message")
    if errors:
        return jsonify({"ok": False, "errors": errors}), 400
    transcript = _transcript(turns)
    last_question = next(str(t["text"]) for t in reversed(turns) if t.get("role") == "user")
    summary = " ".join(str(data.get("summary") or "").split())[:300]
    category = data.get("category") if data.get("category") in CATEGORIES else None
    priority = data.get("priority") if data.get("priority") in PRIORITIES else None
    if not (summary and category and priority):  # no draft from the page: make one now
        urgent = any(is_urgent(str(t["text"])) for t in turns if t.get("role") == "user")
        d = draft_request(get_assistant(), transcript, last_question, urgent)
        summary, category, priority = summary or d["summary"], category or d["category"], priority or d["priority"]
    entry = question_log.find(str(data.get("log_id") or "")[:32])
    if entry is not None and entry.source != "chat":
        entry = None
    user = current_user()
    req = question_log.create_request(
        name=name, email=email, category=category, message=" ".join(last_question.split())[:500],
        source="chat", entry=entry, transcript=transcript, ai_summary=summary, priority=priority,
        user_id=user.id if user else None)
    message = tp("hd_ticket_user", ticket=req.ref) if user is not None else tp("hd_ticket", ticket=req.ref, email=email)
    out = {"ok": True, "ticket": req.ref, "id": req.id, "message": message}
    if user is not None:
        out.update(url=url_for("requests.detail", req_id=req.id), link=tp("open_ticket"))
    return jsonify(out)


@bp.post("/chat/helped")
@limiter.limit("30 per minute")
def helped():
    """Star rating (1-5) for the chat."""
    data = request.get_json(silent=True) or request.form
    entry = question_log.find(data.get("log_id"))
    if entry is None or entry.source != "chat":
        abort(404)
    try:
        stars = int(data.get("rating"))
    except (TypeError, ValueError):
        stars = 0
    if not 1 <= stars <= 5:
        if request.is_json:
            return jsonify({"ok": False, "error": tp("err_rating")}), 400
        abort(400)
    question_log.rate(entry, stars)
    if request.is_json:
        return jsonify({"ok": True, "rating": stars, "message": tp("hd_thanks")})
    flash(tp("hd_thanks"))
    return redirect(url_for("chat.page"), code=303)


@bp.post("/chat/reset")
def reset():
    session.pop(HISTORY_KEY, None)
    if request.is_json:
        return jsonify({"ok": True})
    return redirect(url_for("chat.page"), code=303)


def cat_key(category):
    return {"IT": "it", "Study Affairs": "study", "Library": "library",
            "International Office": "international", "Student Wellbeing": "wellbeing"}.get(category, "study")
