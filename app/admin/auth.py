"""Staff login with one shared password taken from the environment.

Set ADMIN_PASSWORD_HASH (made with `python -m flask --app app hash-password`)
or, for local use, ADMIN_PASSWORD. A plain password is hashed at startup and
removed from the config, so it never sits in memory as plain config again.
If neither is set, the admin area is switched off.
"""

import logging
from functools import wraps

from flask import current_app, redirect, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

log = logging.getLogger("studyguide.admin")
SESSION_KEY = "admin"


def init_admin_auth(app):
    hashed = app.config.get("ADMIN_PASSWORD_HASH")
    plain = app.config.pop("ADMIN_PASSWORD", None)
    if not hashed and plain:
        hashed = generate_password_hash(plain)
    app.config["ADMIN_PASSWORD_HASH"] = hashed or None


def admin_enabled():
    return bool(current_app.config.get("ADMIN_PASSWORD_HASH"))


def check_password(password):
    hashed = current_app.config.get("ADMIN_PASSWORD_HASH")
    if not hashed or not password:
        # Still run a hash check so timing does not reveal whether admin is enabled.
        check_password_hash(generate_password_hash("x"), "y")
        return False
    return check_password_hash(hashed, password)


def log_in():
    session.clear()  # new session on login, against session fixation
    session[SESSION_KEY] = True
    session.permanent = True
    log.info("admin login")


def log_out():
    session.pop(SESSION_KEY, None)


def is_admin():
    """Staff: the shared staff password, or a staff account (services/accounts.py)."""
    if bool(session.get(SESSION_KEY)) and admin_enabled():
        return True
    from ..services.accounts import current_user

    user = current_user()
    return user is not None and user.is_staff


def admin_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not is_admin():
            return redirect(url_for("admin.login", next=request.path))
        return view(*args, **kwargs)

    return wrapper


def safe_next(target):
    """Only allow redirects to our own admin pages after login."""
    if target and target.startswith("/staff") and not target.startswith("//"):
        return target
    return url_for("admin.dashboard")
