"""Metropolia Study Guide Assistant - Flask app factory."""

import os

import click
from dotenv import load_dotenv
from flask import Flask

from .config import Config
from .extensions import csrf, db, limiter, migrate
from .logging_setup import setup_logging
from .security import init_security


def create_app(config_object=None):
    load_dotenv()
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_object or Config)
    os.makedirs(app.instance_path, exist_ok=True)
    if os.environ.get("APP_ENV") == "production" and app.config["SECRET_KEY"] == "dev-only-change-me":
        raise RuntimeError("Set SECRET_KEY: the development default must not be used in production.")

    setup_logging(app)
    db.init_app(app)
    migrate.init_app(app, db, directory=os.path.join(os.path.dirname(__file__), "..", "migrations"))
    csrf.init_app(app)
    limiter.init_app(app)
    init_security(app)

    from . import models  # noqa: F401 - register tables for Alembic
    from .accounts import bp as accounts_bp
    from .admin import data_routes  # noqa: F401 - adds data management to the admin blueprint
    from .admin.auth import init_admin_auth
    from .admin.routes import bp as admin_bp
    from .api import api
    from .api.routes import blp as api_bp
    from .campus import bp as campus_bp
    from .chat import bp as chat_bp
    from .planning import bp as planning_bp
    from .public import feedback_routes, helpdesk_routes, planner_routes  # noqa: F401 - add routes to the blueprint
    from .public.routes import bp as public_bp
    from .requests import bp as requests_bp

    init_admin_auth(app)
    app.register_blueprint(public_bp)
    app.register_blueprint(chat_bp)
    app.register_blueprint(accounts_bp)
    app.register_blueprint(requests_bp)
    app.register_blueprint(planning_bp)
    app.register_blueprint(campus_bp)
    app.register_blueprint(admin_bp)
    api.init_app(app)
    api.register_blueprint(api_bp)
    csrf.exempt(api_bp)  # JSON API: no cookie login, so no CSRF risk

    _register_template_helpers(app)
    _register_cli(app)
    return app


def preload_index(app):
    """Load the model and build the index at startup so the first answer is fast."""
    from .services.engine import get_engine
    from .services.retention import purge_if_due

    with app.app_context():
        try:
            get_engine()
            purge_if_due()
        except Exception:  # e.g. the database is not migrated yet
            app.logger.warning("search index not preloaded", exc_info=True)


def _register_template_helpers(app):
    from .config import STUDY_GUIDE_URL
    from .i18n import contact_url, get_lang, t
    from .services.data_loader import data_status

    app.jinja_env.globals["t"] = t
    from .chat.routes import cat_key

    app.jinja_env.globals["cat_key"] = cat_key

    @app.template_filter("dt")
    def local_time(value, fmt="%d.%m.%Y %H:%M"):
        """Stored times are UTC; show them in Helsinki time."""
        from datetime import UTC
        from zoneinfo import ZoneInfo

        if value is None:
            return ""
        return value.replace(tzinfo=UTC).astimezone(ZoneInfo("Europe/Helsinki")).strftime(fmt)

    @app.template_filter("credits")
    def credits_filter(value):
        return f"{float(value):g}"

    @app.context_processor
    def inject_globals():
        try:
            status = data_status()
        except Exception:  # database not created yet
            status = {"source": "none", "loaded_at": None, "count": 0}
        from .admin.auth import is_admin
        from .services.accounts import current_user

        user = current_user()
        unread = 0
        if user is not None:
            from .models import Notification

            unread = Notification.query.filter_by(user_id=user.id, read=False).count()
        from .public.routes import read_prefs

        return {
            "prefs": read_prefs(),
            "current_user": user,
            "unread_count": unread,
            "data_status": status,
            "contact_url": contact_url(),
            "study_guide_url": STUDY_GUIDE_URL,
            "is_admin": is_admin(),
            "lang": get_lang(),

            "retention_days": app.config["RETENTION_DAYS"],
            "plan_retention_days": app.config["PLAN_RETENTION_DAYS"],
        }


def _register_cli(app):
    @app.cli.command("hash-password")
    @click.password_option()
    def hash_password_command(password):
        """Print a hash for ADMIN_PASSWORD_HASH."""
        from werkzeug.security import generate_password_hash

        click.echo(generate_password_hash(password))

    @app.cli.command("purge-old-data")
    def purge_command():
        """Delete question logs, feedback and plans older than the retention settings."""
        from .services.retention import purge

        click.echo(f"Deleted: {purge()}")

    @app.cli.command("seed-demo")
    def seed_demo_command():
        """Demo accounts plus realistic demo requests, plan and chat activity (DEMO_ACCOUNTS=1 only)."""
        from .services.demo_seed import seed

        if not app.config.get("DEMO_ACCOUNTS"):
            click.echo("DEMO_ACCOUNTS is off: nothing to do.")
            return
        click.echo("Demo content added." if seed() else "Demo content was already there.")

    @app.cli.command("init-data")
    def init_data_command():
        """Load the labelled sample dataset if the database has no courses yet."""
        from .models import Course
        from .services.data_loader import load_sample

        if Course.query.count():
            click.echo(f"Database already has {Course.query.count()} courses.")
        else:
            click.echo(f"No courses yet. Sample data loaded: {load_sample()}")

    @app.cli.command("load-sample")
    def load_sample_command():
        """Load the labelled sample dataset into the database."""
        from .services.data_loader import load_sample

        counts = load_sample()
        click.echo(f"Sample data loaded: {counts}")

    @app.cli.command("build-index")
    def build_index_command():
        """Build the search index now and cache the embeddings."""
        from .services.engine import get_engine

        engine = get_engine()
        click.echo(
            f"Index ready: {len(engine.courses)} courses, {len(engine.units)} sentences, "
            f"embeddings={'on' if engine.has_embeddings else 'off (BM25 only)'}"
        )
