"""Keeps one search index per app and rebuilds it when the course data changes."""

import logging
import threading

from flask import current_app

from ..models import Course, Meta
from .embeddings import make_embedder
from .search import HybridSearch

log = logging.getLogger("studyguide.engine")
_lock = threading.Lock()


def _state():
    return current_app.extensions.setdefault("studyguide", {})


def get_embedder():
    state = _state()
    if "embedder" not in state:
        state["embedder"] = make_embedder(current_app.config)
    return state["embedder"]


def get_assistant():
    """The Gemini helpdesk assistant, or None when GEMINI_API_KEY is not set."""
    state = _state()
    if "assistant" not in state:
        from .helpdesk import make_assistant

        state["assistant"] = make_assistant(current_app.config)
    return state["assistant"]


def get_writer():
    """The optional LLM writer, or None when no API key is configured."""
    state = _state()
    if "writer" not in state:
        from .llm import make_writer

        state["writer"] = make_writer(current_app.config)
    return state["writer"]


def get_engine():
    state = _state()
    version = Meta.get("data_version", "0")
    engine = state.get("engine")
    if engine is not None and state.get("engine_version") == version:
        return engine
    with _lock:
        if state.get("engine") is None or state.get("engine_version") != version:
            courses = [c.as_dict() for c in Course.query.order_by(Course.code).all()]
            state["engine"] = HybridSearch(courses, get_embedder())
            state["engine_version"] = version
            log.info("search index built", extra={"fields": {"courses": len(courses)}})
    return state["engine"]
