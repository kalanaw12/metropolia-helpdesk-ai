"""Sentence embeddings with an on-disk cache.

If the model cannot be loaded (no internet on first run, blocked DLL, ...)
the search falls back to BM25 only, and the app says so in the logs.
"""

import hashlib
import logging
import os
import threading
from pathlib import Path

import numpy as np

log = logging.getLogger("studyguide.embeddings")

_model_lock = threading.Lock()
_models = {}


class Embedder:
    def __init__(self, model_name, cache_dir):
        self.model_name = model_name
        self.cache_dir = Path(cache_dir)
        self._model = None

    @property
    def model(self):
        if self._model is None:
            with _model_lock:
                if self.model_name not in _models:
                    # Imported here so the app starts fast when embeddings are off.
                    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
                    from sentence_transformers import SentenceTransformer

                    log.info("loading embedding model %s", self.model_name)
                    _models[self.model_name] = SentenceTransformer(
                        self.model_name, model_kwargs={"use_kernels": False}
                    )
                self._model = _models[self.model_name]
        return self._model

    def encode(self, texts):
        vectors = self.model.encode(
            list(texts), normalize_embeddings=True, batch_size=64, show_progress_bar=False
        )
        return np.asarray(vectors, dtype="float32")

    def encode_cached(self, texts):
        """Encode a corpus, reusing vectors saved for exactly the same texts."""
        digest = hashlib.sha256(self.model_name.encode())
        for t in texts:
            digest.update(t.encode("utf-8"))
            digest.update(b"\0")
        path = self.cache_dir / f"{digest.hexdigest()[:24]}.npy"
        if path.exists():
            vectors = np.load(path)
            if vectors.shape[0] == len(texts):
                log.info("embeddings loaded from cache (%d vectors)", len(texts))
                return vectors
        vectors = self.encode(texts)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        np.save(path, vectors)
        log.info("embeddings computed and cached (%d vectors)", len(texts))
        return vectors


def make_embedder(config):
    if config.get("EMBEDDINGS_BACKEND", "sentence-transformers") == "none":
        return None
    from ..config import EMBEDDING_MODEL

    embedder = Embedder(EMBEDDING_MODEL, config["EMBEDDING_CACHE_DIR"])
    try:
        embedder.model  # noqa: B018 - load now so failures show up early
    except Exception:  # pragma: no cover - depends on the machine
        log.exception("embedding model failed to load, using BM25 only")
        return None
    return embedder
