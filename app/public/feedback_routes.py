from flask import abort, flash, redirect, request, url_for

from ..extensions import limiter
from ..i18n import tp
from ..services import question_log
from .routes import bp


@bp.post("/feedback")
@limiter.limit("30 per minute")
def feedback():
    entry = question_log.find(request.form.get("log_id"))
    if entry is None:
        abort(404)
    vote = request.form.get("helpful")
    if vote not in ("yes", "no"):
        abort(400)
    question_log.add_feedback(entry, vote == "yes", request.form.get("comment", ""))
    flash(tp("flash_feedback"))
    return redirect(url_for("public.index"), code=303)


@bp.post("/send-to-staff")
@limiter.limit("20 per minute")
def send_to_staff():
    entry = question_log.find(request.form.get("log_id"))
    if entry is None:
        abort(404)
    _req, created = question_log.send_to_staff(entry)
    flash(tp("flash_sent") if created else tp("flash_sent_again"))
    return redirect(url_for("public.index"), code=303)
