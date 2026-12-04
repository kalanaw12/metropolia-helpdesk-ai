from flask import abort, flash, redirect, request, url_for

from ..services import question_log
from .routes import bp


@bp.post("/feedback")
def feedback():
    entry = question_log.find(request.form.get("log_id"))
    if entry is None:
        abort(404)
    vote = request.form.get("helpful")
    if vote not in ("yes", "no"):
        abort(400)
    question_log.add_feedback(entry, vote == "yes", request.form.get("comment", ""))
    flash("Thanks for the feedback.")
    return redirect(url_for("public.index"), code=303)


@bp.post("/send-to-staff")
def send_to_staff():
    entry = question_log.find(request.form.get("log_id"))
    if entry is None:
        abort(404)
    _req, created = question_log.send_to_staff(entry)
    flash("Sent to staff. They use these questions to improve the course information. "
          "The question is anonymous, so they cannot reply to you. For a personal answer, "
          "contact student services." if created else "This question was already sent to staff.")
    return redirect(url_for("public.index"), code=303)
