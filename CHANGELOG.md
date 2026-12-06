# Changelog

## 1.1.0 - 2026-12-06: Helpdesk AI (mobile first)

- New home screen modelled on Metropolia's Student services page (structure only, no logo or images):
  "Ask the AI assistant" and "Send a request to staff". The staff option is anchored to the bottom of
  every screen.
- AI assistant greeting that pops up once per visit and flies into a round chat button; full-screen
  chat panel on phones; full-page chat without JavaScript.
- Gemini (google-genai, `gemini-2.5-flash`) with a 20-question sample FAQ in the system prompt and
  JSON output (category, confidence, summary), validated before use. No key or an API error never
  crashes: the closest sample FAQ entry, then the staff form.
- "This helped" and "Send to staff instead" under every answer; the form opens prefilled.
- Service request form (name, student email, category, message) stored in SQLite with the AI summary
  and the source (form, chat, refusal). Migration adds the fields.
- Staff area moved to `/staff` (`/admin` redirects): requests per category, requests by source, and
  questions the AI solved without a ticket.
- PWA: manifest, icons, small service worker. Viewport meta, 44 px targets, 16 px text, no sideways
  scrolling from 320 to 430 px (checked by `scripts/mobile_check.py`).
- Visual design from the taste skill (brand colours, dealt type Schibsted Grotesk, self-hosted).
  Finish gate ended `OPEN 41`; the open findings are landing-page rules that conflict with the brief
  (see README).
- Fixed: `.env` values were read after the settings were built, so `.env` was ignored.
- FAISS falls back to an exact numpy search when its library cannot load.
- Accessibility: 0 axe violations on 25 page states.
- Default model changed to `gemini-3.5-flash`: Google no longer serves `gemini-2.5-flash` to new API keys.

## 1.0.0 - 2026-12-04

Built in nine steps; each step was committed when its tests and the evaluation passed.

### Step 9: delivery
- Dockerfile (CPU-only PyTorch, model downloaded at build time), docker-compose, `.dockerignore`.
- GitHub Actions: ruff, pytest with coverage, and the evaluation with a minimum top-3 hit rate.
- README rewritten, with screenshots; `docs/architecture.md`, `docs/decisions.md`, `docs/demo.md`.
- `scripts/demo_data.py` for realistic dashboard data, `scripts/screenshots.py`, `init-data` command.
- Fixed the page heading sitting against the banner (CSS specificity).

### Step 8: API, languages, accessibility, security
- JSON API under `/api/v1` (ask, courses, course, plan, health) with OpenAPI docs.
- English and Finnish interface; the choice is remembered in a cookie.
- axe-core check on 18 page states: fixed a landmark and a label-in-name issue, and table reflow
  at 320 px. 0 violations.
- Strict CSP with no inline code, security headers, rate limits, JSON errors for the API, privacy
  page, data retention with a daily clean-up.
- The compare page no longer answers HTTP 400 for zero or one selected course.

### Step 7: optional LLM layer
- Anthropic (default `claude-opus-5-5`) or Gemini, only when an API key is set.
- The model sees only retrieved course text, wrapped as data; tag-like text is removed.
- The answer is discarded if it cites no course, or any course outside the retrieved set.

### Step 6: versioned data
- Course history (`course_version`) and refresh runs (`scrape_run`); a migration backfills the
  first versions.
- Staff can re-scrape (in the background), re-check the sample file or import JSON. Changes wait for
  approval with a word-level diff.
- Files marked `"sample": true` keep the sample label after approval.

### Step 5: feedback and staff tools
- Thumbs up or down and comments; send-to-staff from refusals.
- Anonymous question log with personal data scrubbed.
- Staff login (hashed password from the environment), dashboard, review queue and CSV export.
- CSRF protection on all forms.

### Step 4: study planner
- Suggests 4 to 6 courses for a term and checks prerequisites against completed courses.
- Shareable saved plans; PDF and plain text export.

### Step 3: chat, filters, course pages, compare
- Memory of the last five turns for follow-up questions.
- Filters, course list, "courses that build on this", comparing 2 to 3 courses.

### Step 2: evaluation
- 54 hand-written questions and `eval.py`; threshold and weight tuned on a split.
- Refusal for questions about things the data never contains.

### Step 1: core
- Hybrid BM25 and embedding search, confidence score, refusal, simple UI, polite scraper with a
  labelled sample-data fallback, tests.
