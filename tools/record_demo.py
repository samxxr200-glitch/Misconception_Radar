"""Record a real walkthrough of the running app (Edge via Playwright) for the submission video.

Usage:  python tools/record_demo.py --url http://localhost:8501 --sheets 4 --out .tmp/video
Writes the raw .webm plus events.json (seconds since start of each step) so make_video.py
can speed up the waiting-for-the-model parts and label them honestly.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
W, H = 1440, 900


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://localhost:8501")
    ap.add_argument("--sheets", type=int, default=4)
    ap.add_argument("--out", default=str(ROOT / ".tmp" / "video"))
    ap.add_argument("--reteach", action="store_true", help="also draft reteach activities")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    sheets = sorted((ROOT / "data" / "synthetic").glob("*.jpg"))[: a.sheets]

    events, t0 = [], None

    def mark(name):
        events.append({"event": name, "t": round(time.time() - t0, 2)})
        page.screenshot(path=str(out / f"shot_{len(events):02d}_{name}.png"))
        print(f"{events[-1]['t']:8.1f}s  {name}", flush=True)

    # Streamlit scrolls an inner panel, not the window, so scroll the largest scrollable element via JS.
    SCROLL_JS = """px => { const c=[...document.querySelectorAll('*')].filter(e=>{const s=getComputedStyle(e);
        return /(auto|scroll)/.test(s.overflowY) && e.scrollHeight>e.clientHeight+10});
        const el=c.sort((a,b)=>b.clientHeight-a.clientHeight)[0]||document.scrollingElement;
        el.scrollBy({top:px,behavior:'smooth'}); }"""
    GOTO_JS = """t => { const els=[...document.querySelectorAll('h1,h2,h3,h4,h5,p,span,button,summary,label')]
        .filter(e=>e.textContent.trim().startsWith(t)); const e=els[els.length-1];
        if(e){ e.scrollIntoView({behavior:'smooth',block:'start'}); return true;} return false; }"""

    def scroll(px, steps=1, pause=0):
        page.evaluate(SCROLL_JS, px)
        time.sleep(1.2)

    def goto(text):
        ok = page.evaluate(GOTO_JS, text)
        time.sleep(1.5)
        if not ok:
            print("  (heading not found:", text, ")")

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)
        ctx = browser.new_context(viewport={"width": W, "height": H},
                                  record_video_dir=str(out), record_video_size={"width": W, "height": H})
        page = ctx.new_page()
        t0 = time.time()
        page.goto(a.url)
        page.get_by_text("Misconception Radar", exact=False).first.wait_for(timeout=60000)
        page.get_by_text("click to view key").wait_for(timeout=60000)
        time.sleep(3)
        mark("loaded")

        # show the answer key
        page.get_by_text("click to view key").click()
        time.sleep(4)
        scroll(450)
        time.sleep(3)
        page.get_by_text("click to view key").click()
        mark("answer_key")

        # upload sheets
        page.locator("input[type=file]").nth(1).set_input_files([str(s) for s in sheets])
        time.sleep(5)
        scroll(400)
        time.sleep(3)
        mark("uploaded")

        page.get_by_role("button", name="Analyse class").click()
        mark("analyse_start")
        page.get_by_text("4 · Class report").first.wait_for(timeout=60 * 60 * 1000)
        time.sleep(2)
        mark("analyse_done")

        # review table
        goto("3 · Check")
        time.sleep(6)
        mark("review")
        # report
        goto("4 · Class report")
        time.sleep(5)
        for _ in range(4):
            scroll(350)
            time.sleep(3.5)
        mark("report")

        if a.reteach:
            btn = page.get_by_role("button", name="Draft 10-minute reteach activities").last
            goto("5 · What to do")
            time.sleep(1)
            btn.click()
            mark("reteach_start")
            # finish on either the activities or an error alert (e.g. rate limit) - never hang
            done = page.get_by_text("Quick check").or_(page.get_by_text("rate-limited")).first
            done.wait_for(timeout=10 * 60 * 1000)
            time.sleep(2)
            mark("reteach_done")
            goto("5 · What to do")
            time.sleep(3)
            for _ in range(6):
                scroll(350)
                time.sleep(3.5)
            mark("reteach_shown")

        # model usage
        exp = page.get_by_text("Model usage (latency, tokens, cost)").last
        goto("Model usage")
        exp.click()
        time.sleep(2)
        scroll(400)
        time.sleep(5)
        mark("end")

        video_path = page.video.path()
        ctx.close()
        browser.close()

    (out / "events.json").write_text(json.dumps({"video": str(video_path), "events": events}, indent=2))
    print("video:", video_path)


if __name__ == "__main__":
    main()
