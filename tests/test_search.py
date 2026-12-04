import pytest

from app.services.search import HybridSearch, matches_filters


def top_code(engine, query, **kw):
    return engine.search(query, **kw)[0].course["code"]


@pytest.mark.parametrize("query,code", [
    ("Which courses teach machine learning?", "SX-DAT210"),
    ("I want to learn about databases and SQL", "SX-ICT110"),
    ("video editing", "SX-MED120"),
    ("Where can I learn Finnish as a beginner?", "SX-GEN101"),
    ("bookkeeping and balance sheet", "SX-BUS110"),
])
def test_english_queries_find_the_right_course(engine, query, code):
    assert top_code(engine, query) == code


@pytest.mark.parametrize("query,code", [
    ("Mitä kursseja on tietoturvasta?", "SX-ICT131"),
    ("Onko kursseja tekoälystä?", "SX-DAT200"),
    ("Haluan oppia koneoppimista", "SX-DAT210"),
])
def test_finnish_queries_find_english_courses(engine, query, code):
    assert top_code(engine, query) == code


def test_semantic_search_finds_paraphrase_without_shared_words(engine):
    # No word overlap with "Video Production", only meaning.
    hits = engine.search("making short films", k=3)
    assert "SX-MED120" in [h.course["code"] for h in hits]


def test_hybrid_scores_are_sorted_and_bounded(engine):
    hits = engine.search("programming", k=10)
    scores = [h.score for h in hits]
    assert scores == sorted(scores, reverse=True)
    assert all(0 <= s <= 1 for s in scores)


def test_hits_carry_matching_sentences(engine):
    hit = engine.search("convolutional networks for computer vision", k=1)[0]
    assert hit.course["code"] == "SX-DAT220"
    assert any("computer vision" in sentence for _s, sentence, _sim in hit.units)


def test_bm25_only_mode_still_works(bm25_engine):
    assert not bm25_engine.has_embeddings
    assert top_code(bm25_engine, "machine learning") == "SX-DAT210"


def test_empty_corpus():
    assert HybridSearch([], embedder=None).search("anything") == []


def test_filters(engine):
    hits = engine.search("programming", k=50, filters={"programme": "Business Administration"})
    assert hits and all(h.course["programme"] == "Business Administration" for h in hits)
    hits = engine.search("course", k=50, filters={"term": "Spring", "max_credits": 5})
    assert hits and all("spring" in h.course["term"].lower() and h.course["credits"] <= 5
                        for h in hits)


def test_matches_filters_edge_cases():
    c = {"credits": 10, "programme": "X", "language": "English", "term": "Autumn and Spring"}
    assert matches_filters(c, {})
    assert matches_filters(c, {"term": "Spring"})
    assert not matches_filters(c, {"min_credits": 15})
    assert not matches_filters(c, {"language": "Finnish"})


def test_coverage_is_idf_weighted(engine):
    idx = engine.course_index("SX-GEN221")
    # "computing" is in the course text, the rare word "quantum" is not.
    assert engine.coverage("quantum computing", idx) < 0.5
