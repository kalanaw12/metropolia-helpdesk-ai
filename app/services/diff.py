"""Word-level diffs between two versions of a course, for staff review."""

import difflib

from markupsafe import Markup, escape

FIELD_LABELS = {
    "name": "Name", "credits": "Credits", "programme": "Degree programme",
    "language": "Language", "term": "Term", "objectives": "Objectives", "content": "Content",
    "prerequisites_text": "Prerequisites", "prerequisite_codes": "Prerequisite codes",
    "assessment": "Assessment", "url": "URL",
}


def _text(value):
    if isinstance(value, list):
        return ", ".join(value)
    if isinstance(value, float):
        return f"{value:g}"
    return "" if value is None else str(value)


def word_diff(old, new):
    """HTML with removed words in <del> and added words in <ins>. Everything is escaped."""
    a, b = old.split(), new.split()
    out = []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        if op == "equal":
            out.append(escape(" ".join(a[i1:i2])))
        if op in ("delete", "replace"):
            out.append(Markup("<del>{}</del>").format(" ".join(a[i1:i2])))
        if op in ("insert", "replace"):
            out.append(Markup("<ins>{}</ins>").format(" ".join(b[j1:j2])))
    return Markup(" ").join(out)


def field_diffs(previous, new):
    """Fields that differ, with old text, new text and an inline diff."""
    previous = previous or {}
    rows = []
    for field, label in FIELD_LABELS.items():
        old, new_value = _text(previous.get(field)), _text(new.get(field))
        if old != new_value:
            rows.append({"field": field, "label": label, "old": old, "new": new_value,
                         "html": word_diff(old, new_value)})
    return rows
