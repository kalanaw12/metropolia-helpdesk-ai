# Tests and evaluation of the course finder

Moved from the README.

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
