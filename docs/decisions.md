# Decisions

Short notes on the main choices and why.

**Sample data instead of working around the bot check.** The study guide's robots.txt allows
crawling, but every page sits behind a JavaScript browser check, and later even the sitemap returned
403. Computing the check's cookie would be easy, but it would mean deliberately getting past a
measure meant to keep bots out. The scraper stops instead, and the app runs on invented sample
courses with `SX-` codes. The data is labelled on every page, in exports and in the API, and the
label survives imports and staff approvals.

**Extractive answers first, LLM optional.** The core promise is that every claim can be traced to a
source. Copying sentences from course text keeps that promise without any model that could make
things up, works offline and costs nothing. The LLM layer only rewords, and its output is thrown
away if it cites anything outside the retrieved courses.

**Hybrid search.** BM25 is precise for course names and technical words ("SQL", "Kubernetes"). The
multilingual embedding model finds paraphrases and lets Finnish questions match English text.
Neither is enough alone: in the evaluation, meaning-only search drops to 94 % top-3 hits and
keyword-only to 97 %; together they reach 100 %.

**Embedding sentences, not whole courses.** The model reads about 128 tokens, so long descriptions
would be cut. Sentence-level vectors keep everything searchable and tell the answer which sentence
matched. Sentences repeated across many courses ("Graded 0-5.") are dropped. With the course name in
front, their vectors were mostly the name and matched far too much.

**A readable confidence formula instead of a learned one.** Strength, margin and coverage are easy
to explain to staff and students ("Why this confidence?"). With 54 evaluation questions, a learned
model would overfit. Coverage is weighted by word rarity because plain word overlap let "quantum
computing" match a maths course through the word "computing".

**Rules for questions the data can never answer.** A question about the teacher of Machine Learning
matches the Machine Learning course strongly, so a score threshold alone would answer it, wrongly.
A short keyword list (teachers, exam dates, fees, rooms, applications, housing) refuses these up
front with a specific message.

**Threshold picked on half the questions.** The threshold was chosen on odd-numbered questions only,
in the middle of the best plateau, and reported on the other half. Choosing it on all questions
would have looked better and meant less.

**Staging data changes.** A scraper that writes straight to the live data can silently break answers
when a page changes. Every refresh started by staff becomes pending versions with a word-level diff,
and nothing reaches students until someone approves it. Command-line loads are trusted, because
whoever runs them is the person who would approve them.

**SQLite, one process, in-memory rate limits.** It is enough for a demo and a single server, and easy
to run. The database URL and the rate-limit storage are settings, so PostgreSQL and Redis can be
plugged in without code changes.

**No front-end framework.** Server-rendered Jinja pages work without JavaScript, load fast, and are
easier to make accessible. The only script copies the share link. That also makes a strict CSP
possible (`script-src 'self'`, no inline code anywhere).

**Dictionary-based translation instead of Babel.** About 150 interface strings in a Python dict with
both languages side by side, and a test that every string has both. It is simpler to review than
`.po` files for a project this size. Staff pages stay English to keep the scope sane.

**Anonymous by design.** No accounts. Chat memory lives in the signed session cookie, and logs never
see an IP address or session ID. Text is scrubbed of emails, phone numbers and ID numbers before it
is stored. Data is deleted after a set time. "Send to staff" tells the student plainly that nobody
can reply.
