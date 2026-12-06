"""My plan: the student's own semester plan, timetable, credits, deadlines, reviews and favourites."""

from flask import Blueprint

bp = Blueprint("planning", __name__)

from . import routes  # noqa: E402,F401
