# Helpdesk AI (student demo)

An AI-assisted student helpdesk for Metropolia University of Applied Sciences, built as a mobile-first
Flask web app. Students get an answer in seconds from an AI assistant that knows the course catalogue,
the FAQ and the web, and reach a person in one tap when they need one. Staff get a ticket queue,
AI-drafted replies and analytics.

> Student project demo, not an official Metropolia service. Courses, timetables, campus data and the FAQ
> are clearly labelled **sample data** (see [Data](#data-and-limitations)).

| | | | |
|---|---|---|---|
| ![Assistant greeting popup](screenshots/01-popup.png) | ![Home with the bottom navigation](screenshots/02-home.png) | ![Chat answer with course cards](screenshots/03-chat-course-cards.png) | ![Chat answer with source chips](screenshots/04-chat-sources.png) |
| ![My requests with statuses](screenshots/05-my-requests.png) | ![My plan with the credit tracker](screenshots/06-planner.png) | ![Campus map](screenshots/07-campus-map.png) | ![Staff dashboard](screenshots/08-staff-dashboard.png) |
| ![Staff charts](screenshots/08b-staff-charts.png) | ![Dark mode ticket queue](screenshots/09-dark-ticket-queue.png) | ![Dark mode home](screenshots/10-dark-home.png) | ![Onboarding slide](screenshots/00-onboarding.png) |

All screenshots are 390×844 (a phone), taken from a fresh demo database (`flask seed-demo`).

## Contents

- [The problem](#the-problem) · [The solution](#the-solution) · [Features](#features)
- [How the AI decides what to do](#how-the-ai-decides-what-to-do) · [Tech stack](#tech-stack) · [Code structure](#code-structure)
- [Run it](#run-it) · [Demo accounts](#demo-accounts) · [Deploy on Render](#deploy-on-render) · [Configuration](#configuration)
- [Tests](#tests) · [Security and privacy](#security-and-privacy) · [Data and limitations](#data-and-limitations)

## The problem

- Students don't know **who to ask**: IT, study affairs, the library, the international office or wellbeing services.
- **Simple questions become tickets**, and the answer arrives by email days later.
- Staff answer **the same questions again and again**, and urgent cases get lost in the queue.

## The solution

1. **Ask the AI first.** It answers from the real course data, the FAQ and, when those don't cover it, a web search,
   in English or Finnish, with a "Sure" / "Not sure, check with staff" label.
2. **A person in one tap.** The AI drafts the staff request (summary, category, priority) with the chat attached.
   The student follows it in **My requests**: a timeline, replies, attachments and notifications.
3. **Plan and get around.** Build a semester, check prerequisites, clashes and credits, book study rooms and
   appointments, see opening hours, lunch and events.
4. **Staff work faster.** A filtered queue, AI-suggested replies, assignment, analytics, and an FAQ that grows from
   the questions the AI couldn't answer.

## Features

**AI assistant (chat panel on every page)**
- `search_courses` function tool on the **same search and data as the Course Finder**; course results as tappable
  cards and a "See all in Course Finder" link with the search filled in.
- FAQ answers, then **Google Search grounding** (Metropolia's sites first) with **Sources** chips.
- **Streamed replies** with a typing indicator; the **whole conversation** is sent with each request, so follow-ups work.
- Suggestion chips, **voice input** (Web Speech API, English or Finnish), **read aloud**, **screenshot upload**
  (Gemini explains an error), **Explain simpler**, **Translate**, **copy** and **share**.
- **Urgent detection** (deadline and stress words) raises the priority and offers staff at once.
- **Wellbeing safety:** crisis messages never go to the AI; help contacts (112, a crisis helpline, student health)
  and staff appear immediately.
- **Saved chats** (on the device) to continue later; **New chat**; off-topic questions politely declined.
- Star rating **once**, only after a real answer: on "This helped", when closing the chat, or after 60 s idle.

**Student requests**
- **My requests** with Sent / In progress / Solved, a **timeline** of messages and status changes, **replies**
  inside a ticket, **attachments** (images and PDF, 5 MB, checked by content, safe names).
- **Bell** with unread count, in-app toasts and **Web Push**; rate the staff answer when solved.
- "**Did one of these help?**" shows similar solved questions while a new request is typed.

**Courses and planning**
- Recommendations from **interests, programme and year**; **prerequisite checker** ("You need X before Y").
- **Credit tracker** toward graduation, **weekly timetable**, **clash checker**, **deadline reminders**
  (in the plan and as notifications), **.ics calendar export**.
- **Course reviews** with stars, **saved courses**, and **Build my semester**: the AI proposes a plan from the
  course data, checked against the catalogue, and the student accepts it into the plan.

**Campus and services** — campus **map** (tappable SVG), **study room booking**, **appointments** with study
affairs / a counsellor / the international office, **opening hours** with Open now / Closed, **lunch menus**,
**events**, a **library search** shortcut (Metropolia's Finna) and a **new student checklist** saved per student.

**Staff side (`/staff`)** — **analytics** with Chart.js (top questions, busiest categories, AI solve rate,
average first-reply time, ratings), **ticket queue** with filters and search, **AI-suggested replies**, **assign
to staff**, "**Questions the AI couldn't answer**" with **Add to FAQ**, an **FAQ editor** and **CSV reports**.

**Design and mobile** — **dark mode** (follows the system), **bigger text** and **high contrast** settings,
**bottom navigation**, **onboarding** slides, **skeletons** and **page transitions**, an installable **PWA** with an
**offline page**, 44 px tap targets, 16 px text, keyboard focus styles, English / Suomi everywhere.

**Account and trust** — **student and staff login** (hashed passwords), **profile** (programme, year, interests),
**download my data** (JSON), **delete my chats**, **delete my account**, and a human option on every AI screen.

## How the AI decides what to do

```
student message
   │
   ├─ crisis words? ──────────────► help contacts + staff, no AI call           (services/assistant.py: CRISIS)
   │
   ├─ Gemini request 1: system prompt (rules, site guide, FAQ) + whole conversation + tool search_courses
   │     │
   │     ├─ calls search_courses ──► Course Finder search (services/search.py) ─► answer with real courses + cards
   │     ├─ [[ANSWER]] / [[ANSWER:UNSURE]] ─► FAQ or general answer, "Sure" / "Not sure"
   │     ├─ [[SMALLTALK]] / [[DECLINE]] ─► one friendly line (no rating, no buttons)
   │     ├─ [[STAFF]] ─► general guidance + "Send to staff" (grades, records, wellbeing)
   │     └─ [[SEARCH]] or a weak answer ─┐
   │                                     ▼
   ├─ Gemini request 2: Google Search grounding only (function calling and search are not combined in one
   │     request) ─► answer + Sources chips; no search quota ─► honest answer + "Check the official page"
   │
   └─ deadline/stress words ─► urgent: priority high + "A person can help you straight away"
```

The tag at the start of each reply is parsed while streaming and never shown. Course codes the model writes
are checked against the catalogue. No AI key? The app still answers from the FAQ and the course search.

## Tech stack

- **Python 3.13, Flask 3** with blueprints; **SQLAlchemy 2 + Alembic** on SQLite (PostgreSQL via `DATABASE_URL`)
- **Google Gemini** (`google-genai`): function calling, Google Search grounding, streaming, image input, JSON schema
- **Hybrid search**: BM25 + multilingual `sentence-transformers` (Finnish questions find English courses)
- **Server-rendered Jinja templates**, one dependency-free JavaScript file, **Chart.js** (served locally),
  a **service worker** with **Web Push** (`pywebpush`, VAPID)
- **Flask-WTF** (CSRF), **Flask-Limiter**, a strict **Content-Security-Policy**, **flask-smorest** JSON API
- **pytest** (290+ tests), **ruff**, **Playwright** browser checks at 390 px, **Docker**, **Render** blueprint

## Code structure

```
app/
  chat/        AI chat: streaming, rewrite, draft request, escalate, rating      (blueprint "chat")
  requests/    My requests, ticket timeline, attachments, notifications, push    (blueprint "requests")
  accounts/    login, profile, data download, account deletion                   (blueprint "accounts")
  planning/    My plan, timetable, .ics, Build my semester, reviews, favourites  (blueprint "planning")
  campus/      map, rooms, appointments, hours, lunch, events, checklist         (blueprint "campus")
  admin/       staff dashboard, ticket queue, FAQ editor, reports                (blueprint "admin", /staff)
  public/      home, FAQ, Course Finder, compare, planner form, settings, PWA     (blueprint "public")
  api/         JSON API with OpenAPI docs
  services/    the logic, no Flask routes:
    assistant.py   reply orchestration (tool, FAQ, search, safety, urgency)
    helpdesk.py    Gemini wrapper, FAQ, staff drafts and suggested replies
    search.py      hybrid course search      my_plan.py   planning      campus.py   campus services
    tickets.py     timeline, files, notify    push.py      Web Push      accounts.py logins
data/          sample courses, FAQ, schedule, calendar, campus, checklist (all labelled sample data)
migrations/    Alembic migrations             tests/       pytest
```

More: [docs/architecture.md](docs/architecture.md), [docs/decisions.md](docs/decisions.md),
[docs/course-finder.md](docs/course-finder.md), [docs/evaluation.md](docs/evaluation.md),
[docs/api.md](docs/api.md), [docs/design.md](docs/design.md), [docs/demo.md](docs/demo.md).

## Run it

You need Python 3.11+ (3.13 tested). The first run downloads the multilingual embedding model (about 470 MB).

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env                    # put your GEMINI_API_KEY and a SECRET_KEY in it

python -m flask --app app db upgrade
python -m flask --app app init-data     # loads the labelled sample courses
python -m flask --app app seed-demo     # optional: demo requests, plan and dashboard data
python wsgi.py                          # http://127.0.0.1:5000
```

- **Gemini key:** get one at <https://aistudio.google.com/apikey> and put it in `.env` as `GEMINI_API_KEY`.
  It is never in the code. Without a key the app still works, with FAQ and course-search answers.
- **Google Search grounding** needs a Gemini plan with search quota (the free tier returned
  `429 RESOURCE_EXHAUSTED` for search in testing). Without it, answers that need the web are marked
  "Not sure" and link to the official student guide.
- **Install it on a phone:** browsers install PWAs over HTTPS or on localhost, so try it on the deployed version.

## Demo accounts

Created automatically while `DEMO_ACCOUNTS=1` (the default):

| Role | Email | Password | Opens |
|---|---|---|---|
| Student (ICT, year 2) | `student@demo` | `demo123` | My requests, My plan, profile, bookings |
| Student (Business, year 1) | `student2@demo` | `demo123` | the same, another student |
| Staff | `staff@demo` | `demo123` | `/staff`: dashboard, queue, FAQ |
| Staff | `staff2@demo` | `demo123` | `/staff` (for assigning tickets) |

Passwords are stored as salted hashes. A shared staff password (`ADMIN_PASSWORD_HASH`) also still opens `/staff`.
Set `DEMO_ACCOUNTS=0` for anything real.

## Deploy on Render

[`render.yaml`](render.yaml) is a Render blueprint (a [`Procfile`](Procfile) and a [`Dockerfile`](Dockerfile) are
there too). The Gemini key is never in the repository.

1. Push the repository to GitHub. In Render: **New → Blueprint** and pick it.
2. When Render asks for the `sync: false` values, paste **`GEMINI_API_KEY`** (stored as an encrypted secret).
   `SECRET_KEY` is generated. VAPID keys are optional: without them a key pair is made on the disk.
3. Deploy. The start command runs the migrations, loads the sample data, seeds the demo content and starts
   **gunicorn** (one worker with threads, so streamed replies and the model share one process).
   `/api/v1/health` is the health check.

Notes: the embedding model needs about 1 GB RAM (Standard plan); on a smaller instance set
`EMBEDDINGS_BACKEND=none`. The 1 GB disk keeps SQLite, uploads and push keys; for real use point
`DATABASE_URL` at Render PostgreSQL.

## Configuration

| Variable | What it does |
|---|---|
| `GEMINI_API_KEY` | Gemini key (`.env` only). Without it the chat uses the FAQ and course search. |
| `GEMINI_MODEL` | Default `gemini-3.5-flash`. |
| `SECRET_KEY` | Required in production (the app refuses the default). |
| `DEMO_ACCOUNTS` | `1` creates the demo accounts; `0` for real use. |
| `ADMIN_PASSWORD_HASH` | Optional shared staff password (`flask --app app hash-password`). |
| `DATABASE_URL` | Default SQLite in `instance/app.db`. |
| `UPLOAD_DIR` | Attachments; default `instance/uploads`. |
| `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY`, `VAPID_SUBJECT` | Web Push keys; made automatically in development. |
| `EMBEDDINGS_BACKEND` | `none` for keyword-only search on small servers. |
| `SESSION_COOKIE_SECURE`, `TRUST_PROXY` | `1` behind HTTPS and a proxy (Render). |

See [`.env.example`](.env.example). `.env`, `instance/` (database, uploads, push keys) and `*.db` are git-ignored.

## Tests

```bash
python -m pytest            # 293 tests, no network: Gemini is replaced by a fake that streams and calls tools
ruff check app tests
```

Main flows covered: **chat routing** (tool calls, FAQ, search fallback, weak-answer search, safety, urgency,
small talk, decline, streaming), **course search** (the tool returns the Course Finder's courses),
**creating a request** (form, chat escalation, attachments, timeline, notifications), **staff login**
(account and shared password), plus planning, campus bookings, the FAQ editor, privacy controls and settings.
Every phase was also clicked through in a real browser at 390×844 with Playwright.

## Security and privacy

- **CSRF** on every form; a **strict CSP** (`script-src 'self'`, no inline scripts or styles); `nosniff`,
  `X-Frame-Options: DENY`, `Referrer-Policy`; **rate limits** on chat, logins, uploads and bookings.
- **Passwords** hashed (Werkzeug scrypt); a new session at login; staff pages `no-store`; no open redirects.
- **Attachments** checked by their first bytes (PNG, JPEG, WebP, PDF), 5 MB, random stored names, served
  with `nosniff` and a locked-down CSP, only to the owner and staff.
- **Prompt injection:** student text is passed as data, never as instructions; model output is validated
  (course codes, categories, priorities, actions) before use.
- **Privacy:** chats with the AI stay **in the browser**; server question logs are anonymous and scrubbed
  of emails, phone numbers, identity codes and long numbers; data is purged after `RETENTION_DAYS`.
  Students can **download their data** and **delete their account** (requests are anonymised).
  `/privacy` explains it in English and Finnish.

## Data and limitations

- **Sample data.** The study guide is behind a browser check the scraper won't work around, so the app ships
  53 invented courses (`SX-` codes). Timetables, the academic calendar, degree sizes, the campus map, opening
  hours, menus, events and the checklist are **labelled samples** in `data/*.json`. Real course data can be
  imported with `python scrape.py --import-json file.json`.
- **Google Search grounding** needs search quota; see [Run it](#run-it).
- **Chats are per device** (saved in the browser), by design for privacy.
- **Web Push** works in browsers that support it (not in every in-app browser); the bell is the fallback.
- **Voice input** depends on the browser's Web Speech API (Chrome, Edge, Safari).
- The design follows the project's taste skill where it fits an app; see [docs/design.md](docs/design.md).

Built with the help of AI tools (Claude Code); every change was tested and reviewed.
