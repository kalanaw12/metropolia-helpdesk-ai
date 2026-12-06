import json
import secrets

from flask import Response, abort, redirect, render_template, request, url_for

from ..extensions import db, limiter
from ..i18n import tp
from ..models import Course, SavedPlan
from ..services import catalog
from ..services.data_loader import data_status
from ..services.engine import get_engine
from ..services.plan_export import plan_pdf, plan_text
from ..services.planner import MAX_COURSES, make_plan, plan_from_codes
from .routes import bp

MAX_INTERESTS = 300


def _form_context(**extra):
    options = catalog.filter_options()
    return dict(options=options, all_courses=Course.query.order_by(Course.code).all(), **extra)


def _valid_codes(codes):
    known = {c.code for c in Course.query.filter(Course.code.in_(codes))}
    return [c for c in dict.fromkeys(codes) if c in known]


@bp.get("/planner")
def planner():
    from ..services.accounts import current_user

    if current_user() is not None and not request.args.get("form") and not request.args.get("interests"):
        return redirect(url_for("planning.planner"))  # logged in: the student's own plan
    # The chat assistant links here with ?interests=... so the form starts filled in.
    interests = (request.args.get("interests") or "").strip()[:MAX_INTERESTS]
    return render_template("planner.html", plan=None, interests=interests, term="", completed=[],
                           **_form_context())


@bp.post("/planner")
@limiter.limit("20 per minute")
def planner_suggest():
    interests = (request.form.get("interests") or "").strip()
    term = request.form.get("term") or ""
    completed = _valid_codes([c.upper() for c in request.form.getlist("completed")])
    ctx = _form_context()
    error = None
    if not interests:
        error = tp("err_interests")
    elif len(interests) > MAX_INTERESTS:
        error = tp("err_interests_long", n=MAX_INTERESTS)
    elif term not in ctx["options"]["terms"]:
        error = tp("err_term")
    if error:
        return render_template("planner.html", plan=None, error=error, interests=interests[:MAX_INTERESTS],
                               term=term, completed=completed, **ctx), 400
    plan = make_plan(get_engine(), interests, term, completed)
    return render_template("planner.html", plan=plan, interests=interests, term=term,
                           completed=completed, **ctx)


@bp.post("/plan/save")
@limiter.limit("20 per minute")
def plan_save():
    interests = (request.form.get("interests") or "").strip()[:MAX_INTERESTS]
    term = request.form.get("term") or ""
    if term not in catalog.filter_options()["terms"]:
        abort(400)
    codes = _valid_codes([c.upper() for c in request.form.getlist("code")])[:MAX_COURSES]
    completed = _valid_codes([c.upper() for c in request.form.getlist("completed")])
    if not codes:
        abort(400)
    saved = SavedPlan(token=secrets.token_urlsafe(12), interests=interests, term=term,
                      completed_json=json.dumps(completed), codes_json=json.dumps(codes))
    db.session.add(saved)
    db.session.commit()
    return redirect(url_for("public.plan_view", token=saved.token), code=303)


def _load(token):
    saved = SavedPlan.query.filter_by(token=token).first()
    if saved is None:
        abort(404)
    plan = plan_from_codes(get_engine(), saved.interests, saved.term, saved.completed, saved.codes)
    return saved, plan


@bp.get("/plan/<token>")
def plan_view(token):
    saved, plan = _load(token)
    share_url = url_for("public.plan_view", token=token, _external=True)
    return render_template("plan.html", saved=saved, plan=plan, share_url=share_url)


@bp.get("/plan/<token>.txt")
def plan_txt(token):
    _saved, plan = _load(token)
    body = plan_text(plan, data_status()["sample_count"] > 0,
                     url_for("public.plan_view", token=token, _external=True))
    return Response(body, mimetype="text/plain; charset=utf-8", headers={
        "Content-Disposition": f'attachment; filename="study-plan-{token[:6]}.txt"'})


@bp.get("/plan/<token>.pdf")
def plan_pdf_view(token):
    _saved, plan = _load(token)
    body = plan_pdf(plan, data_status()["sample_count"] > 0,
                    url_for("public.plan_view", token=token, _external=True))
    return Response(body, mimetype="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="study-plan-{token[:6]}.pdf"'})
