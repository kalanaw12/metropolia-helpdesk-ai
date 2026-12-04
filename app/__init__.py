"""Metropolia Study Guide Assistant - Flask app factory."""

import os

import click
from dotenv import load_dotenv
from flask import Flask

from .config import Config
from .extensions import csrf, db, migrate
from .logging_setup import setup_logging


def create_app(config_object=None):
    load_dotenv()
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_object or Config)
    os.makedirs(app.instance_path, exist_ok=True)

    setup_logging(app)
    db.init_app(app)
    migrate.init_app(app, db, directory=os.path.join(os.path.dirname(__file__), "..", "migrations"))
    csrf.init_app(app)

    from . import models  # noqa: F401 - register tables for Alembic
    from .admin import data_routes  # noqa: F401 - adds data management to the admin blueprint
    from .admin.auth import init_admin_auth
    from .admin.routes import bp as admin_bp
    from .public import feedback_routes, planner_routes  # noqa: F401 - add routes to the blueprint
    from .public.routes import bp as public_bp

    init_admin_auth(app)
    app.register_blueprint(public_bp)
    app.register_blueprint(admin_bp)

    _register_template_helpers(app)
    _register_cli(app)
    return app


def preload_index(app):
    """Load the model and build the index at startup so the first answer is fast."""
    from .services.engine import get_engine

    with app.app_context():
        try:
            get_engine()
        except Exception:  # e.g. the database is not migrated yet
            app.logger.warning("search index not preloaded", exc_info=True)


def _register_template_helpers(app):
    from .config import METROPOLIA_CONTACT_URL, STUDY_GUIDE_URL
    from .services.data_loader import data_status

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

        return {
            "data_status": status,
            "contact_url": METROPOLIA_CONTACT_URL,
            "study_guide_url": STUDY_GUIDE_URL,
            "is_admin": is_admin(),
        }


def _register_cli(app):
    @app.cli.command("hash-password")
    @click.password_option()
    def hash_password_command(password):
        """Print a hash for ADMIN_PASSWORD_HASH."""
        from werkzeug.security import generate_password_hash

        click.echo(generate_password_hash(password))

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
