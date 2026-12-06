"""Login and logout for students and staff (demo accounts in services/accounts.py)."""

from flask import Blueprint

bp = Blueprint("accounts", __name__)

from . import routes  # noqa: E402,F401
