"""Walk every flow at phone size, check layout rules and take the README screenshots.

    python scripts/mobile_check.py --base http://127.0.0.1:5000 --admin-password ...

Checks, at 320, 375, 390 and 430 px wide: no sideways scrolling, every button and link outside running
text at least 44 px tall. Screenshots (390x844 CSS pixels, 2x) go to screenshots/.
"""

import argparse
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parent.parent / "screenshots"
PAGES = ["/", "/faq", "/chat", "/request", "/ask", "/courses", "/planner", "/compare", "/about", "/privacy"]

TAP_JS = """() => {
  const bad = [];
  for (const el of document.querySelectorAll('a, button, summary, select, input:not([type=hidden]), textarea')) {
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height) continue;                       // hidden
    // links inside running text are exempt (WCAG 2.5.8 inline exception)
    if (el.closest('p, li.msg, dd, td, .data-banner, .crumbs, .hint, .note, .source, .faq, .lead')) continue;
    const s = getComputedStyle(el);
    if (s.visibility === 'hidden' || el.closest('dialog:not([open]), [hidden]')) continue;
    if (el.type === 'checkbox' || el.type === 'radio') continue;   // the whole label row is the target
    const label = (el.textContent || el.value || el.getAttribute('aria-label') || '').trim().slice(0, 30);
    if (r.height < 44) bad.push(`${el.tagName.toLowerCase()} "${label}" ${Math.round(r.height)}px`);
  }
  return bad;
}"""


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--base", default="http://127.0.0.1:5000")
    p.add_argument("--admin-password", required=True)
    p.add_argument("--browser-channel", default="msedge")
    args = p.parse_args()
    base = args.base.rstrip("/")
    OUT.mkdir(exist_ok=True)
    problems = []

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel=args.browser_channel or None, headless=True)

        # 1. Layout at three phone widths
        for width in (320, 375, 390, 430):
            ctx = browser.new_context(viewport={"width": width, "height": 844}, device_scale_factor=1,
                                      is_mobile=True, has_touch=True)
            page = ctx.new_page()
            page.add_init_script("sessionStorage.setItem('hd-greeted','1')")
            for path in PAGES:
                page.goto(base + path)
                sw, cw = page.evaluate("[document.documentElement.scrollWidth, document.documentElement.clientWidth]")
                if sw > cw:
                    problems.append(f"{width}px {path}: scrolls sideways ({sw} > {cw})")
                for item in page.evaluate(TAP_JS):
                    problems.append(f"{width}px {path}: small tap target {item}")
            ctx.close()

        # 2. The flows, with screenshots at 390x844
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                  is_mobile=True, has_touch=True)
        page = ctx.new_page()

        page.goto(base + "/")
        page.wait_for_timeout(420)          # greeting fully in (320 ms fade and scale)
        assert page.is_visible("#greeting"), "greeting did not pop up"
        page.screenshot(path=OUT / "1-popup.png")
        page.wait_for_timeout(2300)         # flies into the chat button after about 2 s
        assert not page.is_visible("#greeting"), "greeting did not leave"
        assert page.is_visible("#chat-fab"), "chat button missing"
        page.screenshot(path=OUT / "2-main-screen.png")

        page.reload()                       # once per visit: no greeting the second time
        page.wait_for_timeout(300)
        assert not page.is_visible("#greeting"), "greeting showed twice"

        page.tap("#chat-fab")
        page.wait_for_selector("dialog#chat-panel[open]")
        box = page.eval_on_selector("#chat-panel", "e => e.getBoundingClientRect().toJSON()")
        if box["width"] < 389 or box["height"] < 840:
            problems.append(f"chat panel is not full screen: {box}")
        page.fill("#chat-input", "How do I reset my password?")
        page.press("#chat-input", "Enter")
        page.wait_for_selector("#chat-log li.msg--bot:last-child .msg-actions")
        page.wait_for_timeout(250)
        page.screenshot(path=OUT / "3-chat-answer.png")

        page.click("#chat-log li.msg--bot:last-child button:has-text('This helped')")
        page.wait_for_selector("#chat-log li.msg--bot:last-child .msg-note[role=status]")

        page.fill("#chat-input", "My student card does not open the library door")
        page.press("#chat-input", "Enter")
        page.wait_for_selector("#chat-log li.msg--bot:nth-last-child(1) .msg-actions a")
        page.click("#chat-log li.msg--bot:last-child .msg-actions a")
        page.wait_for_selector("#request-form")
        assert page.input_value("#r-message") == "My student card does not open the library door"
        page.fill("#r-name", "Demo Student")
        page.fill("#r-email", "demo@student.example")
        page.eval_on_selector("#r-category", "e => { document.activeElement.blur(); "
                                             "e.scrollIntoView({block: 'start'}); scrollBy(0, -120); }")
        page.wait_for_timeout(200)
        page.screenshot(path=OUT / "4-prefilled-staff-form.png")
        page.focus("#r-message")
        if page.eval_on_selector("#chat-fab", "e => getComputedStyle(e).opacity") != "0":
            page.wait_for_timeout(200)
        if float(page.eval_on_selector("#chat-fab", "e => getComputedStyle(e).opacity")) > 0.05:
            problems.append("chat button stays over the form while typing")
        page.click("#request-form button[type=submit]")
        page.wait_for_selector("#sent-h1")

        # keyboard: Escape closes the panel and focus returns to the chat button
        page.goto(base + "/faq")
        page.click("#chat-fab")
        page.keyboard.press("Escape")
        if page.evaluate("document.activeElement.id") != "chat-fab":
            problems.append("focus did not return to the chat button after closing the panel")

        page.goto(base + "/staff/login")
        page.fill("#password", args.admin_password)
        page.press("#password", "Enter")
        page.goto(base + "/staff/?days=all")
        page.screenshot(path=OUT / "5-staff-page.png", full_page=True)
        browser.close()

    print("screenshots in", OUT)
    if problems:
        print(f"{len(problems)} problem(s):")
        for line in problems:
            print("  -", line)
        return 1
    print("all mobile checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
