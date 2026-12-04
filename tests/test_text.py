from app.services.text import (
    detect_intent,
    detect_language,
    expand_finnish,
    find_codes,
    split_sentences,
    tokenize,
)


def test_tokenize_drops_stopwords_and_stems():
    assert tokenize("Which courses teach the neural networks?") == ["neural", "network"]


def test_tokenize_keeps_hyphenated_codes():
    assert "sx-ict101" in tokenize("Is SX-ICT101 hard?")


def test_detect_language():
    assert detect_language("Mitä kursseja on tekoälystä?") == "fi"
    assert detect_language("onko kurssi englanniksi") == "fi"
    assert detect_language("Paljonko maksaa lukukausimaksu?") == "fi"
    assert detect_language("Which courses teach machine learning?") == "en"


def test_detect_intent():
    assert detect_intent("What are the prerequisites for X?") == "prerequisites"
    assert detect_intent("Mitkä ovat esitiedot?") == "prerequisites"
    assert detect_intent("How many credits is it?") == "credits"
    assert detect_intent("How is it assessed?") == "assessment"
    assert detect_intent("Is it taught in English?") == "language"
    assert detect_intent("Tell me about databases") == "topic"


def test_find_codes():
    assert find_codes("prereqs for sx-dat220 and TX00EX88?") == ["SX-DAT220", "TX00EX88"]
    assert find_codes("machine learning in 2026") == []


def test_expand_finnish_adds_english_terms():
    assert "security" in expand_finnish("Mitä kursseja on tietoturvasta?")
    assert "artificial intelligence" in expand_finnish("tekoälyä")
    assert expand_finnish("hello world") == ""


def test_split_sentences():
    assert split_sentences("One. Two! Three?") == ["One.", "Two!", "Three?"]
    assert split_sentences("") == []
