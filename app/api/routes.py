"""JSON API under /api/v1 so other Metropolia systems can embed the assistant.

No cookies or login: questions are answered the same way as on the website and
logged anonymously. CSRF does not apply (no cookie-based auth); rate limits do.
"""

from flask import abort
from flask.views import MethodView
from flask_smorest import Blueprint

from ..extensions import limiter
from ..i18n import CONTACT_URLS
from ..models import Course
from ..services import catalog, question_log
from ..services.answer import answer_question
from ..services.data_loader import data_status
from ..services.engine import get_engine, get_writer
from ..services.llm import reword
from ..services.planner import make_plan
from . import schemas

blp = Blueprint("api", __name__, url_prefix="/api/v1",
                description="Grounded answers about courses, course data and study plans.")


@blp.route("/health")
class Health(MethodView):
    @blp.response(200, schemas.HealthSchema)
    def get(self):
        """Service status and which data it runs on."""
        status = data_status()
        return {"status": "ok", "courses": status["count"], "data": status["source"],
                "embeddings": get_engine().has_embeddings, "llm": get_writer() is not None}


@blp.route("/ask")
class Ask(MethodView):
    decorators = [limiter.limit("30 per minute")]

    @blp.arguments(schemas.AskSchema)
    @blp.response(200, schemas.AnswerSchema)
    def post(self, body):
        """Answer a question in English or Finnish.

        The answer is copied from course descriptions with a source for every item. If
        confidence is below the threshold, `status` is `refused` and nothing is claimed.
        """
        engine = get_engine()
        filters = catalog.parse_filters(body.get("filters") or {})
        context = (body.get("context_code") or "").upper() or None
        answer = answer_question(engine, body["question"], filters=filters, context_code=context)
        writer = get_writer()
        if writer is not None and not answer.refused:
            codes = list(dict.fromkeys(i.code for i in answer.items))
            answer.llm = reword(writer, body["question"],
                                [engine.courses[engine.course_index(c)] for c in codes])
        question_log.log_answer(answer, 0)
        data = answer.to_dict()
        if answer.llm is not None and not answer.llm.ok:
            data["llm"] = None  # unchecked text is never returned
        data["contact_url"] = CONTACT_URLS["fi" if answer.lang == "fi" else "en"]
        return data


@blp.route("/courses")
class Courses(MethodView):
    @blp.arguments(schemas.CourseQuerySchema, location="query")
    @blp.response(200, schemas.CourseSchema(many=True))
    def get(self, args):
        """List courses, optionally filtered and ranked by search text."""
        filters = catalog.parse_filters({k: v for k, v in args.items() if k != "q"})
        if args.get("q"):
            hits = get_engine().search(args["q"], k=50, filters=filters)
            return [h.course for h in hits if h.score > 0.2]
        rows = catalog.apply_filters(Course.query, filters).order_by(Course.code).all()
        return [c.as_dict() for c in rows]


@blp.route("/courses/<code>")
class CourseDetail(MethodView):
    @blp.response(200, schemas.CourseDetailSchema)
    def get(self, code):
        """One course with its prerequisites and the courses that build on it."""
        course = Course.query.filter_by(code=code.upper()).first()
        if course is None:
            abort(404, description=f"No course with code {code.upper()} in the data.")
        data = course.as_dict()
        data["building_on"] = [c.code for c in catalog.building_on(course.code)]
        data["prerequisites_in_data"] = {code: c is not None for code, c in catalog.prerequisite_links(course)}
        return data


@blp.route("/plan")
class Plan(MethodView):
    decorators = [limiter.limit("20 per minute")]

    @blp.arguments(schemas.PlanRequestSchema)
    @blp.response(200, schemas.PlanSchema)
    def post(self, body):
        """Suggest 4-6 courses for a term and check prerequisites against completed courses."""
        if body["term"] not in catalog.filter_options()["terms"]:
            abort(422, description="Unknown term.")
        plan = make_plan(get_engine(), body["interests"], body["term"], body["completed"])
        return {"interests": plan.interests, "term": plan.term, "completed": plan.completed,
                "courses": plan.courses, "total_credits": plan.total_credits, "notes": plan.notes}
