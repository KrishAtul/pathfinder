"""End-to-end check of every feature in a real browser.

    python scripts/check_e2e.py                                      # the local app on :8501
    python scripts/check_e2e.py https://pathfinder-t6dy.onrender.com # the live site

Needs the dev requirements (pip install -r requirements-dev.txt, plus
`python -m playwright install chromium`) and a running app. It clicks through
Home and its four cards, Explore (search, a field page, info badge, Back to
Explore), Careers (field picker, roles, role tabs), Programmes (steps, details
and compare dialogs, Back, Start over), Ask (two real questions, sources,
Clear conversation), the light/dark toggle and the old /compare link, and fails
on any Streamlit exception. Exit code 0 only if every check passes.

The Ask checks send two real questions, so they use the Gemini key's quota.
"""
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import take_screenshots as ts  # noqa: E402  (shared wait helpers)
from playwright.sync_api import sync_playwright  # noqa: E402

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8501").rstrip("/")
results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(("PASS" if ok else "FAIL"), name, ("- " + detail) if detail else "")


def no_errors(pg):
    return pg.locator('[data-testid="stException"]').count() == 0


def key(pg, k, expect, timeout=60_000):
    pg.locator(f".st-key-{k} button").first.wait_for(timeout=timeout)
    pg.locator(f".st-key-{k} button").first.click(force=True)
    pg.get_by_text(expect).first.wait_for(timeout=timeout)
    ts.wait_idle(pg)


def label(pg, text, expect, timeout=60_000):
    pg.get_by_role("radio", name=text, exact=True).or_(pg.get_by_role("button", name=text, exact=True)) \
      .or_(pg.get_by_role("tab", name=text, exact=True)).first.click(timeout=timeout)
    pg.get_by_text(expect).first.wait_for(timeout=timeout)
    ts.wait_idle(pg)


def open_(pg, path, expect, timeout=180_000):
    pg.goto(BASE + path, wait_until="domcontentloaded", timeout=timeout)
    pg.get_by_text(expect).first.wait_for(timeout=timeout)
    ts.wait_idle(pg)


with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_context(viewport=ts.DESKTOP, color_scheme="light").new_page()

    # --- Home -------------------------------------------------------------------------
    open_(pg, "/", "Find programmes")
    check("home: 4 cards, no sidebar", pg.locator('[class*="st-key-pfpick-btn-home-"]').count() == 4
          and pg.locator('[data-testid="stSidebarNav"]').count() == 0)
    for k, expect, back in (("explore", "Showing 6 of 6 fields", "pfbackhome-explore"),
                            ("careers", "Which way are you leaning?", "pfbackhome-careers"),
                            ("programs", "What do you want to study?", "pfbackhome-prog"),
                            ("ask", "Ask Pathfinder", "pfbackhome-ask")):
        key(pg, f"pfpick-btn-home-{k}", expect)
        ok = no_errors(pg)
        key(pg, back, "Find programmes")
        check(f"home card '{k}' opens, Back to Home returns", ok)

    # --- Explore ----------------------------------------------------------------------
    open_(pg, "/explore", "Showing 6 of 6 fields")
    check("explore: no preparation filter", pg.get_by_text("Preparation needed").count() == 0)
    pg.get_by_label("Search fields").fill("security"); pg.keyboard.press("Enter")
    pg.get_by_text("Showing 1 of 6 fields").first.wait_for(timeout=30_000); ts.wait_idle(pg)
    check("explore: search filters to 1 field", True)
    key(pg, "pfpick-btn-field-cybersecurity", "At a glance")
    tiles = pg.locator(".pf-stat").count()
    pg.locator(".pf-info summary").first.click(); pg.wait_for_timeout(400)
    check("field page: 2 India tiles, info badge opens", tiles >= 2 and pg.locator(".pf-info[open]").count() == 1,
          f"{tiles} tiles")
    key(pg, "pfback-explore-detail-0", "Showing 1 of 6 fields")
    check("Back to Explore keeps the search", pg.get_by_label("Search fields").input_value() == "security")

    # --- Careers ----------------------------------------------------------------------
    open_(pg, "/careers", "Which way are you leaning?")
    label(pg, "Data Science & Analytics", "Two ways into Data Science & Analytics.")
    label(pg, "Start working", "Roles you could land")
    tabs = [t for t in pg.get_by_role("tab").all_inner_texts()][2:]
    switched = False
    if len(tabs) > 1:
        tab = pg.get_by_role("tab", name=tabs[1], exact=True).first
        tab.click(); pg.wait_for_timeout(600)
        switched = tab.get_attribute("aria-selected") == "true"
    check("careers: field picker, roles, role tabs", len(tabs) >= 2 and switched and no_errors(pg), f"roles: {tabs}")

    # --- Programmes -------------------------------------------------------------------
    open_(pg, "/programs", "What do you want to study?")
    key(pg, "pfpick-btn-field-ai-ml", "Where?")
    key(pg, "pfpick-btn-country-sweden", "AI/Machine Learning in Sweden")
    n = pg.locator('[class*="st-key-details-"] button').count()
    pg.locator('[class*="st-key-details-"] button').first.click()
    pg.get_by_text("University details").first.wait_for(timeout=30_000)
    pg.keyboard.press("Escape"); pg.wait_for_timeout(800); ts.wait_idle(pg)
    boxes = pg.locator('[class*="st-key-cmp-"] input')
    boxes.nth(0).check(force=True); ts.wait_idle(pg); boxes.nth(1).check(force=True); ts.wait_idle(pg)
    pg.locator(".st-key-open_compare button").first.click()
    pg.get_by_text("Compare universities").first.wait_for(timeout=30_000)
    pg.keyboard.press("Escape"); pg.wait_for_timeout(800); ts.wait_idle(pg)
    check("programmes: results, details dialog, compare dialog", n >= 2 and no_errors(pg), f"{n} universities")
    key(pg, "pfback-prog-0", "Where?")
    key(pg, "pfpick-btn-country-germany", "AI/Machine Learning in Germany")
    key(pg, "pfback-prog-1", "What do you want to study?")
    check("programmes: Back and Start over", no_errors(pg))

    # --- Ask: two real questions ------------------------------------------------------
    open_(pg, "/ask", "A few questions first")
    pg.get_by_role("button", name="Skip", exact=True).first.click()
    pg.locator('[class*="st-key-suggest_0"] button').first.wait_for(timeout=60_000)

    def ask_and_wait(question_text=None, timeout=180):
        n0 = pg.locator('[data-testid="stChatMessage"]').count()
        if question_text is None:
            pg.locator('[class*="st-key-suggest_0"] button').first.click()
        else:
            pg.locator('[data-testid="stChatInput"] textarea').fill(question_text)
            pg.keyboard.press("Enter")
        t0 = time.time()
        while time.time() - t0 < timeout:
            msgs = pg.locator('[data-testid="stChatMessage"]')
            if msgs.count() >= n0 + 2:
                last = msgs.nth(msgs.count() - 1).inner_text()
                if len(last) > 120 and pg.locator('[data-stale="true"]').count() == 0 and "Preparing" not in last:
                    ts.wait_idle(pg)
                    return time.time() - t0, msgs.nth(msgs.count() - 1).inner_text()
            if pg.locator('[data-testid="stAlert"]').count():
                return time.time() - t0, "ALERT: " + pg.locator('[data-testid="stAlert"]').first.inner_text()
            pg.wait_for_timeout(1500)
        return time.time() - t0, None

    secs, ans = ask_and_wait()
    srcs = pg.locator(".pf-source").count()
    check("ask: suggested question answered", bool(ans) and not ans.startswith("ALERT"),
          f"{secs:.0f}s, {len(ans or '')} chars, {srcs} source links")
    check("ask: answer is pointwise with citations", bool(ans) and ans.count("\n") >= 3 and bool(re.search(r"\[\d+\]", ans or "")))
    secs, ans2 = ask_and_wait("Which of those programmes has the earliest deadline?")
    check("ask: typed follow-up answered", bool(ans2) and not ans2.startswith("ALERT"), f"{secs:.0f}s")
    pg.get_by_role("button", name="Clear conversation", exact=True).first.click(); ts.wait_idle(pg)
    check("ask: clear conversation", pg.locator('[data-testid="stChatMessage"]').count() == 0)

    # --- Light/dark toggle --------------------------------------------------------------
    open_(pg, "/", "Find programmes")
    with pg.expect_navigation(timeout=60_000):
        pg.locator(".st-key-pf-theme-btn button").first.click()
    pg.get_by_text("Find programmes").first.wait_for(timeout=60_000); ts.wait_idle(pg)
    dark_bg = pg.evaluate("getComputedStyle(document.querySelector('[data-testid=stApp]')).backgroundColor")
    with pg.expect_navigation(timeout=60_000):
        pg.locator(".st-key-pf-theme-btn button").first.click()
    pg.get_by_text("Find programmes").first.wait_for(timeout=60_000); ts.wait_idle(pg)
    light_bg = pg.evaluate("getComputedStyle(document.querySelector('[data-testid=stApp]')).backgroundColor")
    check("toggle: dark then light", dark_bg == "rgb(14, 14, 14)" and light_bg == "rgb(255, 255, 255)",
          f"{dark_bg} -> {light_bg}")

    # --- Old /compare link ----------------------------------------------------------------
    open_(pg, "/compare", "Careers has moved")
    key(pg, "open_careers", "Which way are you leaning?")
    check("/compare: moved page, Open Careers works", no_errors(pg))
    b.close()

print(f"\n{sum(results)} of {len(results)} passed")
sys.exit(0 if all(results) else 1)
