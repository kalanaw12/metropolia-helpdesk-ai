"""Take the README screenshots from a running app.

    python scripts/screenshots.py --base http://127.0.0.1:5000 --admin-password ...
"""

import argparse
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent.parent / "docs" / "screenshots"


def ask(page, base, question):
    page.goto(base + "/")
    page.fill("#question", question)
    page.press("#question", "Enter")
    page.wait_for_selector("#answer-heading")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--base", default="http://127.0.0.1:5000")
    p.add_argument("--admin-password", required=True)
    p.add_argument("--browser-channel", default="msedge")
    args = p.parse_args()
    base = args.base.rstrip("/")
    OUT.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=args.browser_channel or None, headless=True)
        page = browser.new_page(viewport={"width": 1100, "height": 900}, device_scale_factor=1)

        ask(page, base, "Which courses teach machine learning?")
        page.screenshot(path=OUT / "1-answer.png", full_page=True)

        page.goto(base + "/lang/fi")
        ask(page, base, "Mitä kursseja on tietoturvasta?")
        page.fill("#question", "entä esitiedot?")
        page.press("#question", "Enter")
        page.wait_for_selector("#answer-heading")
        page.screenshot(path=OUT / "2-finnish-followup.png", full_page=True)
        page.goto(base + "/lang/en")

        ask(page, base, "Is there a course on blockchain?")
        page.screenshot(path=OUT / "3-refusal.png", full_page=True)

        page.goto(base + "/planner")
        page.fill("#interests", "web development, databases and security")
        page.check("input[name=term][value=Autumn]")
        page.click("text=Suggest courses")
        page.wait_for_selector("#plan-heading")
        page.screenshot(path=OUT / "4-planner.png", full_page=True)

        page.goto(base + "/admin/login")
        page.fill("#password", args.admin_password)
        page.press("#password", "Enter")
        page.goto(base + "/admin/?days=all")
        page.screenshot(path=OUT / "5-dashboard.png", full_page=True)
        page.goto(base + "/admin/data")
        link = page.query_selector("a[href*='/admin/data/change/']")
        if link:
            link.click()
            page.screenshot(path=OUT / "6-data-review.png", full_page=True)
        browser.close()
    print("saved to", OUT)


if __name__ == "__main__":
    main()
