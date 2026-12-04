"""Study planner: suggests 4-6 courses for a term from the student's interests.

It only checks what the data can show. A prerequisite course that exists in
the data is checked against the courses the student says they have done. A
prerequisite that is only text ("at least 60 credits") or a code that is not
in the data is flagged as "cannot verify", never assumed to be fine.
"""

import re
from dataclasses import dataclass, field

from .search import HybridSearch

MIN_COURSES = 4
MAX_COURSES = 6
# Courses scoring below this are not related enough to suggest.
RELEVANCE_FLOOR = 0.35
# A course must cover this share of an interest's words (weighted by rarity)...
MIN_COVERAGE = 0.75
# ...unless its meaning is clearly the same (embedding similarity).
STRONG_MEANING = 0.6
# Full-time study in Finland is 60 ECTS a year, so about 30 a term.
FULL_TIME_TERM_CREDITS = 30

NO_PREREQ_RE = re.compile(r"^\s*(no prerequisites|no prior .* (is )?needed)", re.I)


@dataclass
class PrereqCheck:
    code: str | None
    name: str | None
    status: str  # "met", "missing", "unverifiable"
    note: str = ""


@dataclass
class PlannedCourse:
    code: str
    name: str
    credits: float
    term: str
    reason: str
    score: float
    checks: list = field(default_factory=list)

    @property
    def has_problems(self):
        return any(c.status != "met" for c in self.checks)


@dataclass
class Plan:
    interests: str
    term: str
    completed: list
    courses: list = field(default_factory=list)
    notes: list = field(default_factory=list)

    @property
    def total_credits(self):
        return sum(c.credits for c in self.courses)

    @property
    def codes(self):
        return [c.code for c in self.courses]


def check_prerequisites(course, engine: HybridSearch, completed):
    """One check per prerequisite. Empty list means nothing is required."""
    checks = []
    for code in course["prerequisite_codes"]:
        idx = engine.course_index(code)
        if idx is None:
            checks.append(PrereqCheck(code, None, "unverifiable",
                                      "This course is not in the data, so it cannot be checked."))
        elif code in completed:
            checks.append(PrereqCheck(code, engine.courses[idx]["name"], "met"))
        else:
            checks.append(PrereqCheck(code, engine.courses[idx]["name"], "missing",
                                      "You have not marked this course as completed."))
    text = course["prerequisites_text"].strip()
    if text and not course["prerequisite_codes"] and not NO_PREREQ_RE.match(text):
        checks.append(PrereqCheck(None, None, "unverifiable", text))
    elif text and _has_extra_condition(text):
        checks.append(PrereqCheck(None, None, "unverifiable", text))
    return checks


def _has_extra_condition(text):
    # e.g. "Research Methods (SX-GEN240) and at least 150 credits completed."
    return bool(re.search(r"\bat least\b|\bcredits completed\b|\blevel [A-C][12]\b|equivalent", text, re.I))


SPLIT_RE = re.compile(r",|;|/|\band\b|\bor\b|\bja\b|\bsekä\b|\btai\b|\bplus\b", re.I)


def search_interests(engine, interests, filters):
    """Search each interest on its own as well as the whole text, best score wins.

    "AI and data analysis" as one query blurs both topics; searched apart,
    each finds its own courses.
    """
    parts = [p.strip() for p in SPLIT_RE.split(interests) if len(p.strip()) > 2]
    queries = [interests] + (parts if len(parts) > 1 else [])
    best = {}
    for query in queries[:6]:
        for hit in engine.search(query, k=40, filters=filters):
            if not _on_topic(engine, query, hit):
                continue
            code = hit.course["code"]
            if code not in best or hit.score > best[code].score:
                best[code] = hit
    return sorted(best.values(), key=lambda h: h.score, reverse=True)


def _on_topic(engine, query, hit):
    """A course counts for an interest if it covers most of its words or clearly means it.

    Stops "Sustainable Development" from showing up for "web development".
    """
    if hit.semantic >= STRONG_MEANING:
        return True
    return engine.coverage(query, engine.course_index(hit.course["code"])) >= MIN_COVERAGE


def make_plan(engine, interests, term, completed=(), programme=None):
    completed = {c.upper() for c in completed}
    plan = Plan(interests=interests.strip(), term=term, completed=sorted(completed))
    filters = {"term": term}
    if programme:
        filters["programme"] = programme
    hits = [h for h in search_interests(engine, interests, filters)
            if h.course["code"] not in completed]
    relevant = [h for h in hits if h.score >= RELEVANCE_FLOOR]

    candidates = []
    for hit in relevant:
        c = hit.course
        checks = check_prerequisites(c, engine, completed)
        reason = _reason(hit)
        candidates.append(PlannedCourse(c["code"], c["name"], c["credits"], c["term"], reason,
                                        round(hit.score, 3), checks))

    # Best match first. Missing prerequisites are flagged, not hidden: the
    # student may have done an equivalent course the data cannot see.
    candidates.sort(key=lambda p: -p.score)
    for p in candidates:
        if len(plan.courses) >= MAX_COURSES:
            break
        if plan.total_credits + p.credits > FULL_TIME_TERM_CREDITS and len(plan.courses) >= MIN_COURSES:
            continue
        plan.courses.append(p)

    if not plan.courses:
        plan.notes.append(f"No courses in {term} matched these interests closely enough. "
                          "Try other words, another term, or ask student services.")
    elif len(plan.courses) < MIN_COURSES:
        plan.notes.append(f"Only {len(plan.courses)} course(s) in {term} matched these interests "
                          "closely enough. I did not fill the plan with unrelated courses.")
    if plan.total_credits > FULL_TIME_TERM_CREDITS:
        plan.notes.append(f"This plan has {plan.total_credits:g} credits. Full-time study in Finland "
                          f"is 60 credits a year, so about {FULL_TIME_TERM_CREDITS} a term.")
    if any(p.has_problems for p in plan.courses):
        plan.notes.append("Some prerequisites are missing or could not be checked. They are marked "
                          "in the plan. Check them with your tutor teacher before enrolling.")
    return plan


def plan_from_codes(engine, interests, term, completed, codes):
    """Rebuild a saved plan from its course codes, using the current course data."""
    completed = {c.upper() for c in completed}
    plan = Plan(interests=interests, term=term, completed=sorted(completed))
    for code in codes:
        idx = engine.course_index(code)
        if idx is None:
            plan.notes.append(f"{code} is no longer in the course data.")
            continue
        c = engine.courses[idx]
        plan.courses.append(PlannedCourse(
            c["code"], c["name"], c["credits"], c["term"],
            (c["objectives"] or c["content"]).split(". ")[0].rstrip(".") + ".", 0.0,
            check_prerequisites(c, engine, completed)))
        if term.lower() not in c["term"].lower():
            plan.notes.append(f"{c['name']} is now listed for {c['term']}, not {term}.")
    if any(p.has_problems for p in plan.courses):
        plan.notes.append("Some prerequisites are missing or could not be checked. They are marked "
                          "in the plan. Check them with your tutor teacher before enrolling.")
    return plan


def _reason(hit):
    for section, sentence, _sim in hit.units:
        if section in ("objectives", "content"):
            return sentence
    c = hit.course
    return (c["objectives"] or c["content"]).split(". ")[0].rstrip(".") + "."
