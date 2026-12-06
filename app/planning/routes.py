from flask import Response, abort, flash, jsonify, redirect, render_template, request, url_for

from ..extensions import db, limiter
from ..i18n import tp
from ..models import CourseReview
from ..services import catalog, my_plan
from ..services.accounts import current_user, login_required, safe_next
from ..services.engine import get_assistant, get_engine
from . import bp


def _term():
    terms = catalog.filter_options()["terms"]
    term = request.values.get("term") or my_plan.term_now()
    return term if term in terms else (terms[0] if terms else "Autumn")


def _course_or_404(code):
    engine = get_engine()
    idx = engine.course_index((code or "").upper())
    if idx is None:
        abort(404)
    return engine.courses[idx]


def _back(default):
    return redirect(safe_next(request.form.get("next"), default), code=303)


@bp.get("/my-plan")
@login_required
def planner(proposal=None):
    user, engine, term = current_user(), get_engine(), _term()
    my_plan.notify_deadlines(user)
    planned = my_plan.planned(user, term)
    codes = [e.code for e in planned]
    courses = {c: engine.courses[engine.course_index(c)] for c in codes if engine.course_index(c) is not None}
    all_entries = my_plan.entries(user)
    return render_template(
        "planning/my_plan.html", term=term, terms=catalog.filter_options()["terms"], planned=planned,
        courses=courses, term_credits=sum(c["credits"] for c in courses.values()),
        credits=my_plan.credits(engine, user), week=my_plan.timetable(engine, codes),
        clashes=my_plan.clashes(engine, codes), warnings=my_plan.prerequisite_warnings(engine, user, codes),
        deadlines=my_plan.upcoming_deadlines(120), recommended=my_plan.recommendations(engine, user, term),
        completed=[e for e in all_entries if e.status == "completed"],
        other_terms=[e for e in all_entries if e.status == "planned" and e.term != term],
        engine=engine, proposal=proposal, days=my_plan.DAYS, full_term=my_plan.FULL_TERM)


@bp.post("/my-plan/add")
@login_required
def add():
    course = _course_or_404(request.form.get("code"))
    status = "completed" if request.form.get("status") == "completed" else "planned"
    term = _term()
    if status == "planned" and not my_plan.fits_term(course, term):
        flash(tp("plan_wrong_term", name=course["name"], term=course["term"]))
        return _back(url_for("planning.planner", term=term))
    my_plan.add(current_user(), course["code"], term, status)
    flash(tp("plan_added", name=course["name"]) if status == "planned" else tp("plan_marked_done", name=course["name"]))
    return _back(url_for("planning.planner", term=term))


@bp.post("/my-plan/remove")
@login_required
def remove():
    course = _course_or_404(request.form.get("code"))
    my_plan.remove(current_user(), course["code"])
    flash(tp("plan_removed", name=course["name"]))
    return _back(url_for("planning.planner", term=_term()))


@bp.post("/my-plan/credits")
@login_required
def extra_credits():
    try:
        value = int(request.form.get("extra_credits", 0))
    except ValueError:
        value = -1
    if not 0 <= value <= 400:
        abort(400)
    current_user().extra_credits = value
    db.session.commit()
    return _back(url_for("planning.planner", term=_term()))


@bp.post("/my-plan/build")
@login_required
@limiter.limit("10 per minute")
def build():
    """'Build my semester': the AI proposes courses; the student chooses which to accept."""
    proposal = my_plan.build_semester(get_assistant(), get_engine(), current_user(), _term())
    return planner(proposal=proposal)


@bp.post("/my-plan/accept")
@login_required
def accept():
    user, engine, term = current_user(), get_engine(), _term()
    added = 0
    for code in request.form.getlist("code"):
        idx = engine.course_index(code.upper())
        if idx is not None and my_plan.fits_term(engine.courses[idx], term):
            my_plan.add(user, code.upper(), term)
            added += 1
    flash(tp("plan_accepted", n=added))
    return redirect(url_for("planning.planner", term=term), code=303)


@bp.get("/my-plan/calendar.ics")
@login_required
def calendar_ics():
    term = _term()
    body = my_plan.ics(get_engine(), current_user(), term)
    return Response(body, mimetype="text/calendar", headers={
        "Content-Disposition": f'attachment; filename="study-plan-{term.lower().replace(" ", "-")}.ics"'})


@bp.post("/course/<code>/favourite")
@login_required
def favourite(code):
    course = _course_or_404(code)
    on = my_plan.toggle_favourite(current_user(), course["code"])
    if request.is_json or request.accept_mimetypes.best == "application/json":
        return jsonify({"ok": True, "favourite": on})
    flash(tp("fav_added" if on else "fav_removed", name=course["name"]))
    return _back(url_for("public.course", code=course["code"]))


@bp.get("/saved-courses")
@login_required
def saved():
    engine = get_engine()
    codes = sorted(my_plan.favourite_codes(current_user()))
    courses = [engine.courses[engine.course_index(c)] for c in codes if engine.course_index(c) is not None]
    return render_template("planning/saved.html", courses=courses)


@bp.post("/course/<code>/review")
@login_required
@limiter.limit("10 per minute")
def review(code):
    course = _course_or_404(code)
    try:
        rating = int(request.form.get("rating", 0))
    except ValueError:
        rating = 0
    text = (request.form.get("text") or "").strip()[:1000]
    if not 1 <= rating <= 5:
        flash(tp("err_rating"))
        return redirect(url_for("public.course", code=course["code"]) + "#reviews", code=303)
    user = current_user()
    item = CourseReview.query.filter_by(user_id=user.id, code=course["code"]).first()
    if item is None:
        item = CourseReview(user_id=user.id, code=course["code"], rating=rating)
        db.session.add(item)
    item.rating, item.text = rating, text
    db.session.commit()
    flash(tp("review_saved"))
    return redirect(url_for("public.course", code=course["code"]) + "#reviews", code=303)
