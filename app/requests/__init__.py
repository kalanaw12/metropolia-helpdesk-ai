"""Student requests: My requests, the ticket timeline, replies, attachments, rating, notifications."""

from flask import Blueprint

bp = Blueprint("requests", __name__)

from . import routes  # noqa: E402,F401
