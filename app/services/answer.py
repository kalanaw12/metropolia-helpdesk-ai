"""Turns search results into a grounded answer, or a refusal.

Every sentence shown to the student is copied from a course description and
carries the course it came from. Nothing is generated here.
"""

from dataclasses import asdict, dataclass, field

from ..config import HIGH_CONFIDENCE, MAX_ANSWER_COURSES, REFUSAL_THRESHOLD
from .text import detect_intent, detect_language, find_codes, is_followup, not_in_data_topic

# Courses whose score is within this distance of the best one are listed too.
TOPIC_SPREAD = 0.15


@dataclass
class AnswerItem:
    code: str
    name: str
    credits: float
    text: str
    section: str
    url: str
    source: str


@dataclass
class Answer:
    question: str
    lang: str
    intent: str
    status: str  # "answered" or "refused"
    confidence: float
    badge: str  # "high", "medium" or "low"
    items: list = field(default_factory=list)
    reason: str = ""
    signals: dict = field(default_factory=dict)
    prerequisites: list = field(default_factory=list)
    llm: object = None  # LLMResult when the optional LLM layer ran

    @property
    def refused(self):
        return self.status == "refused"

    def to_dict(self):
        return asdict(self)


def badge_for(confidence, threshold=REFUSAL_THRESHOLD):
    if confidence >= max(HIGH_CONFIDENCE, threshold):
        return "high"
    if confidence >= threshold:
        return "medium"
    return "low"


def retrieve_codes(engine, question, k=3, filters=None):
    """Top-k course codes for a question, as the answer step sees them."""
    known = [c for c in find_codes(question) if engine.course_index(c) is not None]
    codes = known[:1] + [h.course["code"] for h in engine.search(question, k=k + 1, filters=filters)]
    return list(dict.fromkeys(codes))[:k]


def compute_confidence(engine, question, hits, lang):
    """Confidence from three signals, each between 0 and 1.

    - strength: how well the best course matches (the hybrid score)
    - margin: how clearly it beats the runner-up
    - coverage: how many of the question's words appear in the course text.
      Course text is English, so for Finnish questions the semantic
      similarity stands in for word coverage.
    """
    s1 = hits[0].score
    s2 = hits[1].score if len(hits) > 1 else 0.0
    strength = _scale(s1, low=0.30, high=0.65)
    margin = min(max(s1 - s2, 0.0) / 0.10, 1.0)
    idx = engine.course_index(hits[0].course["code"])
    lexical = engine.coverage(question, idx)
    coverage = lexical if lang == "en" else max(lexical, _scale(hits[0].semantic, 0.2, 0.7))
    confidence = 0.65 * strength + 0.10 * margin + 0.25 * coverage
    signals = {
        "top_score": round(s1, 3),
        "second_score": round(s2, 3),
        "bm25": round(hits[0].bm25, 3),
        "semantic": round(hits[0].semantic, 3),
        "strength": round(strength, 3),
        "margin": round(margin, 3),
        "coverage": round(coverage, 3),
    }
    return round(confidence, 3), signals


def _scale(value, low, high):
    return min(max((value - low) / (high - low), 0.0), 1.0)


def answer_question(engine, question, filters=None, threshold=None, context_code=None):
    """Answer a question.

    context_code is the course the previous turn was about. It is used only
    when the question is a follow-up ("and its prerequisites?") with no topic
    or course code of its own.
    """
    threshold = REFUSAL_THRESHOLD if threshold is None else threshold
    question = " ".join((question or "").split())
    lang = detect_language(question)
    intent = detect_intent(question)

    def refuse(reason, confidence=0.0, signals=None):
        return Answer(question, lang, intent, "refused", confidence, "low",
                      reason=reason, signals=signals or {})

    if not question:
        return refuse("empty")

    missing = not_in_data_topic(question)
    if missing:
        return refuse("not_in_data", signals={"topic": missing})

    # A course code in the question is the strongest signal there is.
    codes = find_codes(question)
    known = [c for c in codes if engine.course_index(c) is not None]
    if codes and not known:
        return refuse("unknown_code", signals={"codes": codes})
    signals = {}
    if not codes and context_code and engine.course_index(context_code) is not None \
            and is_followup(question):
        known = [context_code]
        signals["follow_up_of"] = context_code
    if known:
        course = engine.courses[engine.course_index(known[0])]
        hits = [h for h in engine.search(question, k=len(engine.courses))
                if h.course["code"] == known[0]]
        signals.setdefault("exact_code", known[0])
        answer = Answer(question, lang, intent, "answered", 0.95, "high", signals=signals)
        _fill(answer, engine, course, hits[0] if hits else None, intent)
        return answer

    hits = engine.search(question, k=10, filters=filters)
    if not hits:
        return refuse("no_results")
    confidence, signals = compute_confidence(engine, question, hits, lang)
    if confidence < threshold:
        return refuse("low_confidence", confidence, signals)

    answer = Answer(question, lang, intent, "answered", confidence,
                    badge_for(confidence, threshold), signals=signals)
    if intent == "topic":
        best = hits[0].score
        for rank, hit in enumerate(hits[:MAX_ANSWER_COURSES]):
            if hit.score < best - TOPIC_SPREAD:
                break
            # Extra courses must share at least some words with the question,
            # so a vaguely similar course is not presented as an answer.
            if rank > 0 and engine.coverage(question, engine.course_index(hit.course["code"])) == 0:
                continue
            section, sentence = _best_sentence(hit)
            answer.items.append(_item(hit.course, sentence, section))
    else:
        _fill(answer, engine, hits[0].course, hits[0], intent)
    return answer


def _fill(answer, engine, course, hit, intent):
    if intent == "prerequisites":
        text = course["prerequisites_text"] or "The course description lists no prerequisites."
        answer.items.append(_item(course, text, "prerequisites_text"))
        for code in course["prerequisite_codes"]:
            idx = engine.course_index(code)
            answer.prerequisites.append({
                "code": code,
                "name": engine.courses[idx]["name"] if idx is not None else None,
                "in_data": idx is not None,
            })
    elif intent == "credits":
        answer.items.append(_item(course, f"{course['credits']:g} ECTS credits.", "credits"))
    elif intent == "assessment":
        answer.items.append(_item(course, course["assessment"] or "Not stated.", "assessment"))
    elif intent == "language":
        answer.items.append(
            _item(course, f"Language of instruction: {course['language']}.", "language"))
    elif intent == "term":
        answer.items.append(_item(course, f"Offered in: {course['term']}.", "term"))
    else:
        section, sentence = _best_sentence(hit) if hit else ("objectives", course["objectives"])
        answer.items.append(_item(course, sentence, section))


def _best_sentence(hit):
    """The best matching sentence about what the course teaches.

    Objectives and content describe the topic; assessment or prerequisite
    lines are not a good answer to "which course covers X".
    """
    for section, sentence, _sim in hit.units:
        if section in ("objectives", "content"):
            return section, sentence
    c = hit.course
    first = (c["objectives"] or c["content"]).split(". ")[0].rstrip(".") + "."
    return "objectives", first


def _item(course, text, section):
    return AnswerItem(course["code"], course["name"], course["credits"], text, section,
                      course["url"], course.get("source", "sample"))
