"""Configuration, read from environment variables.

The search and refusal constants live here so they are easy to find and tune.
See the README section "Confidence and the refusal threshold" for how they
were chosen.
"""

import os
from datetime import timedelta
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# --- Search and answering -------------------------------------------------

# Weight of BM25 in the hybrid score. The rest goes to embedding similarity.
HYBRID_WEIGHT = 0.4

# BM25 scores are unbounded, so they are squashed with s / (s + BM25_SATURATION)
# before being merged with cosine similarity (which is roughly 0..1).
BM25_SATURATION = 6.0

# Answers with a confidence below this are refused ("I'm not sure").
REFUSAL_THRESHOLD = 0.40

# At or above this the answer is shown with a "high" badge; between the
# refusal threshold and this it is "medium".
HIGH_CONFIDENCE = 0.60

# How many courses an answer can list.
MAX_ANSWER_COURSES = 3

EMBEDDING_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

METROPOLIA_CONTACT_URL = "https://www.metropolia.fi/en/about-us/contact-information"
STUDY_GUIDE_URL = "https://opinto-opas.metropolia.fi/"


def _bool(name, default=False):
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL", f"sqlite:///{BASE_DIR / 'instance' / 'app.db'}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # "sentence-transformers" (default) or "none" for BM25 only.
    EMBEDDINGS_BACKEND = os.environ.get("EMBEDDINGS_BACKEND", "sentence-transformers")
    EMBEDDING_CACHE_DIR = os.environ.get(
        "EMBEDDING_CACHE_DIR", str(BASE_DIR / "instance" / "embeddings")
    )

    # Optional LLM wording layer: on only if ANTHROPIC_API_KEY or GEMINI_API_KEY is set.
    ANTHROPIC_MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-opus-5-5")
    GEMINI_MODEL = os.environ.get("GEMINI_MODEL")
    LLM_TIMEOUT = float(os.environ.get("LLM_TIMEOUT", "20"))

    MAX_QUESTION_LENGTH = 500
    # Largest accepted request body (course import files).
    MAX_CONTENT_LENGTH = 2 * 1024 * 1024
    LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO")
    LOG_JSON = _bool("LOG_JSON", True)

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _bool("SESSION_COOKIE_SECURE", False)
    # Staff sessions end after 8 hours.
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)

    # Staff password: a werkzeug hash (preferred) or a plain password that is
    # hashed at startup. Neither set = admin area off. See app/admin/auth.py.
    ADMIN_PASSWORD_HASH = os.environ.get("ADMIN_PASSWORD_HASH")
    ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD")


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    WTF_CSRF_ENABLED = False
    LOG_JSON = False
    SECRET_KEY = "test"
    ADMIN_PASSWORD_HASH = None
    ADMIN_PASSWORD = "test-password"
