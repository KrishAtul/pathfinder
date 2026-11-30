"""Take the README screenshots of a running Pathfinder app.

Usage (with the app running, e.g. `streamlit run app.py`):

    python scripts/take_screenshots.py                     # all shots, desktop, http://localhost:8501
    python scripts/take_screenshots.py --only careers ask  # just these
    python scripts/take_screenshots.py --mobile            # also phone-size copies (<name>-mobile.png)
    python scripts/take_screenshots.py --dark              # also dark-mode copies (<name>-dark.png)
    python scripts/take_screenshots.py --channel msedge    # use an installed browser (msedge or chrome): no download
    python scripts/take_screenshots.py --base-url http://localhost:8600

Setup: `pip install -r requirements-dev.txt`, then either
`python -m playwright install chromium` (about 150 MB) or pass `--channel msedge`
(built into Windows) or `--channel chrome` to use a browser already installed.

Each shot is a named recipe in SHOTS: the page to open, the clicks a visitor would
make (by Streamlit key or visible label), what must be on screen before saving, and
an optional scroll target. Before saving, the script checks that text is actually in
the viewport, so a blank or half-rendered page is reported instead of saved. A
failing step names the selector that broke and the remaining shots still run.
A run also writes docs/screenshots/captured.json (date, git commit, URL, sizes) so
it's clear which version of the data the images show.

The Ask page is captured as it opens: nothing is typed and no question is sent, so
the Gemini key is never used.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import Page, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "docs" / "screenshots"
DESKTOP = {"width": 1440, "height": 900}
MOBILE = {"width": 390, "height": 844}

# Streamlit is idle when no script run is in progress: no "Running" status, no stale
# (greyed-out) elements, no spinner, no grey loading placeholders (skeletons), and the
# main container exists.
IDLE_JS = """() => {
  const status = document.querySelector('[data-testid="stStatusWidget"]');
  const running = status && /running|connecting/i.test(status.textContent + ' ' + (status.getAttribute('aria-label') || ''));
  return !running
    && !document.querySelector('[data-stale="true"]')
    && !document.querySelector('[data-testid="stSpinner"]')
    && !document.querySelector('[data-testid="stSkeleton"]')
    && document.querySelector('[data-testid="stMainBlockContainer"]') !== null;
}"""


# ---------------------------------------------------------------------------
# Recipes: every selector the script depends on lives here
# ---------------------------------------------------------------------------

@dataclass
class Step:
    """One click. ``key`` = Streamlit widget key (click cards, header buttons); ``label`` = visible text."""
    expect: str                      # text that must appear after the click
    key: str | None = None
    label: str | None = None


@dataclass
class Shot:
    name: str
    path: str                        # URL path to open
    ready: str                       # text that means the page has loaded
    steps: list[Step] = field(default_factory=list)
    wait_for: str | None = None      # extra CSS selector to wait for (e.g. the chat box)
    scroll_to: str | None = None     # exact text to scroll near the top before the shot
    in_view: str | None = None       # text that must be visible in the final viewport (cut-off check)
    in_view_mobile: str | None = None  # same, for the phone size (one column, so less fits); default in_view


SHOTS = [
    Shot("home", "/", ready="Find programmes", in_view="Ask the advisor", in_view_mobile="Explore fields"),
    Shot("explore", "/explore", ready="Showing 6 of 6 fields", in_view="Cybersecurity",
         in_view_mobile="Showing 6 of 6 fields"),
    Shot("field", "/explore", ready="Showing 6 of 6 fields",
         steps=[Step(key="pfpick-btn-field-ai-ml", expect="At a glance")], in_view="Fresher pay in India"),
    Shot("careers", "/careers", ready="Which way are you leaning?",
         steps=[Step(label="Cybersecurity", expect="Two ways into Cybersecurity."),
                Step(label="Start working", expect="Roles you could land")],
         scroll_to="Roles you could land", in_view="Estimated pay"),
    Shot("programmes", "/programs", ready="What do you want to study?",
         steps=[Step(key="pfpick-btn-field-ai-ml", expect="Where?"),
                Step(key="pfpick-btn-country-germany", expect="AI/Machine Learning in Germany")],
         in_view="Technical University of Munich"),
    # The profile form and chat box appear only after the search index has loaded.
    Shot("ask", "/ask", ready="A few questions first", wait_for='[data-testid="stChatInput"]',
         in_view="Save profile", in_view_mobile="Back to Home"),
]


class ShotError(RuntimeError):
    """A recipe step failed; the message names the step and selector."""


# ---------------------------------------------------------------------------
# Browser helpers
# ---------------------------------------------------------------------------

def wait_idle(page: Page, settle_ms: int = 600) -> None:
    """Wait for Streamlit to finish rendering, pause for layout, and confirm it's still idle."""
    page.wait_for_selector('[data-testid="stMainBlockContainer"]', timeout=60_000)
    page.wait_for_function(IDLE_JS, timeout=90_000, polling=250)
    page.evaluate("document.fonts.ready")
    page.wait_for_timeout(settle_ms)
    page.wait_for_function(IDLE_JS, timeout=90_000, polling=250)


def wait_text(page: Page, text: str, what: str) -> None:
    try:
        page.get_by_text(text).first.wait_for(timeout=60_000)
    except PlaywrightError:
        raise ShotError(f"{what}: text {text!r} never appeared") from None


def click(page: Page, step: Step, what: str) -> None:
    if step.key:
        target, desc = page.locator(f".st-key-{step.key} button").first, f"button with key {step.key!r}"
    else:
        # Segmented-control options are exposed as radios, ordinary buttons as buttons.
        target = page.get_by_role("radio", name=step.label, exact=True).or_(
            page.get_by_role("button", name=step.label, exact=True)).first
        desc = f"button/option labelled {step.label!r}"
    try:
        target.click(force=bool(step.key), timeout=20_000)  # click cards: the button is invisible by design
    except PlaywrightError:
        raise ShotError(f"{what}: could not click {desc} (renamed or moved?)") from None
    wait_text(page, step.expect, f"{what}, after clicking {desc}")
    wait_idle(page)


def scroll_to_text(page: Page, text: str, offset: int = 24) -> None:
    """Scroll Streamlit's own scroll container so ``text`` sits near the top."""
    page.get_by_text(text, exact=True).first.evaluate(
        "(el, off) => { el.scrollIntoView({block: 'start'}); "
        "const s = document.querySelector('[data-testid=\"stMain\"]') || document.scrollingElement; "
        "s.scrollBy(0, -off); }", offset)
    page.wait_for_timeout(400)


def check_not_blank_or_cut(page: Page, shot: Shot, what: str, mobile: bool) -> None:
    """Refuse to save a blank page, or one where the key content is off screen."""
    words = page.evaluate("""() => {
      const vh = innerHeight, vw = innerWidth; let n = 0;
      for (const el of document.querySelectorAll('[data-testid="stMainBlockContainer"] *')) {
        if (el.children.length) continue;
        const r = el.getBoundingClientRect();
        if (r.bottom > 0 && r.top < vh && r.right > 0 && r.left < vw) n += (el.textContent || '').trim().split(/\\s+/).filter(Boolean).length;
      }
      return n; }""")
    if words < 15:
        raise ShotError(f"{what}: only {words} words visible, page looks blank or unfinished")
    must_see = (shot.in_view_mobile or shot.in_view) if mobile else shot.in_view
    if must_see:
        box = page.get_by_text(must_see).first.bounding_box()
        vh = page.viewport_size["height"]
        if not box or box["y"] < 0 or box["y"] + box["height"] > vh:
            raise ShotError(f"{what}: {must_see!r} is not fully on screen (cut off)")


def take(page: Page, base: str, shot: Shot, suffix: str) -> Path:
    what = f"{shot.name}{suffix}"
    page.goto(base + shot.path, wait_until="domcontentloaded")
    wait_text(page, shot.ready, f"{what}, opening {shot.path}")
    if shot.wait_for:
        try:
            page.locator(shot.wait_for).first.wait_for(timeout=90_000)
        except PlaywrightError:
            raise ShotError(f"{what}: {shot.wait_for!r} never appeared") from None
    wait_idle(page)
    for step in shot.steps:
        click(page, step, what)
    if shot.scroll_to:
        scroll_to_text(page, shot.scroll_to)
    else:  # some pages (Ask, with its chat box) scroll themselves; start every other shot at the top
        page.evaluate("() => { window.scrollTo(0, 0); "  # which element scrolls differs by screen size
                      "for (const el of document.querySelectorAll('*')) if (el.scrollTop > 0) el.scrollTop = 0; }")
        page.wait_for_timeout(300)
    check_not_blank_or_cut(page, shot, what, mobile=suffix == "-mobile")
    path = OUT_DIR / f"{shot.name}{suffix}.png"
    page.screenshot(path=str(path), full_page=False)
    return path


def git_commit() -> str | None:
    try:
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True)
        dirty = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        return out.stdout.strip() + ("+uncommitted changes" if dirty else "") if out.returncode == 0 else None
    except OSError:
        return None


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--base-url", default="http://localhost:8501")
    ap.add_argument("--only", nargs="*", choices=[s.name for s in SHOTS], help="take only these shots")
    ap.add_argument("--mobile", action="store_true", help=f"also save phone-size copies ({MOBILE['width']}x{MOBILE['height']})")
    ap.add_argument("--dark", action="store_true", help="also save dark-mode desktop copies (<name>-dark.png)")
    ap.add_argument("--channel", help="browser channel to use instead of Playwright's Chromium, e.g. chrome or msedge")
    args = ap.parse_args()
    base = args.base_url.rstrip("/")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    shots = [s for s in SHOTS if not args.only or s.name in args.only]
    # (file suffix, viewport, colour scheme). The app follows the device's light/dark setting.
    sizes = [("", DESKTOP, "light")] + ([("-mobile", MOBILE, "light")] if args.mobile else [])         + ([("-dark", DESKTOP, "dark")] if args.dark else [])

    saved, failed = [], []
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel=args.channel) if args.channel else p.chromium.launch()
        except PlaywrightError as e:
            hint = ("try another installed browser (--channel msedge or --channel chrome), or drop --channel "
                    "and run `python -m playwright install chromium`" if args.channel else
                    "run `python -m playwright install chromium`, or use an installed browser with "
                    "--channel msedge (built into Windows) or --channel chrome")
            print(f"could not start the browser: {e.message.splitlines()[0]}\n{hint}", file=sys.stderr)
            return 2
        for suffix, viewport, scheme in sizes:
            page = browser.new_context(viewport=viewport, device_scale_factor=1,
                                       is_mobile=suffix == "-mobile", has_touch=suffix == "-mobile",
                                       color_scheme=scheme).new_page()
            for shot in shots:
                try:
                    path = take(page, base, shot, suffix)
                    saved.append(path)
                    print(f"saved  {path.relative_to(ROOT)}")
                except (ShotError, PlaywrightError) as e:
                    msg = str(e).splitlines()[0]
                    failed.append(f"{shot.name}{suffix}: {msg}")
                    print(f"FAILED {shot.name}{suffix}: {msg}", file=sys.stderr)
            page.context.close()
        browser.close()

    if saved:
        manifest = {
            "captured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "git_commit": git_commit(),
            "base_url": base,
            "viewports": {(s.strip("-") or "desktop"): {**v, "color_scheme": c} for s, v, c in sizes},
            "files": sorted(p.name for p in saved),
        }
        manifest_path = OUT_DIR / "captured.json"
        previous = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
        if args.only and previous.get("files"):  # a partial run keeps the other files listed
            manifest["files"] = sorted(set(previous["files"]) | set(manifest["files"]))
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        print(f"wrote  {manifest_path.relative_to(ROOT)}")
    if failed:
        print(f"\n{len(failed)} shot(s) failed; the old images for those were left as they were.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
