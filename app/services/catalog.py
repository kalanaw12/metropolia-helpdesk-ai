"""Course listing helpers: filter options, filter parsing, related courses, compare."""

from ..models import Course

CREDIT_CHOICES = (3, 5, 10, 15, 30)


def filter_options():
    rows = Course.query.with_entities(Course.programme, Course.language, Course.term).all()
    terms = set()
    for _p, _l, term in rows:
        for part in term.replace(" and ", ",").split(","):
            if part.strip():
                terms.add(part.strip())
    return {
        "programmes": sorted({r[0] for r in rows}),
        "languages": sorted({r[1] for r in rows}),
        "terms": [t for t in ("Autumn", "Spring", "Summer") if t in terms]
                 + sorted(terms - {"Autumn", "Spring", "Summer"}),
        "credits": CREDIT_CHOICES,
    }


def parse_filters(args, options=None):
    """Read filters from request args. Unknown values are dropped, not trusted."""
    options = options or filter_options()
    filters = {}
    for key, allowed in (("programme", options["programmes"]),
                         ("language", options["languages"]),
                         ("term", options["terms"])):
        value = (args.get(key) or "").strip()
        if value and value in allowed:
            filters[key] = value
    for key in ("min_credits", "max_credits"):
        value = (args.get(key) or "").strip()
        if value:
            try:
                number = float(value)
            except ValueError:
                continue
            if 0 <= number <= 300:
                filters[key] = number
    return filters


def apply_filters(query, filters):
    if "programme" in filters:
        query = query.filter(Course.programme == filters["programme"])
    if "language" in filters:
        query = query.filter(Course.language == filters["language"])
    if "term" in filters:
        query = query.filter(Course.term.ilike(f"%{filters['term']}%"))
    if "min_credits" in filters:
        query = query.filter(Course.credits >= filters["min_credits"])
    if "max_credits" in filters:
        query = query.filter(Course.credits <= filters["max_credits"])
    return query


def building_on(code):
    """Courses that list this course as a prerequisite."""
    needle = f'"{code}"'
    return [c for c in Course.query.filter(Course.prerequisite_codes_json.contains(needle))
            .order_by(Course.code).all()]


def prerequisite_links(course):
    """(code, Course or None) for each prerequisite code; None means not in the data."""
    found = {c.code: c for c in Course.query.filter(Course.code.in_(course.prerequisite_codes))}
    return [(code, found.get(code)) for code in course.prerequisite_codes]


def courses_by_codes(codes):
    found = {c.code: c for c in Course.query.filter(Course.code.in_(codes))}
    return [found[c] for c in codes if c in found]
