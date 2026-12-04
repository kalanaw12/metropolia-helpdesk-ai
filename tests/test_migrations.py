from flask_migrate import upgrade
from sqlalchemy import inspect

from app import create_app
from app.config import TestConfig
from app.extensions import db


def test_migrations_create_all_tables(tmp_path):
    class Cfg(TestConfig):
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{tmp_path / 'm.db'}"

    app = create_app(Cfg)
    with app.app_context():
        upgrade()
        tables = set(inspect(db.engine).get_table_names())
        assert set(db.metadata.tables) <= tables
        db.engine.dispose()
