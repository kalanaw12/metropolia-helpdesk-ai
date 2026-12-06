"""Automated accessibility check with axe-core in a real browser (WCAG 2.0/2.1/2.2 A and AA rules).

    pip install playwright            (uses the installed Edge or Chrome; or `playwright install chromium`)
    npm pack axe-core@4 && tar -xzf axe-core-*.tgz      (gives package/axe.min.js)
    python scripts/a11y_check.py --axe package/axe.min.js --base http://127.0.0.1:5000 [--admin-password ...]

Automated tools find roughly a third to half of WCAG problems. Keyboard use, screen reader
wording and zoom were also checked by hand (see README).
"""

import argparse
import json
import sys

from playwright.sync_api import sync_playwright

TAGS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"]


def audit(page, axe_js, name, results):
    page.add_script_tag(content=axe_js)
    found = page.evaluate("async (tags) => (await axe.run(document, {runOnly: tags})).violations", TAGS)
    results[name] = found
    status = "ok" if not found else f"{len(found)} issue(s)"
    print(f"{name:<34} {status}")
    for v in found:
        print(f"    [{v['impact']}] {v['id']}: {v['help']} ({len(v['nodes'])} element(s))")
        for node in v["nodes"][:3]:
            print(f"        {node['target']}")


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--axe", required=True)
    p.add_argument("--base", default="http://127.0.0.1:5000")
    p.add_argument("--admin-password")
    p.add_argument("--browser-channel", default="msedge", help="msedge, chrome, or '' for bundled chromium")
    args = p.parse_args(argv)
    axe_js = open(args.axe, encoding="utf-8").read()
    base = args.base.rstrip("/")
    results = {}

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=args.browser_channel or None, headless=True)
        # The app's strict CSP blocks injected scripts (as it should); let the audit inject axe.
        page = browser.new_page(bypass_csp=True)
        page.add_init_script("sessionStorage.setItem('hd-greeted','1')")  # the greeting is checked separately

        for name, path in [("home", "/"), ("faq", "/faq"), ("chat page", "/chat"), ("request form", "/request"),
                           ("course finder", "/ask"), ("courses", "/courses"), ("course", "/course/SX-DAT220"),
                           ("compare", "/compare?code=SX-DAT210&code=SX-DAT220"), ("planner", "/planner"),
                           ("about", "/about"), ("privacy", "/privacy"), ("404", "/nope")]:
            page.goto(base + path)
            audit(page, axe_js, name, results)

        page.goto(base + "/")
        page.click("#chat-fab")
        page.wait_for_selector("dialog#chat-panel[open]")
        page.fill("#chat-input", "How do I reset my password?")
        page.press("#chat-input", "Enter")
        page.wait_for_selector("#chat-log li.msg--bot:last-child .msg-actions")
        audit(page, axe_js, "chat panel with answer", results)
        page.keyboard.press("Escape")

        page.goto(base + "/request")
        page.click("#request-form button[type=submit]")
        audit(page, axe_js, "request form with errors", results)
        page.fill("#r-name", "Demo Student")
        page.fill("#r-email", "demo@student.example")
        page.select_option("#r-category", "IT")
        page.fill("#r-message", "My laptop will not connect to eduroam.")
        page.click("#request-form button[type=submit]")
        audit(page, axe_js, "request sent", results)

        page.goto(base + "/ask")
        page.fill("#question", "Which courses teach machine learning?")
        page.press("#question", "Enter")
        audit(page, axe_js, "answer", results)
        page.fill("#question", "and its prerequisites?")
        page.press("#question", "Enter")
        audit(page, axe_js, "answer (follow-up, history)", results)
        page.fill("#question", "What is the weather tomorrow?")
        page.press("#question", "Enter")
        audit(page, axe_js, "refusal", results)

        page.goto(base + "/planner")
        page.fill("#interests", "web development and databases")
        page.check("input[name=term][value=Autumn]")
        page.click("text=Suggest courses")
        audit(page, axe_js, "planner result", results)
        page.click("text=Save and share this plan")
        audit(page, axe_js, "saved plan", results)

        page.goto(base + "/lang/fi")
        page.goto(base + "/")
        audit(page, axe_js, "home (Finnish)", results)
        page.goto(base + "/lang/en")

        if args.admin_password:
            page.goto(base + "/staff/login")
            audit(page, axe_js, "staff login", results)
            page.fill("#password", args.admin_password)
            page.click("button[type=submit] >> text=Log in")
            for name, path in [("staff dashboard", "/staff/?days=all"), ("staff queue", "/staff/queue"),
                               ("staff data", "/staff/data")]:
                page.goto(base + path)
                audit(page, axe_js, name, results)

        browser.close()

    total = sum(len(v) for v in results.values())
    print(f"\n{len(results)} pages checked, {total} violation type(s) in total.")
    with open("a11y-report.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)
    return 1 if total else 0


if __name__ == "__main__":
    sys.exit(main())
