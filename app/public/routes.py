import time

from flask import Blueprint, abort, current_app, make_response, redirect, render_template, request, url_for

from ..extensions import limiter
from ..i18n import COOKIE, LANGS, tp
from ..models import Course
from ..services import catalog, chat, question_log
from ..services.answer import answer_question
from ..services.engine import get_engine, get_writer
from ..services.llm import reword

bp = Blueprint("public", __name__)

MAX_COMPARE = 3


def _ask_page(answer=None, question="", error=None, took_ms=None, filters=None, status=200,
              log_id=None):
    options = catalog.filter_options()
    return render_template(
        "index.html", answer=answer, question=question, error=error, took_ms=took_ms,
        filters=filters or {}, options=options, history=chat.history(), log_id=log_id,
    ), status


@bp.get("/ask")
def index():
    """Course finder: grounded answers from course descriptions (the original assistant).
    The chat links here with ?q=... (and filters) so the search is already filled in and run."""
    if (request.args.get("q") or "").strip():
        return _run_ask(request.args.get("q").strip(), catalog.parse_filters(request.args))
    return _ask_page()


@bp.post("/ask")
@limiter.limit("30 per minute")
def ask():
    return _run_ask((request.form.get("question") or "").strip(), catalog.parse_filters(request.form))


def _run_ask(question, filters):
    limit = current_app.config["MAX_QUESTION_LENGTH"]
    if not question:
        return _ask_page(question=question, error=tp("err_empty"), filters=filters,
                         status=400)
    if len(question) > limit:
        return _ask_page(question=question[:limit], filters=filters, status=400,
                         error=tp("err_long", n=limit))

    started = time.perf_counter()
    engine = get_engine()
    answer = answer_question(engine, question, filters=filters,
                             context_code=chat.context_code())
    took_ms = round((time.perf_counter() - started) * 1000)
    writer = get_writer()
    if writer is not None and not answer.refused:
        # Refusals never go to the model: if retrieval is unsure, so is the answer.
        codes = list(dict.fromkeys(i.code for i in answer.items))
        courses = [engine.courses[engine.course_index(c)] for c in codes]
        answer.llm = reword(writer, question, courses)
    chat.add_turn(answer)
    entry = question_log.log_answer(answer, took_ms)
    return _ask_page(answer=answer, question="", took_ms=took_ms, filters=filters,
                     log_id=entry.public_id)


@bp.post("/ask/clear")
def clear_chat():
    chat.clear()
    return redirect(url_for("public.index"))


@bp.route("/admin/", defaults={"path": ""}, methods=["GET", "POST"])
@bp.route("/admin/<path:path>", methods=["GET", "POST"])
def old_admin(path):
    """The staff area moved from /admin to /staff."""
    qs = request.query_string.decode()
    return redirect(f"/staff/{path}" + (f"?{qs}" if qs else ""), code=308)


@bp.get("/courses")
def courses():
    options = catalog.filter_options()
    filters = catalog.parse_filters(request.args, options)
    rows = catalog.apply_filters(Course.query, filters).order_by(Course.programme, Course.code).all()
    return render_template("courses.html", courses=rows, filters=filters, options=options)


@bp.get("/course/<code>")
def course(code):
    course = Course.query.filter_by(code=code.upper()).first()
    if course is None:
        abort(404)
    from ..models import PlannedCourse
    from ..services import my_plan
    from ..services.accounts import current_user
    from ..services.planner import check_prerequisites

    user = current_user()
    reviews, avg = my_plan.reviews(course.code)
    mine = next((r for r in reviews if user and r.user_id == user.id), None)
    checks, entry = [], None
    if user is not None:
        checks = check_prerequisites(course.as_dict(), get_engine(), my_plan.completed_codes(user))
        entry = PlannedCourse.query.filter_by(user_id=user.id, code=course.code).first()
    return render_template(
        "course.html", course=course, prereqs=catalog.prerequisite_links(course),
        building_on=catalog.building_on(course.code), reviews=reviews, avg_rating=avg, my_review=mine,
        is_favourite=course.code in my_plan.favourite_codes(user), prereq_checks=checks, plan_entry=entry,
        plan_term=my_plan.term_now(),
    )


@bp.get("/compare")
def compare():
    codes = list(dict.fromkeys(c.strip().upper() for c in request.args.getlist("code") if c.strip()))
    error = None
    if len(codes) == 1:
        error = tp("compare_min")  # a hint, not a failed request
    elif len(codes) > MAX_COMPARE:
        error = tp("compare_max", n=MAX_COMPARE)
    picked = catalog.courses_by_codes(codes[:MAX_COMPARE])
    missing = [c for c in codes[:MAX_COMPARE] if c not in {p.code for p in picked}]
    status = 400 if len(codes) > MAX_COMPARE else 200
    return render_template("compare.html", courses=picked, missing=missing, error=error,
                           all_courses=Course.query.order_by(Course.code).all(),
                           codes=codes), status


@bp.get("/about")
def about():
    return render_template("about.html")


@bp.get("/privacy")
def privacy():
    return render_template("privacy.html")


@bp.get("/lang/<code>")
def set_language(code):
    """Switch the interface language and remember it in a cookie (only "en" or "fi")."""
    if code not in LANGS:
        abort(404)
    target = request.args.get("next") or url_for("public.home")
    if not target.startswith("/") or target.startswith("//") or "\\" in target:
        target = url_for("public.home")
    response = make_response(redirect(target))
    response.set_cookie(COOKIE, code, max_age=365 * 24 * 3600, samesite="Lax", httponly=True,
                        secure=current_app.config.get("SESSION_COOKIE_SECURE", False))
    return response


# --- display settings: theme, text size, contrast (a cookie, read on every page) -----------

PREFS_COOKIE = "prefs"
PREF_VALUES = {"theme": ("system", "light", "dark"), "text": ("normal", "large"), "contrast": ("normal", "high")}


def read_prefs():
    raw = request.cookies.get(PREFS_COOKIE, "")
    prefs = {k: v[0] for k, v in PREF_VALUES.items()}
    for part in raw.split("."):
        key, _, value = part.partition("-")
        if key in PREF_VALUES and value in PREF_VALUES[key]:
            prefs[key] = value
    return prefs


def _prefs_response(prefs, target):
    response = make_response(redirect(target, code=303))
    response.set_cookie(PREFS_COOKIE, ".".join(f"{k}-{v}" for k, v in prefs.items()), max_age=365 * 24 * 3600,
                        samesite="Lax", httponly=True, secure=current_app.config.get("SESSION_COOKIE_SECURE", False))
    return response


def _safe_target(target):
    return target if target and target.startswith("/") and not target.startswith("//") and "\\" not in target \
        else url_for("public.settings")


@bp.route("/settings", methods=["GET", "POST"])
def settings():
    if request.method == "POST":
        prefs = read_prefs()
        for key, allowed in PREF_VALUES.items():
            if request.form.get(key) in allowed:
                prefs[key] = request.form[key]
        target = request.form.get("next")
        return _prefs_response(prefs, _safe_target(target) if target else url_for("public.settings", saved=1))
    return render_template("settings.html", prefs=read_prefs(), values=PREF_VALUES,
                           saved=bool(request.args.get("saved")))


@bp.post("/settings/theme")
def toggle_theme():
    """The quick dark mode switch: system -> dark -> light -> system."""
    prefs = read_prefs()
    order = {"system": "dark", "dark": "light", "light": "system"}
    prefs["theme"] = order[prefs["theme"]]
    return _prefs_response(prefs, _safe_target(request.form.get("next")))


@bp.get("/more")
def more():
    return render_template("more.html")


@bp.get("/offline")
def offline():
    return render_template("offline.html")



@bp.get("/how-it-works")
def how_it_works():
    """A short guide for students, with "Show walkthrough again"."""
    return render_template("how_it_works.html")
