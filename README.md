# Helpdesk AI

## Demo video 

https://github.com/user-attachments/assets/68e51385-cfdd-4813-9d06-16c146de0c1f



A mobile-first helpdesk for Metropolia students: an AI assistant answers study questions in seconds, and a person is one tap away when it can't.

![Eight screens of the app](screenshots/overview.png)

![Demo: the assistant pops up, a student asks about IT courses, gets course cards and sends the chat to staff](screenshots/demo.gif)

> A student project, **not an official Metropolia service**. Courses, timetables, campus data and the FAQ are labelled sample data.

## The problem

Students often don't know who to ask. IT, study affairs, the library, the international office and wellbeing services all have their own channels. So simple questions ("How do I reset my password?", "Which IT courses can I take?") become tickets, and the student waits days for an email reply, while staff answer the same questions again and again.

## The solution

1. **Ask the AI first.** The assistant answers at once, in English or Finnish, from the app's own data.
2. **A person in one tap.** If the AI can't help, or the question needs a person, the student sends the chat to staff. The AI drafts the request (summary, category, priority) and the chat goes with it. The student follows the reply in My requests and gets a notification.
3. **Plan and get around.** Course planning, campus services and bookings are in the same app.
4. **Staff work faster.** A filtered ticket queue, AI-suggested replies, analytics, and an FAQ that grows from the questions the AI couldn't answer.

### How the AI decides what to answer

The assistant (Google Gemini) works through the sources in this order:

1. **Course Finder data.** For any course question, Gemini calls a `search_courses` tool. It runs the same search over the same data as the Course Finder page, so answers name real courses and show them as cards.
2. **The FAQ.** Common helpdesk questions are answered from the FAQ that staff keep up to date.
3. **Google Search.** If the app's data has no answer but the question is about studies, Metropolia or student life in Finland, a second request uses Google Search grounding (Metropolia's own sites first) and shows the sources as chips.
4. **Staff.** Grades, personal records and wellbeing go to a person. Deadline and stress words raise the priority. Crisis messages never go to the AI: help contacts appear at once.

The student can always choose a person instead: "Send to staff" is under every answer. Each answer says whether the AI is sure, and the app says plainly that AI can be wrong. Questions that have nothing to do with studies are politely declined.

## Features

**AI assistant**
- Answers from the Course Finder data, the FAQ and Google Search, with course cards, source chips and a Sure / Not sure label
- Streamed replies; follow-up questions work because the whole conversation is sent each time
- Suggestion chips, voice input, read aloud, attach a screenshot or PDF, Explain simpler, Translate, copy and share
- Urgent detection, a wellbeing safety path, saved chats, a star rating once at the end of a chat

**Requests to staff**
- The AI drafts the request; the chat transcript is attached; a ticket number confirms it
- My requests with Sent / In progress / Solved, a timeline, replies, attachments (images and PDF)
- Notifications (bell, in-app, Web Push), rating the staff answer, similar solved questions before sending

**Courses and planning**
- Course Finder, course pages, compare up to three courses, course reviews, saved courses
- My plan: recommendations, prerequisite checker, credit tracker, weekly timetable, clash checker, deadlines, calendar export (.ics)
- Build my semester: the AI proposes a plan from the course data, and the student picks what to keep

**Campus**
- Campus map, study room booking, appointments with study affairs or a counsellor, opening hours with Open now, lunch menus, events, library search, a new student checklist

**Staff side**
- Dashboard with charts: top questions, busiest categories, AI solve rate, response time, ratings
- Ticket queue with filters and search, assign tickets, AI-suggested replies, FAQ editor, "Questions the AI couldn't answer", CSV reports, course data review

**Design and accessibility**
- English and Finnish, mobile first, bottom navigation, a full-screen 5-slide onboarding on first login (swipe, skip, back)
- Dark mode, bigger text, high contrast, keyboard focus styles, 44 px tap targets, reduced motion respected
- Installable PWA with an offline page

## Tech stack

- **Python 3.13, Flask 3** with blueprints (chat, requests, accounts, planning, campus, staff, API)
- **SQLAlchemy and Alembic** on SQLite (PostgreSQL works through `DATABASE_URL`)
- **Google Gemini** (`google-genai`): function calling, Google Search grounding, streaming, image and PDF input
- **Hybrid course search:** BM25 plus a multilingual sentence-transformers model, so Finnish questions find English course text
- **Jinja templates** with one small JavaScript file, Chart.js for staff charts, a service worker with Web Push
- **Security:** CSRF tokens, a strict Content-Security-Policy, rate limits, hashed passwords, uploads checked by content
- **pytest** (300 tests, no network: Gemini is replaced by a fake), **ruff**, **Playwright** for screenshots, **Docker**, **Render**

Code map: routes live in `app/chat`, `app/requests`, `app/accounts`, `app/planning`, `app/campus`, `app/admin` and `app/public`; the logic lives in `app/services/` (`assistant.py` decides how to answer). More in [docs/architecture.md](docs/architecture.md).

## Run it locally

You need Python 3.11 or newer. The first start downloads the embedding model (about 470 MB).

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate     macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
```

Open `.env` and set your Gemini key (get one at <https://aistudio.google.com/apikey>) and a secret key:

```
GEMINI_API_KEY=your-key
SECRET_KEY=any-long-random-string
```

Then create the database and start the app:

```bash
python -m flask --app app db upgrade
python -m flask --app app init-data     # sample courses
python -m flask --app app seed-demo     # optional: demo requests, plan, bookings and dashboard data
python wsgi.py                          # http://127.0.0.1:5000
```

Without a Gemini key the app still runs and answers from the FAQ and the course search. Google Search grounding needs a Gemini plan with search quota; without it, those answers link to the official student guide instead.

### Demo accounts

| Role | Email | Password |
|---|---|---|
| Student (ICT, year 2) | `student@demo` | `demo123` |
| Student (Business, year 1) | `student2@demo` | `demo123` |
| Staff | `staff@demo` | `demo123` |
| Staff | `staff2@demo` | `demo123` |

They are created automatically while `DEMO_ACCOUNTS=1` (the default). Staff log in at `/staff/login`. Set `DEMO_ACCOUNTS=0` for anything real.

### Tests

```bash
python -m pytest
ruff check app tests
```

The tests need no network or API key. They cover how the chat routes a question (course tool, FAQ, search, staff, safety), the course search, creating and following a request, staff login, planning, campus bookings, the walkthrough and the privacy controls.

### Screenshots

```bash
pip install -r requirements-dev.txt            # includes Playwright; Pillow comes with the app
python scripts/take_screenshots.py --browser msedge     # or: python -m playwright install chromium, then omit --browser
```

The script starts its own copy of the app with a fresh demo database, opens every page at 390x844, and writes `screenshots/`, `overview.png`, `demo.gif` and the walkthrough images. The chat screens use the real Gemini model.

## Deploy on Render

The repository has a Render blueprint, [`render.yaml`](render.yaml) (a [`Procfile`](Procfile) and a [`Dockerfile`](Dockerfile) too).

1. Push the repository to GitHub.
2. In Render, choose **New > Blueprint** and pick the repository.
3. When Render asks for the secret values, paste your `GEMINI_API_KEY`. `SECRET_KEY` is generated for you. The key is stored by Render and never committed.
4. Deploy. The start command runs the migrations, loads the sample data and demo content, and starts gunicorn. The health check is `/api/v1/health`.

The embedding model needs about 1 GB of RAM (the blueprint uses the Standard plan; on a smaller one set `EMBEDDINGS_BACKEND=none`). A 1 GB disk keeps the SQLite database and uploads between deploys.

## Privacy and limitations

- **Not an official Metropolia service.** It is a student project; check anything important with Metropolia's student services.
- **Sample data.** The 53 courses are invented (codes start with `SX-`). Timetables, the academic calendar, the campus map, opening hours, menus, events and the FAQ are labelled samples in `data/`.
- **AI can be wrong.** Every answer shows whether the assistant is sure, and a person is always one tap away.
- **Chats stay on the device.** Chats with the AI are kept in the browser. The server keeps only anonymous question logs, with emails, phone numbers and ID numbers removed, and deletes them after 180 days.
- **Your data.** Logged-in students can download all their data as JSON, delete their chats and delete their account.
- **Browser features.** Voice input and Web Push depend on the browser; the in-app bell always works.

## Screenshots

All screens at 390x844 (phone size), taken by `scripts/take_screenshots.py`.

**Getting started**

| # | Screen | What it shows |
|---|---|---|
| 1 | [popup](screenshots/01-popup.png) | The assistant greets you when the app opens, then docks to the corner |
| 2 | [home](screenshots/02-home.png) | Home: ask the AI or send a request to staff |
| 3 | [menu](screenshots/03-menu.png) | The menu, opened from More in the bottom bar |
| 4 | [login](screenshots/04-login.png) | Log in (demo accounts are listed under the form) |

**AI assistant**

| # | Screen | What it shows |
|---|---|---|
| 5 | [chat suggestions](screenshots/05-chat-suggestions.png) | The chat opens with suggestion chips |
| 6 | [chat answer](screenshots/06-chat-answer.png) | A streamed answer from the course data |
| 7 | [chat course cards](screenshots/07-chat-course-cards.png) | Course cards and "See all in Course Finder" |
| 8 | [chat sources](screenshots/08-chat-sources.png) | A web answer with source chips (the official page when Google Search is not available), Sure / Not sure |
| 9 | [chat urgent](screenshots/09-chat-urgent.png) | Deadline or stress words: priority goes up and a person is offered at once |
| 10 | [chat staff draft](screenshots/10-chat-staff-draft.png) | The AI drafts the staff request: summary, category, priority |
| 11 | [chat ticket](screenshots/11-chat-ticket.png) | The request is sent: ticket number and a link to follow it |
| 12 | [chat safety](screenshots/12-chat-safety.png) | Crisis words: help contacts at once; the AI does not handle it alone |
| 13 | [chat saved](screenshots/13-chat-saved.png) | Saved chats on this device, to continue later |
| 14 | [chat rating](screenshots/14-chat-rating.png) | Closing the chat asks for stars once, after a real answer |

**Requests to staff**

| # | Screen | What it shows |
|---|---|---|
| 15 | [request form](screenshots/15-request-form.png) | Request form with similar solved questions ("Did one of these help?") |
| 16 | [request sent](screenshots/16-request-sent.png) | Confirmation with the ticket number |
| 17 | [my requests](screenshots/17-my-requests.png) | My requests: Sent, In progress, Solved |
| 18 | [ticket in progress](screenshots/18-ticket-in-progress.png) | Ticket timeline: the question and the staff reply |
| 19 | [ticket solved](screenshots/19-ticket-solved.png) | A solved ticket with the student's rating of the staff answer |
| 20 | [notifications](screenshots/20-notifications.png) | Notifications: staff replies, status changes, deadlines |

**Courses and planning**

| # | Screen | What it shows |
|---|---|---|
| 21 | [course finder](screenshots/21-course-finder.png) | Course Finder: answers quoted from the course descriptions |
| 22 | [courses](screenshots/22-courses.png) | All courses, filtered by programme, language, term and credits |
| 23 | [course](screenshots/23-course.png) | A course: save it, add it to the plan, check your prerequisites |
| 24 | [course reviews](screenshots/24-course-reviews.png) | Course reviews and star ratings from students |
| 25 | [compare](screenshots/25-compare.png) | Compare up to three courses side by side |
| 26 | [planner](screenshots/26-planner.png) | My plan: credits toward graduation and the term's courses |
| 27 | [planner timetable](screenshots/27-planner-timetable.png) | Weekly timetable from the planned courses |
| 28 | [planner deadlines](screenshots/28-planner-deadlines.png) | Deadlines from the academic calendar |
| 29 | [planner build](screenshots/29-planner-build.png) | Build my semester: the AI proposes courses, you choose what to keep |
| 30 | [planner suggestions](screenshots/30-planner-suggestions.png) | Course suggestions from your interests |
| 31 | [saved plan](screenshots/31-saved-plan.png) | A saved plan with a private link to share |
| 32 | [saved courses](screenshots/32-saved-courses.png) | Saved (favourite) courses |

**Find answers and campus**

| # | Screen | What it shows |
|---|---|---|
| 33 | [find answers](screenshots/33-find-answers.png) | Find answers: the FAQ by topic |
| 34 | [campus](screenshots/34-campus.png) | Campus and services |
| 35 | [campus map](screenshots/35-campus-map.png) | Campus map: tap a place to see what it is and when it is open |
| 36 | [room booking](screenshots/36-room-booking.png) | Book a study room in one-hour slots |
| 37 | [appointments](screenshots/37-appointments.png) | Book an appointment with study affairs or a counsellor |
| 38 | [my bookings](screenshots/38-my-bookings.png) | My bookings |
| 39 | [opening hours](screenshots/39-opening-hours.png) | Opening hours with Open now / Closed |
| 40 | [lunch](screenshots/40-lunch.png) | Lunch menu with diets |
| 41 | [events](screenshots/41-events.png) | Events and announcements |
| 42 | [checklist](screenshots/42-checklist.png) | New student checklist, saved per student |

**Account, settings and pages**

| # | Screen | What it shows |
|---|---|---|
| 43 | [profile](screenshots/43-profile.png) | Profile: programme, year and interests |
| 44 | [privacy controls](screenshots/44-privacy-controls.png) | Your data: download it, delete your chats or your account |
| 45 | [settings](screenshots/45-settings.png) | Settings: theme, bigger text, high contrast, notifications |
| 46 | [more](screenshots/46-more.png) | More |
| 47 | [chat page](screenshots/47-chat-page.png) | The full-page chat, which works without JavaScript |
| 48 | [privacy](screenshots/48-privacy.png) | Privacy: what is stored and for how long |
| 49 | [how it works](screenshots/49-how-it-works.png) | How it works, with "Show walkthrough again" |
| 50 | [about](screenshots/50-about.png) | About this demo: the problem, the solution and how the AI decides |
| 51 | [offline](screenshots/51-offline.png) | The offline page of the installable app |

**Finnish**

| # | Screen | What it shows |
|---|---|---|
| 52 | [fi home](screenshots/52-fi-home.png) | Suomeksi: etusivu (the Finnish interface) |
| 53 | [fi chat](screenshots/53-fi-chat.png) | Suomeksi: the assistant answers in Finnish |
| 54 | [fi course finder](screenshots/54-fi-course-finder.png) | Suomeksi: kurssihaku |
| 55 | [fi compare](screenshots/55-fi-compare.png) | Suomeksi: vertailu |
| 56 | [fi planner](screenshots/56-fi-planner.png) | Suomeksi: oma suunnitelma |
| 57 | [fi deadlines](screenshots/57-fi-deadlines.png) | Suomeksi: määräajat |
| 58 | [fi request form](screenshots/58-fi-request-form.png) | Suomeksi: pyyntö henkilökunnalle |
| 59 | [fi my requests](screenshots/59-fi-my-requests.png) | Suomeksi: omat pyynnöt |
| 60 | [fi campus](screenshots/60-fi-campus.png) | Suomeksi: kampus |

**Dark mode**

| # | Screen | What it shows |
|---|---|---|
| 61 | [dark home](screenshots/61-dark-home.png) | Dark mode (follows the device unless you choose) |
| 62 | [dark chat](screenshots/62-dark-chat.png) | Dark mode: the chat |
| 63 | [dark my requests](screenshots/63-dark-my-requests.png) | Dark mode: My requests |
| 64 | [dark planner](screenshots/64-dark-planner.png) | Dark mode: My plan |
| 65 | [dark campus map](screenshots/65-dark-campus-map.png) | Dark mode: campus map |

**Staff side**

| # | Screen | What it shows |
|---|---|---|
| 66 | [staff login](screenshots/66-staff-login.png) | Staff login (staff account or the shared staff password) |
| 67 | [staff dashboard](screenshots/67-staff-dashboard.png) | Staff dashboard: AI solve rate, response time, ratings |
| 68 | [staff charts](screenshots/68-staff-charts.png) | Charts: questions and tickets per day, busiest categories |
| 69 | [staff top questions](screenshots/69-staff-top-questions.png) | Top questions in the chat |
| 70 | [staff queue](screenshots/70-staff-queue.png) | Ticket queue: filters, search, high priority first |
| 71 | [staff ticket](screenshots/71-staff-ticket.png) | A ticket: AI summary, chat transcript, assign |
| 72 | [staff ai reply](screenshots/72-staff-ai-reply.png) | An AI-suggested reply that staff edit before sending |
| 73 | [staff unanswered](screenshots/73-staff-unanswered.png) | Questions the AI couldn't answer, with Add to FAQ |
| 74 | [staff faq](screenshots/74-staff-faq.png) | FAQ editor |
| 75 | [staff faq edit](screenshots/75-staff-faq-edit.png) | Add an FAQ entry (prefilled from an unanswered question) |
| 76 | [staff data](screenshots/76-staff-data.png) | Course data: sources, refresh and history |
| 77 | [staff data pending](screenshots/77-staff-data-pending.png) | A staged course-data update waiting for review |
| 78 | [staff data change](screenshots/78-staff-data-change.png) | Review one change: the diff, then approve or reject |
| 79 | [staff course history](screenshots/79-staff-course-history.png) | One course's version history |
| 80 | [dark staff queue](screenshots/80-dark-staff-queue.png) | Dark mode: the staff ticket queue |

**Walkthrough**

| # | Screen | What it shows |
|---|---|---|
| 81 | [walkthrough 1](screenshots/81-walkthrough-1.png) | Walkthrough, screen 1 of 5 |
| 82 | [walkthrough 2](screenshots/82-walkthrough-2.png) | Walkthrough, screen 2 of 5 |
| 83 | [walkthrough 3](screenshots/83-walkthrough-3.png) | Walkthrough, screen 3 of 5 |
| 84 | [walkthrough 4](screenshots/84-walkthrough-4.png) | Walkthrough, screen 4 of 5 |
| 85 | [walkthrough 5](screenshots/85-walkthrough-5.png) | Walkthrough, screen 5 of 5 |
| 86 | [fi walkthrough 1](screenshots/86-fi-walkthrough-1.png) | Esittely, screen 1 of 5 |
| 87 | [fi walkthrough 2](screenshots/87-fi-walkthrough-2.png) | Esittely, screen 2 of 5 |
| 88 | [fi walkthrough 3](screenshots/88-fi-walkthrough-3.png) | Esittely, screen 3 of 5 |
| 89 | [fi walkthrough 4](screenshots/89-fi-walkthrough-4.png) | Esittely, screen 4 of 5 |
| 90 | [fi walkthrough 5](screenshots/90-fi-walkthrough-5.png) | Esittely, screen 5 of 5 |
