"""Removes personal data from free text before it is stored.

Students sometimes paste their email, phone number or student number into a
question. None of that is needed to improve the course data, so it is
replaced before anything is written to the database.
"""

import re

PATTERNS = [
    (re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+"), "[email]"),
    # Finnish personal identity code: ddmmyy, century sign, 3 digits, check char
    (re.compile(r"\b\d{6}[-+A-FYXWVU]\d{3}[0-9A-Y]\b", re.I), "[id]"),
    (re.compile(r"(?<![\w-])\+?\d[\d\s-]{7,}\d\b"), "[phone]"),
    # Student numbers and other long numbers
    (re.compile(r"\b\d{6,}\b"), "[number]"),
    (re.compile(r"https?://\S+"), "[link]"),
]


def scrub(text, limit=500):
    text = " ".join((text or "").split())
    for pattern, replacement in PATTERNS:
        text = pattern.sub(replacement, text)
    return text[:limit]
