# 3-minute demo script

**Before the demo**

```bash
python -m flask --app app db upgrade
python scrape.py --sample
python scripts/demo_data.py --reset     # realistic dashboard numbers
ADMIN_PASSWORD=demo python wsgi.py       # Windows PowerShell: $env:ADMIN_PASSWORD="demo"; python wsgi.py
```

Open http://127.0.0.1:5000 in one tab and http://127.0.0.1:5000/admin/login in another. Use a
narrow-ish window so the text is readable on a shared screen.

---

**0:00 – 0:20 · The problem**

> "Metropolia's study guide is huge. Students, especially international ones, struggle to find which
> courses cover a topic and what they need first, and staff answer the same questions every day.
> This assistant answers from the course descriptions only, shows its sources, and says when it
> doesn't know."

Point at the yellow banner: *"The real site blocks scrapers, so this runs on clearly labelled
sample courses. I didn't work around the block."*

**0:20 – 0:55 · A good answer**

Ask: **Which courses teach machine learning?**

- Three courses, each with one sentence copied from its description and a source link.
- The green **High confidence** badge. Open **Why this confidence?** and show strength, margin and
  coverage.
- Ask the follow-up **and its prerequisites?** It knows "its" means Machine Learning and lists the
  prerequisite courses as links.

**0:55 – 1:20 · A Finnish question**

Click **Suomeksi**. Ask: **Mitä kursseja on tietoturvasta?** (What courses are there on cyber
security?)

- The interface is Finnish; the answer finds *Cyber Security Basics* from English text.
- Follow up with **entä esitiedot?** (and its prerequisites?).

Switch back with **In English**.

**1:20 – 1:45 · A refusal**

Ask: **Is there a course on blockchain?**

- "I'm not sure", with no guess and no invented course. A link to student services and **Send this
  question to staff**. Click it, and read out the message: anonymous, so staff can't reply.

Optionally ask **Who teaches the Machine Learning course?** It is refused because course
descriptions don't contain teachers, even though the course itself matches strongly.

**1:45 – 2:20 · The planner**

Open **Planner**. Type **web development, databases and security**, choose **Autumn**, open
"Courses I have already completed" and tick *Programming Basics with Python*. Click **Suggest
courses**.

- Four or five relevant courses and a credit total.
- Prerequisites marked **Done** (Python) and **Missing** (for example Computer Networks).
- Click **Save and share this plan**: a link with no login, plus **Download PDF**.

**2:20 – 2:55 · The staff dashboard**

Log in on the other tab and open the **Dashboard**.

- Question volume, refusal rate, average confidence, Finnish share and helpful votes.
- **Content gaps**: the most-refused questions, such as blockchain and medieval history. This is
  what the course information is missing.
- **Review queue**: the question sent a minute ago. Add a note and mark it resolved.
- If time allows, open **Data** and point out that changes wait for approval with a word-level diff.

**2:55 – 3:00 · Close**

> "Grounded answers, visible confidence, a clear refusal and a way to a human. It runs without any
> API key; an optional LLM can reword answers, but only if every course it cites was actually
> retrieved."
