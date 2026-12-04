"""Small text helpers: tokenising, language guess, question intent, course codes."""

import re

WORD_RE = re.compile(r"[^\W_]+(?:-[^\W_]+)*", re.UNICODE)
SENTENCE_RE = re.compile(r"(?<=[.!?])\s+(?=[A-ZÄÖÅ0-9])")
# A course code mixes letters and digits, e.g. TX00EX88 or SX-ICT110.
CODE_RE = re.compile(r"\b([A-Za-z]{2,}-?[A-Za-z]*\d{2,}[A-Za-z0-9]*(?:-\d+)?)\b")

EN_STOP = set("""
a an the and or but if of to in on at by for with about from into over after before
is are was were be been being am do does did have has had i me my we our you your it its
this that these those there here what which who whom whose when where why how can could
should would will shall may might must not no yes any some all more most other such than
too very just also so as up out course courses study studies give tell show find list
please want like know learn learning take taking teach taught there anything something
""".split())

FI_STOP = set("""
ja tai sekä mutta jos on ovat oli olla ei en et emme ette eivät mitä mikä mitkä missä
miten kuinka milloin miksi kuka ketkä minä sinä hän me te he se ne tämä nämä tuo nuo
kurssi kurssit kurssia kursseja kurssin kurssilla kurssista opintojakso opintojaksot
opintojaksoa opintojaksoja onko voinko voiko haluan halusin kertoa kerro näytä
löytyy löytää jotain mitään myös vain kanssa että kun niin
""".split())

# Words that appear in nearly every course description and say nothing about topic.
DOMAIN_STOP = set("student students metropolia opiskelija opiskelijat".split())

STOPWORDS = EN_STOP | FI_STOP | DOMAIN_STOP

# Finnish study vocabulary -> English words, used only to widen the keyword
# (BM25) query for Finnish questions. Keys are word beginnings so inflected
# forms match ("tietoturvasta" starts with "tietoturva"). The embedding model
# still sees the original question.
FI_EN_GLOSSARY = {
    "tekoäly": "artificial intelligence ai",
    "koneoppi": "machine learning",
    "syväoppi": "deep learning neural networks",
    "neuroverk": "neural networks",
    "tietoturva": "security cyber",
    "kyberturva": "security cyber",
    "ohjelmoin": "programming",
    "tietokan": "database databases sql",
    "verkkosivu": "web",
    "verkkokehity": "web development",
    "web": "web",
    "mobiili": "mobile app",
    "pilvi": "cloud",
    "tietoverk": "networks network",
    "verkko": "network networks",
    "sulautet": "embedded",
    "esine": "iot internet of things",
    "data": "data",
    "analytiik": "analytics data",
    "tilasto": "statistics",
    "matematiik": "mathematics",
    "fysiik": "physics",
    "kirjanpi": "accounting bookkeeping",
    "laskentatoi": "accounting",
    "markkinoin": "marketing",
    "yrittäj": "entrepreneurship start-up",
    "talous": "finance economics",
    "rahoitu": "finance",
    "henkilöstö": "human resource",
    "logistiik": "logistics supply chain",
    "hoitotyö": "nursing",
    "sairaanhoi": "nursing",
    "lääke": "medication pharmacology medicine",
    "anatomi": "anatomy",
    "mielenterve": "mental health",
    "mekaniik": "mechanics",
    "suunnittel": "design",
    "materiaal": "materials",
    "energia": "energy",
    "automaatio": "automation",
    "robot": "robotics robots",
    "muotoilu": "design",
    "käytettävyy": "usability ux",
    "video": "video",
    "peli": "game games",
    "animaatio": "animation 3d",
    "suomen kie": "finnish",
    "suomea": "finnish",
    "suomi": "finnish",
    "ruotsi": "swedish",
    "kirjoitta": "writing",
    "tutkimu": "research",
    "kestäv": "sustainable sustainability",
    "harjoittelu": "internship",
    "opinnäyte": "thesis",
    "projekti": "project",
}

FI_HINTS = set("""
mitä mikä mitkä missä miten kuinka milloin onko voinko voiko kurssi kurssit kurssia
kursseja kurssin kurssilla opintojakso opintojaksot opintojaksoa esitiedot esitietovaatimukset
haluan käsittelee sisältää opiskella opintopistettä opintopisteitä laajuus arviointi
opetuskieli syksyllä keväällä tekoäly tekoälyä ohjelmointi ja kerro entä sen
paljonko maksaa maksu hakea haku opiskelu opiskelijana tietoturvasta tietoturva
""".split())

INTENT_KEYWORDS = {
    "prerequisites": [
        "prerequisite", "prereq", "pre-requisite", "require", "requirement",
        "need before", "needed before", "before taking", "background",
        "esitie", "edeltäv", "vaatimu", "pohjatie", "pitää osata", "tarvitsen",
    ],
    "credits": ["credit", "ects", "how many points", "laajuus", "opintopist", " op "],
    "assessment": [
        "assess", "grade", "grading", "exam", "evaluat", "pass ",
        "arvio", "arvosan", "tentti", "koe ",
    ],
    "language": [
        "language of instruction", "taught in", "teaching language", "in english",
        "in finnish", "opetuskiel", "millä kielellä", "englanniksi", "suomeksi",
    ],
    "term": [
        "which term", "what term", "semester", "when is", "when can", "autumn", "spring",
        "summer", "lukukau", "syksy", "kevä", "kesä", "milloin", "periodi",
    ],
}


# Things people ask about that course descriptions do not contain. If the
# question is about one of these, a matching course is still not an answer.
NOT_IN_DATA = {
    "teachers": ["who teaches", "teacher", "lecturer", "instructor", "professor",
                 "kuka opettaa", "opettaja", "luennoit"],
    "exam dates": ["exam date", "when is the exam", "exam day", "tenttipäiv", "milloin on tentti",
                   "tentin päivä"],
    "fees": ["tuition", " fee", "fees", "price", "how much does", "cost of", "lukukausimaksu",
             "maksaa", "hinta", "paljonko maksa"],
    "rooms and timetables": ["which room", "classroom", "timetable", "what time", "luokkahuone",
                             "lukujärjestys", "mihin aikaan"],
    # Not plain "application": "mobile application development" is a real topic.
    "applications": ["apply for", "how do i apply", "application deadline", "admission",
                     "entrance exam", "hakea", "haku ", "pääsykoe", "hakemus"],
    "housing": ["apartment", "housing", "accommodation", "asunto", "asuminen"],
}


# Words that only say *what* is asked (credits, prerequisites...) or point back
# to something said before. A question made only of these is a follow-up.
FOLLOWUP_WORDS = set("""
and what about how many much is are it its this that these those course one
prerequisite prerequisites prereq prereqs requirement requirements needed need required
credit credits ects point points worth
assessed assessment assess grade grading graded exam evaluated evaluation pass
language taught teaching instruction
term semester when offered
also then more tell
entä mitä mikä mitkä se sen siihen siitä sitä tämä tämän tuo kurssin
esitiedot esitietovaatimukset esitieto vaatimukset opintopisteet opintopistettä laajuus
arviointi arvioidaan arvosana kieli opetuskieli kielellä milloin lukukausi
""".split())
# Not in the list on purpose: "english", "finnish", "autumn"... are real topics
# ("Where can I learn Finnish?"). "Is it taught in English?" is still caught by
# the pronoun rule below.
PRONOUNS = set("it its this that these those one se sen siihen siitä sitä tämä tämän tuo".split())


def is_followup(text):
    """True if the question only makes sense with the previous turn as context."""
    words = [w.lower() for w in WORD_RE.findall(text or "")]
    if not words:
        return False
    content = [w for w in words if w not in FOLLOWUP_WORDS and w not in STOPWORDS]
    if not content:
        return True
    return bool(PRONOUNS & set(words)) and len(content) <= 1 and len(words) <= 6


def not_in_data_topic(text):
    """The kind of information the question asks for, if the data cannot have it."""
    lowered = f" {(text or '').lower()} "
    for topic, keys in NOT_IN_DATA.items():
        if any(k in lowered for k in keys):
            return topic
    return None


def tokenize(text, keep_stopwords=False):
    tokens = [t.lower() for t in WORD_RE.findall(text or "")]
    if keep_stopwords:
        return tokens
    return [_stem(t) for t in tokens if t not in STOPWORDS and len(t) > 1]


def _stem(token):
    # Very light English stemming so "networks" matches "network".
    for suffix in ("ies", "es", "s"):
        if len(token) > 4 and token.endswith(suffix) and not token.endswith("ss"):
            return token[: -len(suffix)] + ("y" if suffix == "ies" else "")
    return token


def detect_language(text):
    """Return "fi" or "en". A simple guess, good enough to pick reply phrases."""
    lowered = (text or "").lower()
    if any(ch in lowered for ch in "äöå"):
        return "fi"
    words = set(WORD_RE.findall(lowered))
    return "fi" if words & FI_HINTS else "en"


def detect_intent(text):
    lowered = f" {(text or '').lower()} "
    for intent, keys in INTENT_KEYWORDS.items():
        if any(k in lowered for k in keys):
            return intent
    return "topic"


def expand_finnish(text):
    """English glossary words for the Finnish study terms found in the text."""
    lowered = (text or "").lower()
    words = WORD_RE.findall(lowered)
    extra = []
    for stem, english in FI_EN_GLOSSARY.items():
        if " " in stem:
            if stem in lowered:
                extra.append(english)
        elif any(w.startswith(stem) for w in words):
            extra.append(english)
    return " ".join(extra)


def find_codes(text):
    """Course-code-looking tokens, upper-cased."""
    return [m.upper() for m in CODE_RE.findall(text or "")]


def split_sentences(text):
    text = " ".join((text or "").split())
    if not text:
        return []
    return [s.strip() for s in SENTENCE_RE.split(text) if s.strip()]
