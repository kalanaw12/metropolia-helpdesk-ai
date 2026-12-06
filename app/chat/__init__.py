"""The AI chat: the pop-up panel's streaming endpoints and the full-page chat without JavaScript."""

from flask import Blueprint

bp = Blueprint("chat", __name__)

from . import routes  # noqa: E402,F401 - registers the routes on bp
