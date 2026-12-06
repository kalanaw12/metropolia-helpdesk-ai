# Architecture

## Modules (v2)

```mermaid
flowchart TB
    subgraph Browser["Browser (PWA)"]
        UI[Jinja pages + app.js<br/>chat panel, bottom nav]
        SW[service worker<br/>offline page, Web Push]
        LS[(localStorage<br/>saved chats)]
    end
    subgraph Flask["Flask app: blueprints"]
        CHAT[chat]:::bp
        REQ[requests]:::bp
        ACC[accounts]:::bp
        PLAN[planning]:::bp
        CAMP[campus]:::bp
        ADMIN[admin /staff]:::bp
        PUB[public]:::bp
        API[api]:::bp
    end
    subgraph Services["services/ (no routes)"]
        ASSIST[assistant.py<br/>tool → FAQ → search → staff]
        HELP[helpdesk.py<br/>Gemini wrapper, FAQ, drafts]
        SEARCH[search.py<br/>BM25 + embeddings]
        TICK[tickets.py · push.py]
        MYP[my_plan.py · campus.py]
    end
    GEM[(Google Gemini<br/>function calling,<br/>Search grounding)]
    DB[(SQLite / PostgreSQL)]
    UI -->|NDJSON stream| CHAT --> ASSIST --> HELP --> GEM
    ASSIST -->|search_courses| SEARCH
    REQ --> TICK -->|push| SW
    PLAN --> MYP
    CAMP --> MYP
    ADMIN --> HELP
    Services --> DB
    classDef bp fill:#ffe6d9,stroke:#ff5000
```

- **Blueprints only route and validate**; the logic is in `services/`, which has no Flask routes and is tested directly.
- **The chat streams** newline-delimited JSON events (`delta`, `status`, `courses`, `sources`, `done`) so the page
  can show text as Gemini writes it. `chat/routes.py` adds logging and the staff link to the final event.
- **One search for everyone:** the Course Finder page, the planner and the chat's `search_courses` tool all use
  `services/search.py` over the same `course` table.
- **The FAQ** starts as `data/faq.json`; the first staff edit copies it into the `faq_entry` table, and a
  version number in `meta` tells every worker to reload it and its search index.

## Course data flow (v1)


```mermaid
flowchart LR
    subgraph Sources
        SG[opinto-opas.metropolia.fi<br/>robots.txt, 10 s delay<br/>currently blocked]
        SF[data/sample_courses.json<br/>labelled sample data]
        IMP[JSON import<br/>official export]
    end

    SG -->|scraper.py| ST
    SF --> ST
    IMP --> ST
    ST{{Trusted CLI load<br/>or staged refresh}} -->|approved versions| DB[(SQLite<br/>course, course_version,<br/>scrape_run)]
    ST -->|pending versions| REV[Staff review<br/>diff, approve / reject]
    REV -->|approve| DB

    DB --> IDX[Search index<br/>BM25 over courses<br/>+ FAISS over sentence embeddings]
    EMB[(Embedding cache<br/>instance/embeddings)] <--> IDX

    U[Student<br/>web page or /api/v1] -->|question| ANS
    ANS[Answer service] -->|query| IDX
    IDX -->|ranked courses + matching sentences| ANS
    ANS -->|confidence below 0.40| REF[Refusal<br/>contact link, send to staff]
    ANS -->|confidence ok| EXT[Extractive answer<br/>sentences + sources]
    EXT -.->|only if an API key is set| LLM[LLM wording<br/>retrieved text only]
    LLM -.->|citation check fails| EXT
    LLM -.->|all cited codes retrieved| OUT[Answer shown]
    EXT --> OUT
    REF --> OUT

    ANS -->|scrubbed, anonymous| LOG[(question_log,<br/>feedback, staff_request)]
    LOG --> DASH[Staff dashboard,<br/>review queue, CSV]
```

## Parts

| Part | Where | What it does |
|---|---|---|
| App factory | `app/__init__.py` | Builds the Flask app, registers blueprints, extensions and CLI commands. |
| Blueprints | `app/public`, `app/admin`, `app/api` | Student pages, staff pages, JSON API (flask-smorest with OpenAPI). |
| Models | `app/models.py` | SQLAlchemy models. Schema changes are Alembic migrations in `migrations/`. |
| Search | `app/services/search.py` | `HybridSearch`: BM25 + FAISS, filters, word coverage. Built from plain dicts, so it is testable without a database. |
| Engine | `app/services/engine.py` | Keeps one index per process and rebuilds it when `data_version` changes (after any approved data change). |
| Answers | `app/services/answer.py` | Confidence, refusal rules, follow-ups and the extractive answer. |
| LLM layer | `app/services/llm.py` | Optional writer interface (Anthropic or Gemini), prompt building and the citation check. |
| Planner | `app/services/planner.py` | Course suggestions, prerequisite checks, saved plans; exports in `plan_export.py`. |
| Data | `scraper.py`, `data_loader.py`, `refresh.py`, `diff.py` | Polite scraping, versioned loading, staged refreshes and diffs. |
| Privacy | `privacy.py`, `question_log.py`, `retention.py` | Scrubbing personal data, anonymous logging, deleting old data. |
| Cross-cutting | `security.py`, `logging_setup.py`, `i18n.py` | Headers, rate limits, error pages; JSON logs with request IDs; English and Finnish text. |

## Request life cycle (asking a question)

1. `logging_setup` gives the request an ID (or reuses a sane incoming `X-Request-ID`).
2. CSRF is checked for the form; the rate limiter counts the request in memory.
3. `answer_question()` runs the "not in the data" and course-code rules, then searches,
   computes confidence and either refuses or builds the extractive answer.
4. If a writer is configured and the answer was not refused, `reword()` asks the model and checks
   its citations.
5. The turn is added to the session (last five) and written to `question_log` after scrubbing.
6. The page is rendered with the language from the `lang` cookie or the browser. Security headers
   are added on the way out, and one JSON log line records method, path, status and time.

## Performance

- The model is loaded and the index built once, at startup (`wsgi.py`).
- Sentence embeddings are cached on disk, keyed by a hash of the model name and all sentences, so
  restarts do not recompute them.
- A question needs one small embedding (about 10–20 ms on a CPU) plus BM25 and a FAISS search.
- In Docker, one gunicorn worker with several threads keeps a single copy of the model in memory.
