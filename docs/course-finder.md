# The course finder and its data

Moved from the README. The chat's `search_courses` tool uses this same search.

## The course finder: how it works

1. **Search.** Two searches run at once.
   - Keyword search (BM25, `rank_bm25`) finds courses that use your words. A course name counts three
     times.
   - Meaning search uses the multilingual sentence model `paraphrase-multilingual-MiniLM-L12-v2` with
     a FAISS index. Every sentence of every course is embedded separately, so long descriptions stay
     searchable, and a course scores as well as its best sentence. Sentences that appear in many
     courses ("Graded 0-5.") are left out because they carry no meaning.
   - The scores are merged: `0.4 × BM25 + 0.6 × meaning`. BM25 is squashed into 0–1 first. The
     weight is `HYBRID_WEIGHT` in [app/config.py](app/config.py).
2. **Finnish.** The course text is English. The multilingual model handles most of the gap, and a
   short Finnish→English glossary of study terms (`tietoturva` → security, `tekoäly` → artificial
   intelligence, and so on) widens the keyword search.
3. **Confidence.** Three signals, each from 0 to 1:
   - *strength*: how well the best course matches;
   - *margin*: how clearly it beats the next course;
   - *coverage*: how much of the question appears in the course text, weighted by how rare each word
     is. A missing rare word like "quantum" counts a lot; a missing common word barely counts.

   `confidence = 0.65 × strength + 0.10 × margin + 0.25 × coverage`. Below `REFUSAL_THRESHOLD`
   (0.40) the assistant refuses. "Why this confidence?" under each answer shows the numbers.
4. **Rules that come before the score.** Some questions are refused without searching:
   - questions about things course descriptions never contain (teachers, exam dates, fees, rooms,
     applications, housing);
   - questions naming a course code that is not in the data.
5. **Answer.** No text is generated. A topic question lists up to three courses, each with its best
   matching sentence. A question about prerequisites, credits, assessment, language or term is
   answered from that field of the best course.
6. **Optional AI wording.** Only if `ANTHROPIC_API_KEY` (or `GEMINI_API_KEY` with `GEMINI_MODEL`) is
   set:
   - The model gets the question and the retrieved course text, nothing else, and must cite course
     codes like `[SX-DAT210]`.
   - Course text is wrapped in tags and the instructions say it is data, never instructions. Tag-like
     text inside it is removed first.
   - The output is checked. It must cite at least one course, and every code it mentions must be one
     of the retrieved courses. Otherwise, or if the API fails, the student gets the plain answer.
   - Refused questions never go to the model.

   Without a key the app works exactly the same. The default model is `claude-opus-5-5`. The layer
   is tested with fake models only: I had no API key while building it.

## Data

`scrape.py` collects public English course pages (name, code, credits, programme, objectives,
content, prerequisites, assessment, language, URL and the date checked) into SQLite. It is written to
be polite:

- it reads `robots.txt` and obeys its `Crawl-delay` (10 s);
- it waits between requests and sends a descriptive User-Agent;
- it caches pages on disk.

What happened when I ran it in December 2026:

- `robots.txt` allows crawling, and the sitemap lists about 9,900 English course URLs.
- Every course page answers with a JavaScript browser check ("Tarkistetaan selainta") instead of
  content. On later runs the sitemap itself returned HTTP 403.

Getting past a browser check means working around a measure that exists to keep bots out, so the
scraper does not try. It records the block and the app uses
[data/sample_courses.json](data/sample_courses.json). The page parser is tested on a hand-written
page, **not** on live pages, because I could not get any.

With permission or an official export, real data can be loaded:

- **From the command line:** `python scrape.py --import-json courses.json` applies it at once.
- **From the staff Data page:** a JSON upload is staged for review instead.

The file needs these fields: `code`, `name`, `credits`, `programme`, `language`, `term`, `objectives`,
`content`, `prerequisites_text`, `prerequisite_codes`, `assessment` and `url`. A file that says
`"sample": true` keeps the sample label, so invented courses never pass as real ones.

Data is versioned. Every change is stored as a version with its source and run, and staff approve or
reject changes before students see them.
[data/sample_update_example.json](data/sample_update_example.json) is a small invented update for
trying the review flow.
