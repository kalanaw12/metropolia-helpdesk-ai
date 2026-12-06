"""Student and staff accounts: login in the session cookie, hashed passwords, demo accounts.

Demo accounts (when DEMO_ACCOUNTS is on, the default outside production):
  student@demo / demo123   a second-year ICT student
  staff@demo   / demo123   a helpdesk staff member (also opens /staff)
"""

import logging
from functools import wraps

from flask import current_app, has_request_context, redirect, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from ..extensions import db
from ..models import User

log = logging.getLogger("studyguide.accounts")
SESSION_KEY = "uid"
DEMO_PASSWORD = "demo123"
DEMO_USERS = (
    {"email": "student@demo", "name": "Aino Student", "role": "student",
     "programme": "Information and Communication Technology", "year": 2,
     "interests": "programming, data, web development"},
    {"email": "student2@demo", "name": "Leo Student", "role": "student",
     "programme": "Business Administration", "year": 1, "interests": "marketing, entrepreneurship"},
    {"email": "staff@demo", "name": "Sara Staff", "role": "staff", "programme": "", "year": None, "interests": ""},
    {"email": "staff2@demo", "name": "Mikko Staff", "role": "staff", "programme": "", "year": None, "interests": ""},
)


def create_user(email, name, password, role="student", **profile):
    user = User(email=email.strip().lower(), name=name.strip()[:100], role=role,
                password_hash=generate_password_hash(password), **profile)
    db.session.add(user)
    db.session.commit()
    return user


def ensure_demo_accounts():
    """Create the demo accounts once, if demo accounts are switched on."""
    if not current_app.config.get("DEMO_ACCOUNTS"):
        return 0
    made = 0
    for spec in DEMO_USERS:
        if not User.query.filter_by(email=spec["email"]).first():
            create_user(spec["email"], spec["name"], DEMO_PASSWORD, spec["role"], programme=spec["programme"],
                        year=spec["year"], interests=spec["interests"])
            made += 1
    return made


def authenticate(email, password):
    user = User.query.filter_by(email=(email or "").strip().lower()).first()
    if user is None or not password:
        check_password_hash(generate_password_hash("x"), "y")  # same timing either way
        return None
    return user if check_password_hash(user.password_hash, password) else None


def log_in(user):
    lang = session.get("lang")
    session.clear()  # a new session on login, against session fixation
    if lang:
        session["lang"] = lang
    session[SESSION_KEY] = user.id
    session.permanent = True
    log.info("login", extra={"fields": {"role": user.role}})


def log_out():
    lang = session.get("lang")
    session.clear()
    if lang:
        session["lang"] = lang


def current_user():
    """The logged-in user, looked up once per request."""
    if not has_request_context():
        return None
    if not hasattr(request, "_hd_user"):
        uid = session.get(SESSION_KEY)
        request._hd_user = db.session.get(User, uid) if uid else None
    return request._hd_user


def login_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if current_user() is None:
            return redirect(url_for("accounts.login", next=request.full_path.rstrip("?")))
        return view(*args, **kwargs)
    return wrapper


def safe_next(target, default):
    """Only same-site paths, never another host."""
    if target and target.startswith("/") and not target.startswith("//") and "\\" not in target:
        return target
    return default
