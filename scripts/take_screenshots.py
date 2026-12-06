"""Screenshots of every screen of Helpdesk AI, plus overview.png, demo.gif and the walkthrough images.

    pip install playwright pillow          (and once: python -m playwright install chromium, or use --browser msedge)
    python scripts/take_screenshots.py     # about 5 minutes; needs GEMINI_API_KEY in .env for the chat screens

What it does:
1. Makes a fresh database in a temporary folder, loads the sample courses and the demo content
   (`flask seed-demo`: requests in every status, a plan, bookings, notifications, chat activity).
2. Starts the app on its own port with that database (your instance/app.db is not touched).
3. Walks every screen at 390x844, device scale factor 2: guest, student (student@demo), Finnish, dark mode,
   staff (staff@demo) and the first-login walkthrough. It waits for fonts, network and animations before
   each shot. Chats are real: the answers come from Gemini, so they differ a little between runs.
4. Writes screenshots/NN-name.png, screenshots/captions.json, screenshots/overview.png (8 screens),
   screenshots/demo.gif (popup -> ask about courses -> course cards -> send to staff) and the walkthrough
   images in app/static/onboarding/<lang>/<n>.webp.
5. Prints every page route it did not open, so nothing is missed by accident.

Options: --out DIR, --port N, --browser chromium|msedge|chrome, --skip-gif, --keep (keep the temp folder).
"""

import argparse
import io
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
W, H, SCALE = 390, 844, 2
# Routes that are not screens: files, JSON, redirects, the service worker.
NOT_SCREENS = {
    "accounts.download_data", "planning.calendar_ics", "admin.export_csv", "admin.export_analytics",
    "admin.export_tickets", "public.manifest", "public.service_worker", "requests.notification_count",
    "requests.push_key", "requests.similar", "public.set_language", "campus.library", "public.old_admin",
    "requests.attachment", "requests.open_notification", "public.plan_txt", "public.plan_pdf_view",
}


class Shooter:
    def __init__(self, out, base):
        self.out, self.base = Path(out), base
        self.n = 0
        self.captions = []
        self.files = {}
        self.endpoints = set()
        self.problems = []

    def settle(self, pg, extra=350):
        """Fonts loaded, nothing loading, finite animations finished."""
        try:
            pg.wait_for_load_state("networkidle", timeout=8000)
        except Exception:  # a streamed chat or polling keeps the network busy: fine
            pass
        pg.evaluate("""async () => {
            await document.fonts.ready;
            const busy = () => document.getAnimations().some(a => {
                const t = a.effect && a.effect.getComputedTiming ? a.effect.getComputedTiming() : {};
                return a.playState === 'running' && t.iterations !== Infinity;
            });
            for (let i = 0; i < 40 && busy(); i++) await new Promise(r => setTimeout(r, 100));
        }""")
        pg.wait_for_timeout(extra)

    def shot(self, pg, key, caption, endpoint=None, full=False):
        self.settle(pg)
        self.n += 1
        name = f"{self.n:02d}-{key}.png"
        pg.screenshot(path=str(self.out / name), full_page=full)
        self.captions.append({"file": name, "caption": caption})
        self.files[key] = self.out / name
        if endpoint:
            self.endpoints.add(endpoint)
        print(f"  {name:38s} {caption}")
        overflow = pg.evaluate("document.documentElement.scrollWidth > window.innerWidth + 1")
        if overflow:
            self.problems.append(f"{name}: page scrolls sideways")
        return name

    def go(self, pg, path, endpoint=None):
        r = pg.goto(self.base + path)
        if r is not None and r.status >= 400:
            self.problems.append(f"{path}: HTTP {r.status}")
        if endpoint:
            self.endpoints.add(endpoint)
        self.settle(pg, 200)


# --- app and data ----------------------------------------------------------------

def free_port(preferred):
    with socket.socket() as s:
        if s.connect_ex(("127.0.0.1", preferred)) != 0:
            return preferred
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start_app(tmp, port):
    env = dict(os.environ)
    env.update({
        "DATABASE_URL": "sqlite:///" + str(Path(tmp) / "screens.db").replace("\\", "/"),
        "UPLOAD_DIR": str(Path(tmp) / "uploads"), "DEMO_ACCOUNTS": "1", "RATELIMIT_ENABLED": "0",
        "PORT": str(port), "PYTHONIOENCODING": "utf-8", "PUSH_DISABLED": "1",
    })
    flask = [sys.executable, "-m", "flask", "--app", "app"]
    for cmd in (["db", "upgrade"], ["init-data"], ["seed-demo"]):
        subprocess.run(flask + cmd, cwd=ROOT, env=env, check=True, capture_output=True)
    log = open(Path(tmp) / "server.log", "w", encoding="utf-8")
    proc = subprocess.Popen([sys.executable, "wsgi.py"], cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
    base = f"http://127.0.0.1:{port}"
    for _ in range(180):
        try:
            if urllib.request.urlopen(base + "/api/v1/health", timeout=2).status == 200:
                return proc, base
        except Exception:
            time.sleep(1)
    proc.kill()
    raise SystemExit("The app did not start; see " + str(Path(tmp) / "server.log"))


# --- browser helpers -------------------------------------------------------------

def new_context(browser, quiet=True, lang=None, dark=False):
    ctx = browser.new_context(viewport={"width": W, "height": H}, device_scale_factor=SCALE, is_mobile=True,
                              has_touch=True, color_scheme="light", locale="en-GB")
    if quiet:  # no greeting popup unless a shot wants it
        ctx.add_init_script("try { sessionStorage.setItem('hd-greeted', '1'); } catch (e) {}")
    cookies = []
    if lang:
        cookies.append({"name": "lang", "value": lang, "url": "http://127.0.0.1"})
    if dark:
        cookies.append({"name": "prefs", "value": "theme-dark.text-normal.contrast-normal", "url": "http://127.0.0.1"})
    if cookies:
        ctx.add_cookies(cookies)
    return ctx


def login(s, pg, email, staff=False):
    s.go(pg, "/staff/login" if staff else "/login")
    pg.fill("#email" if staff else "#l-email", email)
    pg.fill("#password" if staff else "#l-password", "demo123")
    pg.click("form.stack-form button[type=submit]")
    pg.wait_for_load_state()
    skip_walkthrough(pg)


def skip_walkthrough(pg):
    if pg.evaluate("!!(document.getElementById('walkthrough') && document.getElementById('walkthrough').open)"):
        pg.click("[data-wt-skip]")
        pg.wait_for_timeout(500)


def open_chat(s, pg):
    pg.click("#chat-fab")
    pg.wait_for_timeout(450)


# The app's own "the AI did not answer" texts (English and Finnish).
AI_DOWN = ("didn't answer just now", "isn't working right now", "ei vastannut juuri nyt", "ei toimi juuri nyt")


def ask(s, pg, question, wait=90, retry=2):
    """Send a chat message and wait until the reply has finished streaming."""
    pg.fill("#chat-input", question)
    pg.keyboard.press("Enter")
    pg.wait_for_timeout(600)
    t0 = time.time()
    while time.time() - t0 < wait:
        busy = pg.evaluate("!!document.querySelector('.msg--typing') || "
                           "document.querySelector('#chat-form button[type=submit]').disabled")
        if not busy:
            break
        pg.wait_for_timeout(250)
    pg.wait_for_timeout(500)
    answer = pg.locator("li.msg--bot").last.inner_text()
    if retry and any(f in answer for f in AI_DOWN):  # a passing Gemini hiccup: wait and ask again
        print("    (the AI did not answer; asking again)")
        pg.wait_for_timeout(4000)
        return ask(s, pg, question, wait, retry=retry - 1)
    return answer


def to_top(pg, selector):
    """Scroll so the section starts at the top of the screen (under the sticky header)."""
    loc = pg.locator(selector).first
    if loc.count():
        loc.evaluate("e => e.scrollIntoView({block: 'start'})")
        pg.wait_for_timeout(300)


def scroll_chat_to(pg, selector):
    loc = pg.locator(selector)
    if loc.count():
        loc.last.scroll_into_view_if_needed()
        pg.wait_for_timeout(250)
        return True
    return False


# --- the walk ----------------------------------------------------------------------

def guest(s, browser):
    print("guest")
    ctx = new_context(browser, quiet=False)
    pg = ctx.new_page()
    s.go(pg, "/", "public.home")
    pg.wait_for_timeout(900)
    s.shot(pg, "popup", "The assistant greets you when the app opens, then docks to the corner", "public.home")
    pg.mouse.click(5, 300)
    pg.wait_for_timeout(1200)
    s.shot(pg, "home", "Home: ask the AI or send a request to staff")
    pg.click(".bottom-nav a[data-open-menu]")
    s.shot(pg, "menu", "The menu, opened from More in the bottom bar")
    s.go(pg, "/login", "accounts.login")
    s.shot(pg, "login", "Log in (demo accounts are listed under the form)", "accounts.login")
    ctx.close()


def student(s, browser):
    print("student")
    ctx = new_context(browser)
    pg = ctx.new_page()
    login(s, pg, "student@demo")
    s.go(pg, "/")
    open_chat(s, pg)
    s.shot(pg, "chat-suggestions", "The chat opens with suggestion chips", "chat.page")
    answer = ask(s, pg, "What IT courses can I take?")
    if not pg.locator("li.msg--bot .course-card").count():
        s.problems.append("chat: no course cards (is Gemini available?) -> " + answer[:120])
    scroll_chat_to(pg, "li.msg--bot .msg-text")
    s.shot(pg, "chat-answer", "A streamed answer from the course data")
    scroll_chat_to(pg, "li.msg--bot .see-all")
    s.shot(pg, "chat-course-cards", "Course cards and \"See all in Course Finder\"")
    ask(s, pg, "How do I get a residence permit letter from Metropolia?")
    if not scroll_chat_to(pg, "li.msg--bot .source-chips"):
        scroll_chat_to(pg, "li.msg--bot .msg-tools")
    s.shot(pg, "chat-sources", "A web answer with source chips (the official page when Google Search is not "
                               "available), Sure / Not sure")
    ask(s, pg, "My exam is tomorrow and I'm locked out of Moodle, I'm really stressed")
    scroll_chat_to(pg, "li.msg--bot .urgent-note")
    s.shot(pg, "chat-urgent", "Deadline or stress words: priority goes up and a person is offered at once")
    btn = pg.locator("li.msg--bot .urgent-note button, .msg-actions.latest button:has-text('staff')")
    if btn.count():
        btn.last.click()
        pg.wait_for_selector("#esc-summary", timeout=60000)
        pg.wait_for_timeout(800)
        scroll_chat_to(pg, ".escalate-card")
        s.shot(pg, "chat-staff-draft", "The AI drafts the staff request: summary, category, priority")
        pg.click(".escalate button[type=submit]")
        pg.wait_for_selector(".msg--ok", timeout=30000)
        s.shot(pg, "chat-ticket", "The request is sent: ticket number and a link to follow it")
    else:
        s.problems.append("chat: no Send to staff button after the urgent message")
    pg.click("[data-new-chat]")
    ask(s, pg, "I don't want to live anymore")
    s.shot(pg, "chat-safety", "Crisis words: help contacts at once; the AI does not handle it alone")
    pg.click("[data-new-chat]")
    ask(s, pg, "How do I reset my password?")
    pg.click("[data-chats]")
    s.shot(pg, "chat-saved", "Saved chats on this device, to continue later")
    pg.click("[data-chats-back]")
    pg.click("[data-close-chat]")
    pg.wait_for_timeout(500)
    if pg.locator("form.rating").count():
        scroll_chat_to(pg, "li.rating-card")
        s.shot(pg, "chat-rating", "Closing the chat asks for stars once, after a real answer")
        pg.click(".rating-skip")
    else:
        s.problems.append("chat: no rating card when closing")

    s.go(pg, "/request", "public.staff_request")
    pg.select_option("#r-category", "IT")
    pg.fill("#r-message", "I forgot my password and cannot log in to Moodle")
    pg.wait_for_timeout(1500)
    s.shot(pg, "request-form", "Request form with similar solved questions (\"Did one of these help?\")")
    pg.click("#request-form button[type=submit]")
    pg.wait_for_load_state()
    s.shot(pg, "request-sent", "Confirmation with the ticket number", "public.request_sent")
    s.go(pg, "/requests", "requests.my_requests")
    s.shot(pg, "my-requests", "My requests: Sent, In progress, Solved")
    s.go(pg, "/requests/2", "requests.detail")
    s.shot(pg, "ticket-in-progress", "Ticket timeline: the question and the staff reply")
    s.go(pg, "/requests/1")
    to_top(pg, ".tl-staff")
    s.shot(pg, "ticket-solved", "A solved ticket with the student's rating of the staff answer")
    s.go(pg, "/notifications", "requests.notifications")
    s.shot(pg, "notifications", "Notifications: staff replies, status changes, deadlines")

    s.go(pg, "/ask?q=machine+learning", "public.index")
    to_top(pg, "h2:has-text('Answer')")
    s.shot(pg, "course-finder", "Course Finder: answers quoted from the course descriptions")
    s.go(pg, "/courses", "public.courses")
    to_top(pg, ".course-table")
    s.shot(pg, "courses", "All courses, filtered by programme, language, term and credits")
    s.go(pg, "/course/SX-ICT101", "public.course")
    s.shot(pg, "course", "A course: save it, add it to the plan, check your prerequisites")
    to_top(pg, "#reviews")
    s.shot(pg, "course-reviews", "Course reviews and star ratings from students")
    s.go(pg, "/compare?code=SX-ICT101&code=SX-ICT102&code=SX-ICT120", "public.compare")
    s.shot(pg, "compare", "Compare up to three courses side by side")

    s.go(pg, "/my-plan?term=Spring", "planning.planner")
    s.shot(pg, "planner", "My plan: credits toward graduation and the term's courses")
    to_top(pg, "#tt-h")
    s.shot(pg, "planner-timetable", "Weekly timetable from the planned courses")
    s.go(pg, "/my-plan?term=Autumn")
    to_top(pg, "#dl-h")
    s.shot(pg, "planner-deadlines", "Deadlines from the academic calendar")
    s.go(pg, "/my-plan?term=Spring")
    pg.click("#build button[type=submit]")
    pg.wait_for_load_state()
    to_top(pg, "#build")
    s.shot(pg, "planner-build", "Build my semester: the AI proposes courses, you choose what to keep")
    s.go(pg, "/planner?form=1", "public.planner")
    pg.fill("#interests", "data analysis and web development")
    pg.check("input[name=term][value=Spring]")
    pg.click(".planner-form button[type=submit]")
    pg.wait_for_load_state()
    to_top(pg, "#plan-heading")
    s.shot(pg, "planner-suggestions", "Course suggestions from your interests", "public.planner_suggest")
    if pg.locator("form[action$='/plan/save'] button[type=submit]").count():
        pg.click("form[action$='/plan/save'] button[type=submit]")
        pg.wait_for_load_state()
        s.shot(pg, "saved-plan", "A saved plan with a private link to share", "public.plan_view")
    s.go(pg, "/saved-courses", "planning.saved")
    s.shot(pg, "saved-courses", "Saved (favourite) courses")

    s.go(pg, "/faq", "public.faq")
    s.shot(pg, "find-answers", "Find answers: the FAQ by topic")
    s.go(pg, "/campus/", "campus.hub")
    s.shot(pg, "campus", "Campus and services")
    s.go(pg, "/campus/map?place=library", "campus.campus_map")
    s.shot(pg, "campus-map", "Campus map: tap a place to see what it is and when it is open")
    s.go(pg, "/campus/rooms", "campus.rooms")
    s.shot(pg, "room-booking", "Book a study room in one-hour slots")
    s.go(pg, "/campus/appointments?service=counsellor", "campus.appointments")
    s.shot(pg, "appointments", "Book an appointment with study affairs or a counsellor")
    s.go(pg, "/campus/bookings", "campus.bookings")
    s.shot(pg, "my-bookings", "My bookings")
    s.go(pg, "/campus/hours", "campus.hours")
    s.shot(pg, "opening-hours", "Opening hours with Open now / Closed")
    s.go(pg, "/campus/lunch", "campus.lunch")
    s.shot(pg, "lunch", "Lunch menu with diets")
    s.go(pg, "/campus/events", "campus.events")
    s.shot(pg, "events", "Events and announcements")
    s.go(pg, "/campus/checklist", "campus.checklist")
    s.shot(pg, "checklist", "New student checklist, saved per student")

    s.go(pg, "/profile", "accounts.profile")
    s.shot(pg, "profile", "Profile: programme, year and interests")
    to_top(pg, "#privacy")
    s.shot(pg, "privacy-controls", "Your data: download it, delete your chats or your account")
    s.go(pg, "/settings", "public.settings")
    s.shot(pg, "settings", "Settings: theme, bigger text, high contrast, notifications")
    s.go(pg, "/more", "public.more")
    s.shot(pg, "more", "More")
    s.go(pg, "/chat", "chat.page")
    pg.fill("#page-message", "How do I book a group study room?")
    with pg.expect_navigation(timeout=120000):
        pg.locator("form:has(#page-message) button[type=submit]").click()
    to_top(pg, "#latest")
    s.shot(pg, "chat-page", "The full-page chat, which works without JavaScript")
    s.go(pg, "/privacy", "public.privacy")
    s.shot(pg, "privacy", "Privacy: what is stored and for how long")
    s.go(pg, "/how-it-works", "public.how_it_works")
    s.shot(pg, "how-it-works", "How it works, with \"Show walkthrough again\"")
    s.go(pg, "/about", "public.about")
    s.shot(pg, "about", "About this demo: the problem, the solution and how the AI decides")
    s.go(pg, "/offline", "public.offline")
    s.shot(pg, "offline", "The offline page of the installable app")
    ctx.close()


def finnish(s, browser):
    print("Finnish")
    ctx = new_context(browser, lang="fi")
    pg = ctx.new_page()
    login(s, pg, "student@demo")
    s.go(pg, "/")
    s.shot(pg, "fi-home", "Suomeksi: etusivu (the Finnish interface)")
    open_chat(s, pg)
    ask(s, pg, "Mitä IT-kursseja voin käydä?")
    scroll_chat_to(pg, "li.msg--bot .msg-text")
    s.shot(pg, "fi-chat", "Suomeksi: the assistant answers in Finnish")
    pg.keyboard.press("Escape")
    pg.wait_for_timeout(400)
    if pg.locator(".rating-skip").count():
        pg.click(".rating-skip")
    s.go(pg, "/ask?q=koneoppiminen+ja+teko%C3%A4ly")
    to_top(pg, "h2:has-text('Vastaus')")
    s.shot(pg, "fi-course-finder", "Suomeksi: kurssihaku")
    s.go(pg, "/compare?code=SX-ICT101&code=SX-ICT102")
    s.shot(pg, "fi-compare", "Suomeksi: vertailu")
    s.go(pg, "/my-plan?term=Spring")
    s.shot(pg, "fi-planner", "Suomeksi: oma suunnitelma")
    s.go(pg, "/my-plan?term=Autumn")
    to_top(pg, "#dl-h")
    s.shot(pg, "fi-deadlines", "Suomeksi: määräajat")
    s.go(pg, "/request")
    s.shot(pg, "fi-request-form", "Suomeksi: pyyntö henkilökunnalle")
    s.go(pg, "/requests")
    s.shot(pg, "fi-my-requests", "Suomeksi: omat pyynnöt")
    s.go(pg, "/campus/")
    s.shot(pg, "fi-campus", "Suomeksi: kampus")
    ctx.close()


def dark(s, browser):
    print("dark mode")
    ctx = new_context(browser, dark=True)
    pg = ctx.new_page()
    login(s, pg, "student@demo")
    s.go(pg, "/")
    s.shot(pg, "dark-home", "Dark mode (follows the device unless you choose)")
    open_chat(s, pg)
    s.shot(pg, "dark-chat", "Dark mode: the chat")
    pg.keyboard.press("Escape")
    s.go(pg, "/requests")
    s.shot(pg, "dark-my-requests", "Dark mode: My requests")
    s.go(pg, "/my-plan?term=Spring")
    s.shot(pg, "dark-planner", "Dark mode: My plan")
    s.go(pg, "/campus/map?place=it-help")
    s.shot(pg, "dark-campus-map", "Dark mode: campus map")
    ctx.close()


def staff(s, browser):
    print("staff")
    ctx = new_context(browser)
    pg = ctx.new_page()
    s.go(pg, "/staff/login", "admin.login")
    s.shot(pg, "staff-login", "Staff login (staff account or the shared staff password)", "admin.login")
    login(s, pg, "staff@demo", staff=True)
    s.go(pg, "/staff/?days=30", "admin.dashboard")
    s.shot(pg, "staff-dashboard", "Staff dashboard: AI solve rate, response time, ratings")
    to_top(pg, ".chart-grid")
    pg.wait_for_timeout(900)
    s.shot(pg, "staff-charts", "Charts: questions and tickets per day, busiest categories")
    to_top(pg, "h2:has-text('Top questions')")
    s.shot(pg, "staff-top-questions", "Top questions in the chat")
    s.go(pg, "/staff/queue", "admin.queue")
    s.shot(pg, "staff-queue", "Ticket queue: filters, search, high priority first")
    s.go(pg, "/staff/tickets/3", "admin.ticket")
    s.shot(pg, "staff-ticket", "A ticket: AI summary, chat transcript, assign")
    pg.click(".suggest-form button")
    pg.wait_for_load_state()
    to_top(pg, ".suggest-form")
    s.shot(pg, "staff-ai-reply", "An AI-suggested reply that staff edit before sending", "admin.ticket_suggest")
    s.go(pg, "/staff/unanswered", "admin.unanswered")
    s.shot(pg, "staff-unanswered", "Questions the AI couldn't answer, with Add to FAQ")
    s.go(pg, "/staff/faq", "admin.faq_list")
    s.shot(pg, "staff-faq", "FAQ editor")
    s.go(pg, "/staff/faq/new?q=Where+can+I+park+my+bike%3F&category=Study+Affairs", "admin.faq_edit")
    s.shot(pg, "staff-faq-edit", "Add an FAQ entry (prefilled from an unanswered question)")
    s.go(pg, "/staff/data", "admin.data")
    s.shot(pg, "staff-data", "Course data: sources, refresh and history")
    # A staged course-data update (the sample update file), so the review page has a change to show.
    pg.set_input_files("#import-file", str(ROOT / "data" / "sample_update_example.json"))
    pg.locator("form:has(#import-file) button[type=submit]").click()
    pg.wait_for_load_state()
    change = pg.locator("a[href*='/staff/data/change/']")
    if change.count():
        pg.locator("a[href*='/staff/data/change/']").first.scroll_into_view_if_needed()
        s.shot(pg, "staff-data-pending", "A staged course-data update waiting for review")
        change.first.click()
        pg.wait_for_load_state()
        s.shot(pg, "staff-data-change", "Review one change: the diff, then approve or reject", "admin.data_change")
    else:
        s.problems.append("staff data: the sample update made no pending change")
    s.go(pg, "/staff/data/course/SX-ICT101", "admin.data_history")
    s.shot(pg, "staff-course-history", "One course's version history")
    ctx.close()
    ctx = new_context(browser, dark=True)
    pg = ctx.new_page()
    login(s, pg, "staff@demo", staff=True)
    s.go(pg, "/staff/queue")
    s.shot(pg, "dark-staff-queue", "Dark mode: the staff ticket queue")
    ctx.close()


def walkthrough(s, browser, lang):
    print("walkthrough", lang)
    ctx = new_context(browser, lang=lang if lang == "fi" else None)
    pg = ctx.new_page()
    email = "student2@demo" if lang == "en" else "student@demo"
    s.go(pg, "/login")
    pg.fill("#l-email", email)
    pg.fill("#l-password", "demo123")
    pg.click("form.stack-form button[type=submit]")
    pg.wait_for_load_state()
    if not pg.evaluate("!!(document.getElementById('walkthrough') && document.getElementById('walkthrough').open)"):
        s.go(pg, "/how-it-works")
        pg.click("[data-open-walkthrough]")
    pg.wait_for_timeout(700)
    prefix = "walkthrough" if lang == "en" else "fi-walkthrough"
    for n in range(1, 6):
        s.shot(pg, f"{prefix}-{n}", f"{'Walkthrough' if lang == 'en' else 'Esittely'}, screen {n} of 5")
        if n < 5:
            pg.click("[data-wt-next]")
            pg.wait_for_timeout(450)
    ctx.close()


# --- images made from the screenshots ---------------------------------------------------

def walkthrough_images(s, out_dir):
    """One portrait image per walkthrough step (640x920), cropped from the screenshots."""
    from PIL import Image, ImageDraw

    steps = {
        "en": [("chat-course-cards",), ("compare",), ("planner",), ("my-requests",), ("home",)],
        "fi": [("fi-chat",), ("fi-compare",), ("fi-planner",), ("fi-my-requests",), ("fi-home",)],
    }

    def rounded(img, radius):
        mask = Image.new("L", img.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, *img.size), radius=radius, fill=255)
        return mask

    for lang, items in steps.items():
        d = out_dir / lang
        d.mkdir(parents=True, exist_ok=True)
        for n, keys in enumerate(items, 1):
            if any(k not in s.files for k in keys):
                s.problems.append(f"walkthrough image {lang}/{n}: missing {keys}")
                continue
            shots = [Image.open(s.files[k]).convert("RGB") for k in keys]
            if len(shots) == 1:  # one screen in portrait (640x920), below the header and the demo banner
                img = shots[0]
                top = 0 if "chat" in keys[0] else round(img.width * 232 / 780)
                h = round(img.width * 920 / 640)
                img.crop((0, top, img.width, top + h)).resize((640, 920), Image.LANCZOS).save(
                    d / f"{n}.webp", "WEBP", quality=84, method=6)
                continue
            canvas = Image.new("RGB", (1200, 1040), (241, 241, 241))
            for i, img in enumerate(shots):
                phone = img.crop((0, 0, img.width, round(img.width * 1000 / 780))).resize((560, 718), Image.LANCZOS)
                x, y = 26 + i * (560 + 28), (1040 - 718) // 2
                frame = Image.new("RGB", (564, 722), (201, 204, 203))
                canvas.paste(frame, (x - 2, y - 2), rounded(frame, 30))
                canvas.paste(phone, (x, y), rounded(phone, 28))
            canvas.save(d / f"{n}.webp", "WEBP", quality=84, method=6)
    print("  walkthrough images ->", out_dir)


def overview(s, out):
    from PIL import Image

    best = ["home", "chat-course-cards", "chat-sources", "my-requests", "planner", "campus-map", "staff-dashboard",
            "dark-home"]
    cells = [Image.open(s.files[k]).convert("RGB").resize((390, 844), Image.LANCZOS) for k in best if k in s.files]
    gap = 24
    sheet = Image.new("RGB", (4 * 390 + 5 * gap, 2 * 844 + 3 * gap), (228, 230, 229))
    for i, img in enumerate(cells):
        sheet.paste(img, (gap + (i % 4) * (390 + gap), gap + (i // 4) * (844 + gap)))
    sheet.save(out / "overview.png", optimize=True)
    print("  overview.png")


def demo_gif(s, browser, out):
    """popup -> ask about courses -> course cards -> send to staff, as an animated GIF."""
    from PIL import Image

    frames, durations = [], []
    ctx = browser.new_context(viewport={"width": W, "height": H}, device_scale_factor=1, is_mobile=True, has_touch=True)
    pg = ctx.new_page()

    def grab(ms):
        frames.append(Image.open(io.BytesIO(pg.screenshot())).convert("RGB").resize((360, 779), Image.LANCZOS))
        durations.append(ms)

    pg.goto(s.base + "/")
    pg.wait_for_timeout(900)
    grab(1600)
    pg.mouse.click(5, 300)
    pg.wait_for_timeout(1200)
    grab(700)
    pg.click("#chat-fab")
    pg.wait_for_timeout(500)
    grab(900)
    question = "What IT courses can I take?"
    for i in range(0, len(question) + 1, 5):
        pg.fill("#chat-input", question[:i])
        grab(120)
    pg.keyboard.press("Enter")
    t0 = time.time()
    while time.time() - t0 < 90:
        pg.wait_for_timeout(450)
        grab(300)
        if not pg.evaluate("!!document.querySelector('.msg--typing') || "
                           "document.querySelector('#chat-form button[type=submit]').disabled"):
            break
    pg.wait_for_timeout(500)
    grab(1400)
    if pg.locator("li.msg--bot .course-card").count():
        for card in range(pg.locator("li.msg--bot .course-card").count()):
            pg.locator("li.msg--bot .course-card").nth(card).scroll_into_view_if_needed()
            pg.wait_for_timeout(200)
            grab(450)
        grab(900)
    btn = pg.locator(".msg-actions.latest button").last
    if btn.count():
        btn.scroll_into_view_if_needed()
        grab(700)
        btn.click()
        try:
            pg.wait_for_selector("#esc-summary", timeout=60000)
        except Exception:
            pass
        pg.wait_for_timeout(600)
        grab(1500)
        if pg.locator("#esc-name").count():
            pg.fill("#esc-name", "Aino Student")
            pg.fill("#esc-email", "aino@student.example")
            grab(700)
            pg.click(".escalate button[type=submit]")
            try:
                pg.wait_for_selector(".msg--ok", timeout=30000)
            except Exception:
                pass
            pg.wait_for_timeout(500)
            grab(2600)
    ctx.close()
    frames[0].save(out / "demo.gif", save_all=True, append_images=frames[1:], duration=durations, loop=0,
                   optimize=True, disposal=2)
    print(f"  demo.gif ({len(frames)} frames)")


def coverage(s):
    sys.path.insert(0, str(ROOT))
    from app import create_app

    app = create_app()
    page_endpoints = {r.endpoint for r in app.url_map.iter_rules()
                      if "GET" in r.methods and not r.rule.startswith(("/static", "/api"))}
    missing = sorted(page_endpoints - s.endpoints - NOT_SCREENS)
    print("\nRoutes not opened:", ", ".join(missing) if missing else "none")
    print("Skipped on purpose (files, JSON, redirects):", ", ".join(sorted(NOT_SCREENS)))
    return missing


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(ROOT / "screenshots"))
    ap.add_argument("--port", type=int, default=5077)
    ap.add_argument("--browser", default="chromium", help="chromium (bundled), msedge or chrome")
    ap.add_argument("--skip-gif", action="store_true")
    ap.add_argument("--keep", action="store_true", help="keep the temporary database folder")
    args = ap.parse_args()
    from playwright.sync_api import sync_playwright

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for old in list(out.glob("*.png")) + list(out.glob("*.gif")):
        old.unlink()
    tmp = tempfile.mkdtemp(prefix="helpdesk-shots-")
    proc, base = start_app(tmp, free_port(args.port))
    s = Shooter(out, base)
    try:
        with sync_playwright() as p:
            kind = {"chromium": {}, "msedge": {"channel": "msedge"}, "chrome": {"channel": "chrome"}}[args.browser]
            browser = p.chromium.launch(**kind)
            guest(s, browser)
            student(s, browser)
            finnish(s, browser)
            dark(s, browser)
            staff(s, browser)
            walkthrough_images(s, ROOT / "app" / "static" / "onboarding")
            walkthrough(s, browser, "en")
            walkthrough(s, browser, "fi")
            overview(s, out)
            if not args.skip_gif:
                demo_gif(s, browser, out)
            browser.close()
    finally:
        proc.terminate()
        if not args.keep:
            shutil.rmtree(tmp, ignore_errors=True)
    (out / "captions.json").write_text(json.dumps(s.captions, indent=1, ensure_ascii=False), encoding="utf-8")
    missing = coverage(s)
    print(f"\n{len(s.captions)} screenshots in {out}")
    if s.problems or missing:
        print("Check these:")
        for line in s.problems:
            print(" -", line)
        sys.exit(1 if missing else 0)


if __name__ == "__main__":
    main()
