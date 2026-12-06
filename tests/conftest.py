import json
import logging

import pytest

from app import create_app
from app.config import EMBEDDING_MODEL, TestConfig
from app.extensions import db
from app.services.data_loader import SAMPLE_PATH, load_sample
from app.services.embeddings import Embedder
from app.services.search import HybridSearch


@pytest.fixture(scope="session")
def embed_cache(tmp_path_factory):
    return str(tmp_path_factory.mktemp("embeddings"))


@pytest.fixture(scope="session")
def embedder(embed_cache):
    return Embedder(EMBEDDING_MODEL, embed_cache)


@pytest.fixture(scope="session")
def sample_courses():
    raw = json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))["courses"]
    from app.services.data_loader import normalise

    return [dict(normalise(c), source="sample") for c in raw]


@pytest.fixture(scope="session")
def engine(sample_courses, embedder):
    return HybridSearch(sample_courses, embedder)


@pytest.fixture(scope="session")
def bm25_engine(sample_courses):
    return HybridSearch(sample_courses, embedder=None)


@pytest.fixture
def app(embed_cache, tmp_path):
    class Cfg(TestConfig):
        EMBEDDING_CACHE_DIR = embed_cache
        UPLOAD_DIR = str(tmp_path / "uploads")

    app = create_app(Cfg)
    logging.getLogger("studyguide").setLevel(logging.WARNING)
    with app.app_context():
        db.create_all()
        load_sample()
        yield app
        db.session.remove()
        db.drop_all()
        db.engine.dispose()


@pytest.fixture
def client(app):
    return app.test_client()
