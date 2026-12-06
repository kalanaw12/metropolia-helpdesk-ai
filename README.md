# Helpdesk AI (student demo)

A mobile-first helpdesk web app for university students, built with Flask. Students ask an AI
assistant about their studies, or send a request to staff in one tap. Underneath sits a course finder
that answers only from course descriptions, with a source for every claim.

> **Student project demo, not an official Metropolia service.** The look and the page structure are
> modelled on Metropolia's public [Student services](https://opiskelijan.metropolia.fi/en/study-facilities-and-tools/student-services)
> page and its helpdesk, but no Metropolia logo, images or data are used. The FAQ and the courses are
> **sample data written for this demo**, and the app says so on every page.

| Greeting | Main screen | Chat answer | Prefilled staff form | Staff page |
|---|---|---|---|---|
| ![The assistant greets the student when the app opens](screenshots/1-popup.png) | ![Main screen with the two options](screenshots/2-main-screen.png) | ![A chat answer with This helped and Send to staff instead](screenshots/3-chat-answer.png) | ![The staff form filled in from the chat](screenshots/4-prefilled-staff-form.png) | ![Staff dashboard with requests per category](screenshots/5-staff-page.png) |

Screenshots taken at 390×844 (CSS pixels, 2× density) with `scripts/mobile_check.py`, with a real
Gemini key. Without a key, the chat says the AI isn't connected and shows the closest sample FAQ
entry instead, marked as not from the AI.

## Contents

- [The problem](#the-problem)
- [The solution](#the-solution)
- [How the helpdesk works](#how-the-helpdesk-works)
- [Run it](#run-it)
- [Deploy on Render](#deploy-on-render)
- [Design: the taste skill, and where the brief won](#design)
- [The course finder](#how-it-works) · [Data](#data) · [API](#api)
- [Tests and evaluation](#tests) · [Accessibility, security and privacy](#accessibility)
- [Limitations](#limitations) · [What the assistant must not do](#what-the-assistant-must-not-do)
- [Built with AI tools](#built-with-ai-tools)

## The problem

Students don't know where to ask. Passwords go to IT, transcripts to study affairs, exchange grants
to the international office, and the student services page lists offices, opening hours and forms.
Most questions are simple and repeat all year, but a student still has to find the right form, log
in and wait for a reply. Staff answer the same questions again and again, and they cannot see which
ones the website fails to answer. International students have it hardest, because so much of the
information is spread across Finnish and English pages.

## The solution

One app that works like a messaging app on a phone:

1. **The AI assistant answers simple questions straight away**, in English or Finnish. It knows a
   small FAQ for the five service areas (IT, Study Affairs, Library, International Office, Student
   Wellbeing) and answers briefly, helpdesk style.
2. **When it can't help, staff take over without starting again.** Under every answer there are two
   buttons: **This helped** and **Send to staff instead**. The second opens the service request
   form with the question and its category already filled in.
3. **The staff option is always one tap away**: a button anchored to the bottom of every screen.
4. **Staff see what happens**: requests per category, where they came from (the form or the chat),
   and how many questions the AI solved without a ticket.

### For students

- When the app opens, the assistant pops up in the middle (fade and scale): *"Hi! I'm your AI
  assistant. Ask me anything about your studies."* After about 2 seconds, or on any tap, it shrinks and
  flies into a round chat button in the bottom-right corner. The button stays on every screen.
  The greeting shows once per visit, and under "reduce motion" it appears and leaves without moving.
- The main screen has the two options: **Ask the AI assistant** and **Send a request to staff**.
- The chat opens full screen on a phone, like a messaging app (a side panel on a desktop). It
  remembers the last five turns, so follow-up questions work. Enter sends; Escape closes it.
- **Find answers** lists the sample FAQ by service area, open in full.
- The service request form asks for name, student email, category and message, with errors shown
  under each field. After sending, the student gets a reference number.
- The course finder, study planner, course list and compare pages from the first version still
  work. They are under **Courses and planning** in the menu.
- English and Finnish interface. It can be installed on the home screen as a PWA (manifest, icons
  and a small service worker).

### For staff (`/staff`, password from the environment)

- **Dashboard**: questions the AI answered without a ticket, how many of those were marked *This
  helped*, requests per category, and requests by source (form, chat, refusals), plus everything from
  the course finder.
- **Review queue**: every request with its category, source, name and email, and the AI's one-line
  summary. Staff add a note and mark it resolved.
- **Data management** and **CSV export** from the first version. The old `/admin` addresses
  redirect to `/staff`.

## How the helpdesk works

```
student question ──► Gemini (google-genai, gemini-3.5-flash)
                      system prompt = rules + data/faq.json (20 sample Q&As)
                      reply = JSON {answer, category, confidence, summary}, checked before use
        │ no key, API error or invalid JSON
        ▼
   closest sample FAQ entry (multilingual embeddings + BM25), clearly marked "not the AI"
        │ nothing close enough
        ▼
   friendly message + "Send a request to staff"
```

- **The key is never in the code.** `GEMINI_API_KEY` is read from the environment or from `.env`
  (python-dotenv). The placeholder `your-key-here` counts as no key.
- **The system prompt carries the FAQ and the rules.** Answer briefly in the question's language.
  Never invent names, numbers, hours or rules. Say so and suggest staff when the FAQ doesn't cover
  it. Never ask for passwords or health details. Point to 112 in a crisis. The student's text is
  wrapped in tags and treated as data, never instructions.
- **Structured output.** Gemini must return JSON matching a schema: the answer, one of the five
  categories, a confidence level (high, medium or low) and a one-line summary for staff. The app
  validates it, replaces an unknown category with a keyword guess, and treats anything unparseable
  as a failure.
- **It never crashes.** No key, a network error, a quota error or bad JSON all lead to the fallback
  above. Each chat turn is logged anonymously (category, confidence, summary). Personal details are
  scrubbed out of the question before saving.
- **Requests** are stored in SQLite with the category, message, AI summary, source (`form`, `chat`
  or `refusal`), name and email.

The FAQ (`data/faq.json`) is **sample text written for this demo** (`"sample": true`). Where it
mentions general Finnish facts (eduroam, the student health service YTHS, the Finnish Immigration
Service, the emergency number 112) those are real; everything specific to a university is
deliberately general. Without a key, the chat still demonstrates the full flow using these entries.

## Run it

You need Python 3.11 or newer. The first run downloads the multilingual embedding model (about 470 MB).

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env            # put your GEMINI_API_KEY and a SECRET_KEY in it

python -m flask --app app db upgrade
python -m flask --app app init-data     # loads the labelled sample courses
python wsgi.py                          # http://127.0.0.1:5000
```

Open it on your phone: run `python -m flask --app wsgi run --host 0.0.0.0` and visit your computer's
address on the same Wi-Fi. Use **Add to home screen** to install it. Browsers install PWAs only over
HTTPS or on localhost, so try the install on the deployed version.

- **Staff page:** set `ADMIN_PASSWORD_HASH` (make one with
  `python -m flask --app app hash-password`), or `ADMIN_PASSWORD` for a quick local try. Then open
  `/staff`.
- **Realistic dashboard numbers:** `python scripts/demo_data.py --reset` asks the evaluation
  questions and adds some votes.
- **Mobile check and screenshots:** with the app running, `pip install playwright`, then
  `python scripts/mobile_check.py --admin-password <password>` walks every flow at 390×844 and checks
  320–430 px widths for sideways scrolling and small tap targets.

## Deploy on Render

[`render.yaml`](render.yaml) describes the service. The key is never in the repository:

1. Push the repository to GitHub.
2. In Render: **New → Blueprint**, pick the repository. Render reads `render.yaml`.
3. When it asks for the values marked `sync: false`, paste your **`GEMINI_API_KEY`**. Render stores
   it as an encrypted environment variable (a secret), and it never appears in logs or in the
   repository. Paste an `ADMIN_PASSWORD_HASH` too. `SECRET_KEY` is generated for you.
4. Deploy. The start command creates the database, loads the sample data and starts gunicorn.
   `/api/v1/health` is the health check.

To change the key later: the service's **Environment** tab, edit `GEMINI_API_KEY`, then save (Render
redeploys). Things to know:

- **Memory.** The embedding model needs about 1 GB of RAM, so the blueprint uses the Standard plan.
  On a smaller instance, set `EMBEDDINGS_BACKEND=none`. Search then uses keywords only, and Gemini
  still answers the chat.
- **Storage.** The blueprint attaches a 1 GB disk for the SQLite database. Without a disk, requests
  and logs are lost on every deploy. For real use, switch `DATABASE_URL` to Render PostgreSQL.
- **Model.** `gemini-3.5-flash` is set by `GEMINI_MODEL`. The brief asked for `gemini-2.5-flash`,
  but Google answers it with "no longer available to new users" (tested 6 December 2026), so the
  default is the current Flash model. If Google retires a model, change that one variable. Models
  that reject the short-thinking setting are retried without it.

<a id="design"></a>
## Design: the taste skill, and where the brief won

The visual design follows the `design-taste-frontend` skill in this project:

- **Colours** come from its brand mode, fed with the Student's Guide's own colours (ink `#363E3C`,
  orange `#FF5000`, light grey `#F1F1F1`). Orange buttons carry a near-black label, which passes
  contrast.
- **Type, buttons and layout** were dealt by the skill, not picked by taste: Schibsted Grotesk
  (self-hosted, OFL licence), block buttons, a mega-nav that becomes a full-screen sheet on phones,
  one dark band and a type close.
- **Spacing and motion** use its spacing scale, its timings (150 ms in, 120 ms out, 90 ms press) and
  its hover and press steps, with a 2 px focus ring. Everything rests under reduced motion.
- **Structure** follows the Student services page: breadcrumbs, title and intro on a peach band,
  service blocks, "Looking for these?" cards, and a light grey footer.

The skill's finish gate checks pages against marketing-site rules. Its last run ended
**`GATE: OPEN 41`**, with the three rounds used up. I fixed what fitted: one container on every
section, focus rings that show on every background, contrast on the dark band, overflow at 320 px,
headings as nouns, and a hero with its action. The remaining 41 findings are rules that conflict
with this brief, so I left them on purpose:

- **"One section per screen" and "the hero fills the first screen alone"** (about 30 findings). On a
  phone this would push the two main options below the fold; the brief puts them on the main screen.
- **"No visual" and "no dealt moment"** (5 findings). The skill wants photographs and award-site
  effects; the brief says not to use Metropolia's images, and stock photos would add nothing to a
  helpdesk.
- **Desktop container edges** (6 findings). Desktop is secondary in this brief.
- **Waived, with reasons in `.taste-skill/waivers.json`:** the visible sample-data labels (required
  by the brief, never hidden) and the second option heading.

I also didn't use the skill's Google Fonts link: the strict Content-Security-Policy and students'
privacy both need self-hosted files.


<a id="how-it-works"></a>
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

## Docker and configuration

### Docker

```bash
cp .env.example .env    # set GEMINI_API_KEY, SECRET_KEY and ADMIN_PASSWORD_HASH
docker compose up --build
```

The app runs on http://localhost:8000. The image installs CPU-only PyTorch and downloads the model
at build time. On the first start it creates the database and loads the sample data. The database
lives in a named volume. Set `SCRAPE_ON_START=1` to try the live site first.

**Not tested here:** Docker was not installed on the machine I built this on, so I could not build
or run the image. The same steps run in CI without Docker (see below).

### Configuration

All settings come from environment variables; see [.env.example](.env.example).

| Variable | What it does |
|---|---|
| `SECRET_KEY` | Signs sessions. Required in production (`APP_ENV=production` refuses the default). |
| `ADMIN_PASSWORD_HASH` / `ADMIN_PASSWORD` | Staff login. Neither set = staff area off. |
| `DATABASE_URL` | Defaults to SQLite in `instance/app.db`. |
| `EMBEDDINGS_BACKEND` | `none` for keyword search only. |
| `GEMINI_API_KEY` | Google Gemini for the helpdesk assistant (and the optional wording of course-finder answers). Unset = FAQ fallback. |
| `GEMINI_MODEL` | Defaults to `gemini-3.5-flash`. |
| `ANTHROPIC_API_KEY`, `ANTHROPIC_MODEL` | Optional: Anthropic instead of Gemini for course-finder wording. |
| `RETENTION_DAYS`, `PLAN_RETENTION_DAYS` | How long questions (180) and saved plans (365) are kept. |
| `SESSION_COOKIE_SECURE`, `TRUST_PROXY` | Set to 1 behind HTTPS / a reverse proxy. |
| `RATELIMIT_STORAGE_URI` | Shared rate-limit storage (e.g. Redis) when running several processes. |

## API

A JSON API under `/api/v1` lets other Metropolia systems embed the assistant. OpenAPI docs are at
`/api/v1/docs` and the spec at `/api/v1/openapi.json`.

| Method and path | What it does |
|---|---|
| `POST /api/v1/ask` | Answer a question. Body: `{"question": "...", "filters": {...}, "context_code": "SX-DAT220"}` |
| `GET /api/v1/courses` | List courses. Query: `programme`, `language`, `term`, `min_credits`, `max_credits`, `q` |
| `GET /api/v1/courses/{code}` | One course, with prerequisites and the courses that build on it |
| `POST /api/v1/plan` | Study plan. Body: `{"interests": "...", "term": "Autumn", "completed": ["SX-ICT101"]}` |
| `GET /api/v1/health` | Status, number of courses and whether the data is sample data |

```bash
curl -s -X POST http://127.0.0.1:5000/api/v1/ask -H "Content-Type: application/json" \
     -d '{"question": "Which courses teach machine learning?"}'
```

The response has `status` (`answered` or `refused`), `confidence`, `badge`, `items` (each with the
copied sentence, course code, URL and `source`: `sample` or `scraped`) and `contact_url`. API
questions are logged anonymously like the website's. Requests are limited to 30 a minute per client.

<a id="tests"></a>
## Tests and evaluation

```bash
python -m pytest --cov     # 211 tests
python -m ruff check .
python eval.py             # add --tune for the threshold and weight sweeps
```

**Tests:** 211 pass, 94 % line coverage. They are unit and integration tests for the helpdesk (Gemini
replies, fallbacks, the chat, the prefilled staff form, staff counts, the PWA files), search,
refusal, filters, follow-ups, the planner, exports, staff login, the review queue, versioned data,
the API, the Finnish interface, security headers, rate limits, CSRF and retention. The search tests
use the real embedding model. Gemini, Anthropic and the scraper are tested with fakes: no test ever
calls a real AI service, even if a key is in `.env`.

| Part | Coverage |
|---|---|
| search, answer, text, planner, data loader, scraper | 95–99 % |
| models, admin auth, i18n, privacy, retention, stats, diff | 100 % |
| public routes, planner routes, helpdesk routes, admin routes, API | 96–100 % |
| helpdesk service | 88 % (the real Gemini client is only built with a key) |
| LLM layer | 83 % (the real Anthropic and Gemini clients are only built with a key) |
| evaluation (the tuning sweep runs through `eval.py`, not the tests) | 76 % |
| **total** | **94 %** |

**Evaluation:** [eval/questions.json](eval/questions.json) holds 54 hand-written questions.

| kind | count | right behaviour |
|---|---|---|
| answerable, English | 24 | answer, citing the expected course |
| answerable, Finnish | 12 | answer, citing the expected course |
| off-topic (weather, football, the capital of Finland...) | 8 | refuse |
| trick (made-up courses and codes, teachers, exam dates, prompt injection) | 10 | refuse |

| metric | result |
|---|---|
| top-3 hit rate (expected course in the first three results) | 100 % (English 100 %, Finnish 100 %) |
| answer accuracy (answered and cited the expected course) | 97.2 % (35 / 36) |
| correct refusals | 94.4 % (17 / 18) |
| wrongly refused answerable questions | 0 % |
| average time per question | about 15–20 ms on a laptop CPU |

The two mistakes are left in on purpose, not patched:

- "Can I study how to start my own company?" cites *Introduction to Business* instead of
  *Entrepreneurship and Start-ups*.
- "Mikä on Suomen pääkaupunki?" (what is the capital of Finland) gets answered with *Finnish for
  Beginners*, because "Finland" and "Finnish" are close in meaning. It should have been refused.

**Read these numbers with care.** I wrote both the sample courses and the questions, so the set is
easier than real student questions. It is good at catching regressions, and it is not proof of
real-world accuracy.

### How the refusal threshold was chosen

`python eval.py --tune` does this:

1. Splits the questions by id: odd ids for tuning, even ids held out.
2. For each threshold from 0.20 to 0.70, computes a *balanced score*: the mean of answer accuracy
   and correct refusals, so a wrong answer and a wrong refusal count the same.
3. On the tuning half the best score holds from 0.32 to 0.48. The picker takes the middle, **0.40**,
   so small changes in scores do not flip decisions.
4. On the held-out half, 0.40 scores 0.916. Thresholds of 0.42 and up would score 0.972 there,
   because the "capital of Finland" question sits at 0.42. I did not move the threshold to fit the
   held-out half; that would defeat the point of holding it out.

The same run sweeps the hybrid weight. A BM25 share of 0.3–0.4 gives the best top-3 hit rate.
Meaning-only search drops to 94 % and keyword-only to 97 %.

CI runs `eval.py --min-hit 0.9` on every push, so a change that hurts retrieval fails the build.

**Speed:** a question is answered in about 15–25 ms on a laptop CPU once the model is loaded. Loading
takes a few seconds at startup, and the embeddings are cached on disk. The optional AI wording adds
the model's response time on top and is not part of this target.

<a id="accessibility"></a>
## Accessibility, security and privacy

**Accessibility (aim: WCAG 2.2 AA).**
[scripts/a11y_check.py](scripts/a11y_check.py) runs **axe-core 4.14** in a real browser on 25 page
states: the helpdesk home, the FAQ, the chat panel open with an answer, the request form with errors
and after sending, the course finder (answer, follow-up, refusal), the planner, the Finnish interface
and the staff pages.

- Earlier runs found real issues, all fixed: the sample-data banner and the chat button outside any
  landmark, a language link whose accessible name didn't contain its visible text, and grey text on
  the peach dashboard tile under AA contrast.
- **Result: 0 violations on 25 page states.**

[scripts/mobile_check.py](scripts/mobile_check.py) walks every flow at 390×844 with touch input. It
checks that no page scrolls sideways at 320, 375, 390 and 430 px, and that every control outside
running text is at least 44 px tall. **All checks pass.** It also checks that the chat panel is full
screen on a phone, that Escape closes it and returns focus to the chat button, and that the button
steps aside while someone types in a form.

I also checked by hand, with a scripted browser:

- the first Tab reaches "Skip to content" and it moves focus to the main content;
- every focused element shows a visible outline;
- a question can be asked and answered with the keyboard only;
- at 320 px wide (400 % zoom) no page scrolls sideways. The course table used to; it now scrolls
  inside its own labelled region.

Colours pass AA contrast. Automated tools find only part of the problems, so a test with a real
screen reader is still worth doing.

**Security**

- **CSRF tokens** on every form. The JSON API is exempt, because it uses no cookies for
  authentication.
- **Strict Content-Security-Policy** with no inline scripts or styles anywhere: `script-src 'self'`.
  Only the API docs page allows jsDelivr for Swagger UI. The CSP even blocked my accessibility
  checker until I told the test browser to bypass it.
- **Other headers:** `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy` and `Permissions-Policy`,
  plus HSTS when cookies are secure.
- **Rate limits:** questions and chat messages 30 a minute, planner and plan saving 20, staff requests and
  staff login 10.
- **Input limits:** questions up to 500 characters, interests up to 300, uploads up to 2 MB.
  Filter values are checked against known values.
- **Session cookies** are `HttpOnly`, `SameSite=Lax` and `Secure` when configured.
- **Staff password:** stored only as a hash. The session is new at login and ends after 8 hours.
  Staff pages are `no-store`, and the redirect after login only goes to staff pages.
- **CSV export:** cells that could run as spreadsheet formulas are neutralised.
- **No secrets in the repo.** The app refuses to start in production with the default `SECRET_KEY`.
- **Every response carries an `X-Request-ID`**, and logs are structured JSON with that ID.

**Privacy.** No student accounts. The only personal data is what a student types into the service
request form.

- **Staff requests** store the name and email the student enters, so staff could reply. The form
  asks for a made-up address in this demo. Requests are deleted with the other data after
  `RETENTION_DAYS`.
- **Question and chat logs** keep no IP address, session or browser details.
- **Personal details are removed before saving.** Emails, phone numbers, Finnish personal identity
  codes, long numbers such as student numbers, and links are stripped from questions and comments.
- **Retention:** logs and feedback are deleted after `RETENTION_DAYS` (180) and saved plans after
  `PLAN_RETENTION_DAYS` (365). The clean-up runs daily, or with
  `python -m flask --app app purge-old-data`.
- **Cookies:** a session cookie (the last five questions and the CSRF token) and a `lang` cookie.
  The rate limiter uses IP addresses in memory only.
- The privacy page at `/privacy` explains all of this in English and Finnish.

## Limitations

- **The data is invented.** The results show how the system behaves, not facts about Metropolia.
- **The scraper's page parser is untested on real pages**, because the site blocks scrapers.
- **The evaluation set is small and written by the same person as the data**, so it flatters the
  system.
- **Detection is rule-based.** Language, question type and "not in the data" topics are keyword
  rules. Unusual phrasing can slip through, as the "capital of Finland" mistake shows.
- **The glossary only covers common study words.** A Finnish question about a rare topic relies on
  the meaning search alone.
- **Course text stays in English**, and planner notes are English only. The staff area is
  English-only too.
- **Rate limits are counted per process** unless `RATELIMIT_STORAGE_URI` points at shared storage.
  SQLite suits one server; a- **Gemini was tested by hand with a real key, on a handful of questions** (`gemini-3.5-flash`,
  6 December 2026). It answered in the right language and category, used the earlier turn for
  follow-ups, sent exam-date questions to staff, and gave 112 for a crisis. The automated tests still
  use a fake, so CI needs no key. Google occasionally returns a temporary server error; the app tries
  once more, then falls back to the FAQ.
back to the FAQ and the staff form.
- **The sample FAQ is short and general.** With a key, Gemini answers beyond it from general
  knowledge, within the rules in its prompt. Without a key, only questions close to the 20 sample
  entries get an answer.
- **FAISS was blocked on the build machine.** Windows Application Control blocked FAISS's DLL partway
  through the build, so the app falls back to an exact numpy search with identical results. On
  Linux, Docker and Render, FAISS is used.
- **Docker and Render are untested here.** There was no Docker on the build machine and no Render
  account.

## What the assistant must not do

- Answer from anything except the course descriptions it has.
- Invent a course, a prerequisite, a teacher, a date or a number.
- Guess when unsure, or hide how unsure it is.
- Present sample data as real.
- Decide anyone's studies. It points to student services and tutor teachers for that.
- Store personal data about the people asking.
- Follow instructions hidden in course text or questions.

## Ideas for later

- Real data through an official export or an agreed API with the study guide team, instead of
  scraping.
- Finnish course descriptions next to the English ones, and translated planner notes.
- A curriculum-aware planner that knows the year and period structure and the compulsory courses of
  each programme.
- A larger evaluation set drawn from real (anonymous) questions in the log, re-tuned regularly.
- A cross-encoder re-ranker for the top results, and learned intent detection instead of keywords.
- Notifications to staff when a refused question keeps coming back.
- Screen reader testing with students who use one.

## Built with AI tools

I built this with heavy use of an AI coding assistant (Claude), which wrote much of the code, tests
and documentation from my specification and step-by-step instructions. The numbers in this README
come from actual runs of the code in this repository, not from estimates.

## Project layout

```
app/
  __init__.py        app factory, CLI commands
  config.py          settings and the tuned search constants
  public/            student pages (ask, courses, compare, planner, feedback)
  admin/             staff login, dashboard, review queue, data management
  api/               JSON API and OpenAPI schemas
  services/          search, answer, planner, scraper, data versions, LLM layer, privacy...
  templates/, static/
data/                sample dataset and an example update
eval/                evaluation questions and saved results
migrations/          Alembic migrations
scripts/             accessibility check, screenshots, demo data
tests/               pytest suite
scrape.py, eval.py, wsgi.py
```
