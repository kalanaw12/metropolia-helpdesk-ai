"""Hybrid course search: BM25 + multilingual embeddings (FAISS), merged by weight.

The index is built from plain course dicts so it can be tested without a
database. Embeddings are computed per sentence ("unit"); a course's semantic
score is the best similarity of any of its sentences. That keeps long course
descriptions searchable even though the model only reads ~128 tokens at a time,
and it tells the answer layer which sentence matched.
"""

import logging
import math
from dataclasses import dataclass, field

import numpy as np
from rank_bm25 import BM25Okapi

from ..config import BM25_SATURATION, HYBRID_WEIGHT
from .text import detect_language, expand_finnish, split_sentences, tokenize

log = logging.getLogger("studyguide.search")

SECTIONS = ("objectives", "content", "prerequisites_text", "assessment")


@dataclass
class Unit:
    course_idx: int
    section: str
    sentence: str


@dataclass
class Hit:
    course: dict
    score: float
    bm25: float
    semantic: float
    # (section, sentence, similarity), best first
    units: list = field(default_factory=list)


class HybridSearch:
    def __init__(self, courses, embedder=None, weight=HYBRID_WEIGHT):
        self.courses = list(courses)
        self.embedder = embedder
        self.weight = weight if embedder is not None else 1.0

        self.doc_tokens = [tokenize(self._doc_text(c)) for c in self.courses]
        self.token_sets = [set(t) for t in self.doc_tokens]
        self.doc_freq = {}
        for tokens in self.token_sets:
            for t in tokens:
                self.doc_freq[t] = self.doc_freq.get(t, 0) + 1
        # rank_bm25 divides by zero on an empty corpus.
        self.bm25 = BM25Okapi(self.doc_tokens) if self.courses else None

        boilerplate = self._boilerplate(self.courses)
        self.units = []
        for i, c in enumerate(self.courses):
            self.units.append(Unit(i, "name", f"{c['name']} ({c['code']}), {c['programme']}"))
            for section in SECTIONS:
                for sentence in split_sentences(c.get(section, "")):
                    if sentence.lower() not in boilerplate:
                        self.units.append(Unit(i, section, sentence))
        self.unit_tokens = [set(tokenize(u.sentence)) for u in self.units]

        self.index = None
        if self.embedder is not None and self.units:
            texts = [f"{self.courses[u.course_idx]['name']}: {u.sentence}" for u in self.units]
            vectors = self.embedder.encode_cached(texts)
            self.index = make_index(vectors)

    @staticmethod
    def _boilerplate(courses, share=0.15, minimum=5):
        """Sentences repeated in many courses ("Graded 0-5.", "No prerequisites.").

        They say nothing about a course, but prefixed with the course name
        their embedding becomes mostly the name, which matches too much.
        """
        counts = {}
        for c in courses:
            seen = set()
            for section in SECTIONS:
                for sentence in split_sentences(c.get(section, "")):
                    seen.add(sentence.lower())
            for s in seen:
                counts[s] = counts.get(s, 0) + 1
        limit = max(minimum, share * len(courses))
        return {s for s, n in counts.items() if n >= limit}

    @staticmethod
    def _doc_text(c):
        # The name counts three times: a match in the title matters most.
        parts = [c["name"]] * 3 + [
            c["code"], c["programme"], c.get("objectives", ""), c.get("content", ""),
            c.get("prerequisites_text", ""), c.get("assessment", ""),
        ]
        return " ".join(parts)

    @property
    def has_embeddings(self):
        return self.index is not None

    def encode_query(self, query):
        if self.embedder is None:
            return None
        return self.embedder.encode([query])[0]

    def search(self, query, k=10, filters=None, query_vector=None):
        if not self.courses:
            return []
        q_tokens = self.query_tokens(query)
        n = len(self.courses)

        raw_bm25 = self.bm25.get_scores(q_tokens) if q_tokens else np.zeros(n)
        bm25 = raw_bm25 / (raw_bm25 + BM25_SATURATION)

        semantic = np.zeros(n)
        best_units = {i: [] for i in range(n)}
        if self.index is not None:
            if query_vector is None:
                query_vector = self.encode_query(query)
            limit = min(len(self.units), 2048)
            sims, ids = self.index.search(np.asarray([query_vector], dtype="float32"), limit)
            for sim, uid in zip(sims[0], ids[0], strict=True):
                if uid < 0:
                    continue
                unit = self.units[uid]
                i = unit.course_idx
                if sim > semantic[i]:
                    semantic[i] = sim
                best_units[i].append((unit.section, unit.sentence, float(sim)))
        else:
            q_set = set(q_tokens)
            for uid, unit in enumerate(self.units):
                overlap = len(q_set & self.unit_tokens[uid])
                if overlap:
                    best_units[unit.course_idx].append(
                        (unit.section, unit.sentence, overlap / max(len(q_set), 1))
                    )
            for units in best_units.values():
                units.sort(key=lambda u: u[2], reverse=True)

        scores = self.weight * bm25 + (1 - self.weight) * semantic
        hits = []
        for i in np.argsort(-scores):
            course = self.courses[i]
            if filters and not matches_filters(course, filters):
                continue
            hits.append(Hit(course, float(scores[i]), float(bm25[i]), float(semantic[i]),
                            best_units[i][:5]))
            if len(hits) >= k:
                break
        return hits

    @staticmethod
    def query_tokens(query):
        """Tokens for keyword search. Finnish questions get English glossary words added."""
        tokens = tokenize(query)
        if detect_language(query) == "fi":
            tokens += tokenize(expand_finnish(query))
        return tokens

    def idf(self, token):
        n = len(self.courses)
        return math.log((n + 1) / (self.doc_freq.get(token, 0) + 0.5))

    def coverage(self, query, course_idx):
        """How much of the question the course text covers, weighted by word rarity.

        A rare word missing from the course ("quantum", "apartment") lowers
        coverage a lot; a common one ("learn") barely matters.
        """
        if detect_language(query) == "fi":
            q = set(tokenize(expand_finnish(query)))
        else:
            q = set(tokenize(query))
        if not q:
            return 0.0
        total = sum(self.idf(t) for t in q)
        covered = sum(self.idf(t) for t in q if t in self.token_sets[course_idx])
        return covered / total if total else 0.0

    def course_index(self, code):
        for i, c in enumerate(self.courses):
            if c["code"] == code:
                return i
        return None


class NumpyFlatIP:
    """Exact inner-product search with the same interface as faiss.IndexFlatIP.

    Used when FAISS cannot load (for example when Windows Application Control blocks its
    DLL). For a flat index the results are identical; FAISS is only faster on large corpora.
    """

    def __init__(self, vectors):
        self.vectors = np.asarray(vectors, dtype="float32")

    def search(self, queries, k):
        sims = np.asarray(queries, dtype="float32") @ self.vectors.T
        k = min(k, self.vectors.shape[0])
        order = np.argsort(-sims, axis=1)[:, :k]
        return np.take_along_axis(sims, order, axis=1), order


def make_index(vectors):
    try:
        import faiss
    except ImportError as exc:
        log.warning("FAISS not available (%s); using exact numpy search instead", exc)
        return NumpyFlatIP(vectors)
    index = faiss.IndexFlatIP(vectors.shape[1])
    index.add(vectors)
    return index


def matches_filters(course, filters):
    if not filters:
        return True
    min_c = filters.get("min_credits")
    max_c = filters.get("max_credits")
    if min_c is not None and course["credits"] < min_c:
        return False
    if max_c is not None and course["credits"] > max_c:
        return False
    for key in ("programme", "language"):
        wanted = filters.get(key)
        if wanted and course.get(key) != wanted:
            return False
    term = filters.get("term")
    # A course can run in several terms, e.g. "Autumn and Spring".
    if term and term.lower() not in course.get("term", "").lower():
        return False
    return True
