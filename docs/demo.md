# 3-minute demo script (mobile)

**Before the demo**

```bash
python -m flask --app app db upgrade
python -m flask --app app init-data
python scripts/demo_data.py --reset      # realistic staff numbers
python wsgi.py                           # with GEMINI_API_KEY and ADMIN_PASSWORD in .env
```

Open the app in a phone-sized window (Chrome DevTools device mode, 390×844) or on a phone on the same
Wi-Fi. Use a private window, so the greeting shows. Open `/staff/login` in a second tab.

---

**0:00 – 0:20 · The problem**

> "Students don't know where to ask: passwords go to IT, transcripts to study affairs, exchange to the
> international office. Most questions are simple, but they still end up as tickets. This is a
> helpdesk that answers the simple ones straight away and hands the rest to staff without
> starting again."

**0:20 – 0:40 · Opening the app**

- The assistant pops up: *"Hi! I'm your AI assistant. Ask me anything about your studies."* After two
  seconds it flies into the round button in the corner.
- Point at the two options, and at the bottom bar: *"The staff option is always there."*
- Mention the yellow line: *"It's a demo on sample data, and it says so."*

**0:40 – 1:20 · An AI answer**

Tap the chat button. It opens full screen, like a messaging app. Ask: **I forgot my password, what do I do?**

- A short answer with a category and a confidence badge.
- Tap **This helped**. *"That counts as solved without a ticket on the staff page."*

**1:20 – 1:40 · Finnish**

Ask: **Miten haen vaihtoon ulkomaille?** (How do I apply for an exchange abroad?) It answers in
Finnish and files it under International Office.

**1:40 – 2:20 · Handing over to staff**

Ask something the FAQ can't settle: **My student card stopped opening the library door.**

- Tap **Send to staff instead**. The form opens with the category and the question already filled in.
- Add a name and a made-up email (`demo@student.example`), then send. The student gets a reference
  number.

*Without a key:* the chat says the AI isn't connected, shows the closest sample FAQ answer marked
"not the AI", and offers the same staff button. Nothing breaks.

**2:20 – 2:55 · The staff page**

Switch to the staff tab and open **Dashboard**:

- **Questions the AI answered without a ticket**, and how many were marked helpful.
- **Requests per category**, and where they came from (form or chat).
- Open **Review queue**: the request you just sent, with the AI's one-line summary. Mark it resolved.

**2:55 – 3:00 · Close**

> "Simple questions answered in seconds, a person one tap away, and staff can see what students
> actually need. It works without a key, falls back safely, and installs on the home screen."
