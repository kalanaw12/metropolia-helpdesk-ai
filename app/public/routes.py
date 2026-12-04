import time

from flask import Blueprint, abort, current_app, render_template, request

from ..models import Course
from ..services.answer import answer_question
from ..services.engine import get_engine

bp = Blueprint("public", __name__)


@bp.get("/")
def index():
    return render_template("index.html", answer=None, question="")


@bp.post("/ask")
def ask():
    question = (request.form.get("question") or "").strip()
    limit = current_app.config["MAX_QUESTION_LENGTH"]
    error = None
    answer = None
    took_ms = None
    if not question:
        error = "Please type a question."
    elif len(question) > limit:
        error = f"Please keep the question under {limit} characters."
    else:
        started = time.perf_counter()
        answer = answer_question(get_engine(), question)
        took_ms = round((time.perf_counter() - started) * 1000)
    status = 400 if error else 200
    return render_template(
        "index.html", answer=answer, question=question, error=error, took_ms=took_ms
    ), status


@bp.get("/course/<code>")
def course(code):
    course = Course.query.filter_by(code=code.upper()).first()
    if course is None:
        abort(404)
    prereqs = []
    for pcode in course.prerequisite_codes:
        prereqs.append((pcode, Course.query.filter_by(code=pcode).first()))
    return render_template("course.html", course=course, prereqs=prereqs)


@bp.get("/about")
def about():
    return render_template("about.html")
