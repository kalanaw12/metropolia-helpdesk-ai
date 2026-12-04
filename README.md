# Metropolia Study Guide Assistant

A Flask app that answers questions about courses, in English or Finnish, using only course
descriptions. Every answer links to the course it came from, shows how confident it is, and says
"I'm not sure" instead of guessing.

> **About the data:** the real study guide (opinto-opas.metropolia.fi) blocks automated access,
> so this repository runs on a **clearly labelled sample dataset of 53 invented courses** (codes
> start with `SX-`). They are not real Metropolia courses. The app says this in a banner on every
> page and in the footer. More in [Data](#data).

## The problem

Metropolia's study guide is big. Students, and international students in particular, have a hard
time finding which courses cover a topic, what they need to take first, and how courses fit
together. Staff answer the same questions again and again and cannot see what students fail to find.

## What the assistant does

- You ask a question in English or Finnish.
- It searches the course descriptions and answers with sentences copied from them. Each line links
  to its course.
- It shows a confidence badge: high, medium or low.
- If confidence is too low, it does not answer. It shows an "I'm not sure" box with a link to
  [Metropolia's contact page](https://www.metropolia.fi/en/about-us/contact-information).
- If you mention a course code that does not exist in the data, it says so.

Trust is the whole point: grounded answers, visible confidence, a clear refusal, and a way to a human.

## How it works

1. **Search, two ways at once.**
   - Keyword search with BM25 (`rank_bm25`) finds courses that use your words. A course name counts
     three times, because a match in the title matters most.
   - Meaning search with a multilingual sentence model
     (`paraphrase-multilingual-MiniLM-L12-v2`) and FAISS finds courses that mean the same thing,
     even with different words or in another language. Every sentence of every course is embedded
     separately, and a course scores as well as its best sentence. That also tells the answer which
     sentence to quote.
   - The two scores are merged: `0.4 Ã— BM25 + 0.6 Ã— meaning` (`HYBRID_WEIGHT` in
     [app/config.py](app/config.py)). BM25 scores are squashed into 0â€“1 first.
2. **Finnish questions.** The course text is English. The multilingual model handles most of the
   gap. A short Finnishâ†’English glossary of study terms (`tietoturva` â†’ security, `tekoÃ¤ly` â†’
   artificial intelligence, and so on) also widens the keyword search. It is in
   [app/services/text.py](app/services/text.py).
3. **Confidence.** Three signals, each from 0 to 1:
   - *strength*: how well the best course matches,
   - *margin*: how clearly it beats the next course,
   - *coverage*: how much of the question appears in the course text, weighted by how rare each word
     is. A missing rare word like "quantum" counts a lot; a missing common word like "learn" barely
     counts. For Finnish questions the glossary words and the meaning score are used instead.

   `confidence = 0.65 Ã— strength + 0.10 Ã— margin + 0.25 Ã— coverage`. Below `REFUSAL_THRESHOLD`
   the assistant refuses. The "Why this confidence?" panel under each answer shows the numbers.
4. **Answer.** No text is generated. The answer depends on what you asked:
   - topic questions list up to three courses, each with its best matching sentence;
   - prerequisite, credit, assessment, language and term questions answer from that field of the
     best course.

   Prerequisite courses that are missing from the data are marked "could not verify".

## Data

`scrape.py` is written to be polite. It reads robots.txt, obeys its `Crawl-delay` (10 s), waits
between requests, sends a descriptive User-Agent and caches pages on disk.

What happened when I ran it (December 2026):

- `robots.txt` allows crawling with a 10 second delay, and the sitemap lists about 9,900 English
  course URLs.
- Every course page answers with a JavaScript browser check ("Tarkistetaan selainta") instead of
  content. On a later run the sitemap itself returned HTTP 403.

Getting past a browser check would mean working around a measure that is there to keep bots out,
so the scraper does not try. It detects the block, records it, and loads
[data/sample_courses.json](data/sample_courses.json) instead. The page parser in
[app/services/scraper.py](app/services/scraper.py) is tested against a hand-written page, **not**
against live pages, because I could not get any.

With permission or an official export, real data can be loaded with
`python scrape.py --import-json courses.json`. The file should hold a list of courses with these
fields: `code`, `name`, `credits`, `programme`, `language`, `term`, `objectives`, `content`,
`prerequisites_text`, `prerequisite_codes`, `assessment` and `url`.

## Run it

Needs Python 3.11 or newer. The first run downloads the embedding model (about 470 MB).

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env                 # then set SECRET_KEY

python -m flask --app app db upgrade # create the database
python scrape.py                     # try the live site; falls back to sample data
python wsgi.py                       # http://127.0.0.1:5000
```

`python scrape.py --sample` skips the live attempt (which waits for the crawl delay).

## Tests

```bash
python -m pytest --cov
python -m ruff check .
```

119 tests, 95 % line coverage.

## Evaluation

[eval/questions.json](eval/questions.json) holds 54 hand-written questions:

| kind | count | right behaviour |
|---|---|---|
| answerable, English | 24 | answer, citing the expected course |
| answerable, Finnish | 12 | answer, citing the expected course |
| off-topic (weather, football, the capital of Finland, ...) | 8 | refuse |
| trick (made-up courses and codes, teachers, exam dates, prompt injection) | 10 | refuse |

`python eval.py` runs them all. Results with the current settings:

| metric | result |
|---|---|
| top-3 hit rate (expected course in the first three results) | 100 % (English 100 %, Finnish 100 %) |
| answer accuracy (answered and cited the expected course) | 97.2 % (35 / 36) |
| correct refusals | 94.4 % (17 / 18) |
| wrongly refused answerable questions | 0 % |
| average time per question | about 15 ms |

The two mistakes, left in on purpose rather than patched:

- "Can I study how to start my own company?" cites *Introduction to Business* instead of
  *Entrepreneurship and Start-ups*.
- "Mikä on Suomen pääkaupunki?" (what is the capital of Finland) is answered with *Finnish for
  Beginners*, because "Finland" and "Finnish" are close in meaning. It should have been refused.

**Be careful with these numbers.** I wrote both the sample courses and the questions, so the set is
easier than real student questions would be. It works well for catching regressions; it is not proof
of real-world accuracy.

### Confidence and the refusal threshold

`REFUSAL_THRESHOLD = 0.40` in [app/config.py](app/config.py). I chose it with
`python eval.py --tune`:

1. The questions are split by id: odd ids for tuning, even ids held out.
2. For each threshold from 0.20 to 0.70, the *balanced score* is the mean of answer accuracy and
   correct refusals, so a wrong answer and a wrong refusal count the same.
3. On the tuning half, the best score (1.000) holds for every threshold from 0.32 to 0.48. The
   picker takes the middle of that range, **0.40**, so small changes in scores don't flip
   decisions.
4. On the held-out half, 0.40 scores 0.916. Thresholds of 0.42 and up would score 0.972 there,
   because the "capital of Finland" question has a confidence of 0.42. I did not move the threshold
   to fit the held-out half; that would defeat the point of holding it out.

The same run also sweeps the hybrid weight. A BM25 share of 0.3–0.4 gives the best top-3 hit
rate, so `HYBRID_WEIGHT = 0.4`. Meaning-only search (0.0) drops to 94 %, and keyword-only (1.0)
to 97 %.

Some questions are refused before the score is even computed:

- questions about things course descriptions never contain (teachers, exam dates, fees, rooms,
  applications, housing), since a strong match to a course would otherwise produce a confident but
  wrong answer;
- questions naming a course code that is not in the data.

## Limitations

- The data is invented sample data. Results show how the system behaves, not facts about Metropolia.
- The language detection and question-type detection are keyword rules. Unusual phrasing can fall
  through to a plain topic search.
- The glossary only covers common study words. A Finnish question about a rare topic depends on
  the meaning search alone.
- The confidence formula and threshold are tuned on a small question set, so they may not hold up
  on real data without tuning again.

## What the assistant must not do

- Answer from anything except the course descriptions it has.
- Invent a course, a prerequisite or a number.
- Guess when unsure, or hide how unsure it is.
- Make study decisions for anyone. It points to student services for those.
- Store personal data about the people asking.

## Built with AI tools

I used AI coding tools (Claude) while building this project, for scaffolding, writing tests and
reviewing. I checked the design decisions, the data handling and the results myself.
