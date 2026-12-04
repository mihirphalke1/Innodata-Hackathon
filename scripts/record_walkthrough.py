#!/usr/bin/env python3
"""Record the silent TaskFoundry walkthrough from the real workbench.

The scenes, captions and durations come from submission/demo-script.md ("## n. Title"
sections with "Duration:" and "Caption:" lines). Values written as {name} are filled from the
recorded AI run, so captions always match the evidence. The video has no audio track.

Part A records the start of a live AI factory run (or the recorded replay when no model key is
set). Part B opens the finished showcase run and the evidence pages. Stop any running workbench
first: the script starts its own server.
"""

import argparse
import html
import json
import re
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from load_run import load  # noqa: E402
from render_evidence import evaluation_card, variation_card  # noqa: E402

VIEW = {"width": 1440, "height": 900}
RUN_ID = "a1f0c7000042"
INK, PAPER, MUTED = "#15352d", "#f4f1ea", "#3d5a50"
CAPTION_CSS = """
#tf-caption { position: fixed; left: 0; right: 0; bottom: 0; z-index: 99999; background: rgba(21,53,45,.96);
  color: #fff; padding: 18px 48px 22px; font: 400 22px/1.4 -apple-system, 'Helvetica Neue', Arial, sans-serif; }
#tf-caption b { display: block; font-size: 14px; letter-spacing: .1em; text-transform: uppercase; color: #a8d5bf;
  margin-bottom: 6px; }
#tf-caption i { font-style: normal; color: #a8d5bf; float: right; font-size: 14px; letter-spacing: .08em; }
"""


def parse_script(path):
    scenes = []
    for block in re.split(r"^## ", path.read_text(), flags=re.M)[1:]:
        lines = block.splitlines()
        field = {line.split(":", 1)[0]: line.split(":", 1)[1].strip() for line in lines if ":" in line}
        scenes.append({"title": lines[0].split(". ", 1)[-1].strip(), "caption": field.get("Caption", ""),
                       "seconds": float(field.get("Duration", 8))})
    return scenes


def caption(page, scene, number, total):
    page.evaluate(
        """([css, title, text, step]) => {
            let style = document.getElementById('tf-caption-style');
            if (!style) { style = document.createElement('style'); style.id = 'tf-caption-style';
              style.textContent = css; document.head.appendChild(style); }
            let bar = document.getElementById('tf-caption');
            if (!bar) { bar = document.createElement('div'); bar.id = 'tf-caption'; document.body.appendChild(bar); }
            bar.innerHTML = '<i>' + step + '</i><b>' + title + '</b>' + text;
            document.body.style.paddingBottom = '140px';
        }""",
        [CAPTION_CSS, html.escape(scene["title"]), html.escape(scene["caption"]), f"{number} / {total}"],
    )


def card_html(inner):
    return ("<!doctype html><html><head><meta charset='utf-8'></head>"
            f"<body style='margin:0;background:{PAPER}'>{inner}</body></html>")


def title_html(heading, sub, foot=""):
    return card_html(
        f"<div style='height:760px;display:flex;flex-direction:column;justify-content:center;padding:0 120px;"
        f"font-family:Georgia,serif;color:{INK}'>"
        f"<div style='font-size:96px;font-weight:700;letter-spacing:-1px'>{html.escape(heading)}</div>"
        f"<div style='font:400 30px/1.45 -apple-system,Arial,sans-serif;margin-top:20px;color:{MUTED}'>{sub}</div>"
        f"<div style='font:400 20px/1.5 -apple-system,Arial,sans-serif;margin-top:36px;color:{MUTED}'>{foot}</div>"
        "</div>")


def problem_html():
    parts = [("instruction.md", "What to build, in plain language"),
             ("Reference solution", "Proves the task is solvable"),
             ("Hidden tests", "Score any attempt from 0 to 1"),
             ("Sealed environment", "Docker image, network off")]
    cells = "".join(
        f"<div style='border:2px solid {INK};border-radius:8px;padding:26px 28px;background:#fff'>"
        f"<div style='font:600 26px Georgia,serif;color:{INK}'>{html.escape(a)}</div>"
        f"<div style='font:400 20px/1.4 -apple-system,Arial,sans-serif;color:{MUTED};margin-top:8px'>{html.escape(b)}"
        "</div></div>" for a, b in parts)
    return card_html(
        f"<div style='padding:110px 120px;color:{INK}'><div style='font:700 54px Georgia,serif'>One coding task = four parts"
        f"</div><div style='display:grid;grid-template-columns:repeat(4,1fr);gap:22px;margin-top:54px'>{cells}</div>"
        f"<div style='font:400 24px/1.5 -apple-system,Arial,sans-serif;color:{MUTED};margin-top:46px'>"
        "If a single test is wrong, every agent scored on that task is scored wrongly.</div></div>")


def terminal_html(blocks):
    body = ""
    for command, lines in blocks:
        body += (f"<span style='color:#7fd1a8'>$</span> {html.escape(command)}<br>"
                 + "<br>".join(html.escape(line) for line in lines) + "<br><br>")
    return card_html(
        "<div style='padding:56px 80px'><div style='background:#0f1f1a;border-radius:10px;padding:34px 40px;"
        f"font:19px/1.6 Menlo,monospace;color:#d7efe2;min-height:560px'>{body}</div></div>")


def slow_scroll(page, pixels, seconds):
    steps = max(1, int(seconds * 12))
    for _ in range(steps):
        page.evaluate("dy => window.scrollBy(0, dy)", pixels / steps)
        time.sleep(seconds / steps)


def scroll_to(page, selector, offset=90):
    page.evaluate("([sel, off]) => { const el = document.querySelector(sel);"
                  " window.scrollTo({top: el.getBoundingClientRect().top + window.scrollY - off}); }",
                  [selector, offset])


def hold(start, seconds):
    remaining = seconds - (time.monotonic() - start)
    if remaining > 0:
        time.sleep(remaining)


def values(report, task):
    stats = report["stats"]
    upstream = next(c["regression"]["passed"] for c in task["checks"] if c["id"] == "local-oracle")
    return {"seed": report["seed"], "proposed": stats["proposed"], "accepted": stats["accepted"],
            "rejected": stats["rejected"], "repairs": stats["repairs"], "calls": stats["model_calls"],
            "minutes": round(stats["elapsed_seconds"] / 60), "task_title": task["title"],
            "upstream": f"{upstream:,}"}


def showcase_task(report):
    """An accepted task that needed a repair, so the history shows the loop."""
    by_id = {c["id"]: c for c in report["candidates"]}
    repaired = [t for t in report["tasks"]
                if any(e["step"] == "failed-gates" for e in by_id.get(t.get("candidate"), {}).get("log", []))]
    return (repaired or report["tasks"])[0]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--script", type=Path, default=ROOT / "submission/demo-script.md")
    parser.add_argument("--run", type=Path, default=ROOT / ".agent-run/ai-42",
                        help="Finished AI factory output folder to show in part B.")
    parser.add_argument("--out", type=Path, default=ROOT / "submission/walkthrough.mp4")
    parser.add_argument("--work", type=Path, default=ROOT / ".agent-run/walkthrough")
    parser.add_argument("--port", type=int, default=8773)
    parser.add_argument("--live-seed", type=int, default=7)
    args = parser.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    for stale in [*args.work.glob("a/*.webm"), *args.work.glob("b/*.webm")]:
        stale.unlink()

    scenes = parse_script(args.script)
    if len(scenes) != 16:
        raise SystemExit(f"Expected 16 scenes, found {len(scenes)}")
    load(args.run, RUN_ID)
    report = json.loads((args.run / "report.json").read_text())
    task = showcase_task(report)
    fill = values(report, task)
    for scene in scenes:
        scene["caption"] = scene["caption"].format(**fill)
    variation = json.loads((ROOT / "submission/evidence/variation.json").read_text())
    evaluation = json.loads((ROOT / "submission/evidence/agent-eval.json").read_text())
    replay = json.loads((ROOT / "submission/evidence/ai-replay.json").read_text())
    total = len(scenes)
    url = f"http://127.0.0.1:{args.port}"

    server = subprocess.Popen([sys.executable, "-m", "taskfoundry", "serve", "--port", str(args.port)], cwd=ROOT,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    marks = []

    def scene(page, index, part, origin):
        start = time.monotonic()
        caption(page, scenes[index], index + 1, total)
        marks.append((part, start - origin, scenes[index]))
        return start

    try:
        time.sleep(3)
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()

            # Part A: title, problem, and the start of a live factory run.
            context = browser.new_context(viewport=VIEW, bypass_csp=True, record_video_dir=str(args.work / "a"),
                                          record_video_size=VIEW)
            origin = time.monotonic()
            page = context.new_page()
            page.set_content(title_html("TaskFoundry", "An automated Coding Task Factory",
                                        "Innodata AI Hackathon · Track 1 · Coding Task Factory"))
            start = scene(page, 0, "a", origin)
            hold(start, scenes[0]["seconds"])

            page.set_content(problem_html())
            start = scene(page, 1, "a", origin)
            hold(start, scenes[1]["seconds"])

            page.goto(url)
            page.locator("#engine-ai").wait_for(state="attached")
            page.wait_for_function("!document.querySelector('#engine-ai').disabled")
            start = scene(page, 2, "a", origin)
            page.locator("#engine-ai").check()
            time.sleep(1.2)
            if not page.locator("#seed").is_disabled():
                page.locator("#seed").fill(str(args.live_seed))
            page.locator("#target").fill("5")
            page.locator("#mode").select_option("harbor")
            caption(page, scenes[2], 3, total)
            hold(start, scenes[2]["seconds"] - 1.5)
            page.locator("#build").click()
            hold(start, scenes[2]["seconds"])

            start = scene(page, 3, "a", origin)
            time.sleep(4)
            page.locator("#floor").scroll_into_view_if_needed()
            scroll_to(page, "#pipeline", 40)
            hold(start, scenes[3]["seconds"] * 0.45)
            scroll_to(page, "#floor", 40)
            hold(start, scenes[3]["seconds"])
            context.close()
            video_a = Path(page.video.path())

            # Part B: the finished showcase run and the evidence.
            context = browser.new_context(viewport=VIEW, bypass_csp=True, record_video_dir=str(args.work / "b"),
                                          record_video_size=VIEW)
            origin = time.monotonic()
            page = context.new_page()
            page.goto(url)
            page.evaluate("id => sessionStorage.setItem('taskfoundry.run', id)", RUN_ID)
            page.reload()
            page.locator("#floor").wait_for(state="visible")
            time.sleep(1)

            scroll_to(page, "#floor", 30)
            start = scene(page, 4, "b", origin)
            hold(start, scenes[4]["seconds"])

            rejected = page.locator(".candidate[data-status='rejected']").first
            start = scene(page, 5, "b", origin)
            if rejected.count():
                rejected.scroll_into_view_if_needed()
                page.evaluate("window.scrollBy(0, 120)")
            slow_scroll(page, 260, scenes[5]["seconds"] - 3)
            hold(start, scenes[5]["seconds"])

            start = scene(page, 6, "b", origin)
            page.locator(".candidate", has_text=task["title"][:40]).get_by_role("button", name="Inspect task").click()
            time.sleep(1.2)
            page.get_by_role("tab", name="Requirements").click()
            scroll_to(page, "#inspector", 30)
            time.sleep(2.5)
            slow_scroll(page, 340, scenes[6]["seconds"] - 5)
            hold(start, scenes[6]["seconds"])

            start = scene(page, 7, "b", origin)
            page.get_by_role("tab", name="How it was made").click()
            scroll_to(page, "#inspector", 30)
            time.sleep(2.5)
            slow_scroll(page, 420, scenes[7]["seconds"] - 4)
            hold(start, scenes[7]["seconds"])

            start = scene(page, 8, "b", origin)
            page.get_by_role("tab", name="Validation").click()
            scroll_to(page, "#inspector", 30)
            time.sleep(2.5)
            slow_scroll(page, 360, scenes[8]["seconds"] - 4)
            hold(start, scenes[8]["seconds"])

            start = scene(page, 9, "b", origin)
            scroll_to(page, "#charter", 110)
            time.sleep(3)
            slow_scroll(page, 220, scenes[9]["seconds"] - 5)
            hold(start, scenes[9]["seconds"])

            start = scene(page, 10, "b", origin)
            scroll_to(page, "#mutants", 120)
            hold(start, scenes[10]["seconds"])

            start = scene(page, 11, "b", origin)
            page.get_by_role("tab", name="Package").click()
            scroll_to(page, "#inspector", 30)
            time.sleep(2)
            slow_scroll(page, 300, scenes[11]["seconds"] - 4)
            hold(start, scenes[11]["seconds"])

            page.set_content(variation_card(variation))
            start = scene(page, 12, "b", origin)
            hold(start, scenes[12]["seconds"])

            page.set_content(evaluation_card(evaluation))
            start = scene(page, 13, "b", origin)
            hold(start, scenes[13]["seconds"])

            page.set_content(terminal_html([
                ("docker build -t taskfoundry . && docker run --rm taskfoundry", [
                    f"status                               {replay['status']}",
                    f"model calls served from the ledger   {replay['model_calls']}",
                    f"tasks rebuilt, every gate re-run     {replay['tasks']}",
                    f"byte-identical task archives         {replay['identical']}/{replay['expected']}",
                    f"prompt drift (none accepted)         {replay.get('prompt_drift', 0)}",
                 ]),
                ("python3 scripts/audit_batch.py submission/taskfoundry-seed-42.zip",
                 ["status            ok · hashes, base commit, Harbor rewards and mutants checked"]),
            ]))
            start = scene(page, 14, "b", origin)
            hold(start, scenes[14]["seconds"])

            page.set_content(title_html(
                "TaskFoundry", "Automated · verified · reproducible coding tasks",
                f"{fill['proposed']} proposals → {fill['accepted']} proven tasks · NOP 0.0 / Oracle 1.0 in Docker · "
                "every mutant caught<br><br><b style='color:#15352d'>Mihir Phalke · Aakanksha Singh</b>"
                "<br>K. J. Somaiya College of Engineering, Mumbai"))
            start = scene(page, 15, "b", origin)
            hold(start, scenes[15]["seconds"] + 0.5)
            context.close()
            video_b = Path(page.video.path())
            browser.close()
    finally:
        server.terminate()

    render(args, video_a, video_b, marks)


def render(args, video_a, video_b, marks):
    work = args.work
    parts = []
    for name, video in (("a", video_a), ("b", video_b)):
        first = min(mark[1] for mark in marks if mark[0] == name)
        last = max(mark[1] + mark[2]["seconds"] for mark in marks if mark[0] == name)
        clip = work / f"part-{name}.mp4"
        subprocess.run([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{first:.2f}", "-i", str(video),
            "-t", f"{last - first:.2f}", "-r", "30", "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-pix_fmt", "yuv420p", str(clip),
        ], check=True)
        parts.append(clip)
    listing = work / "parts.txt"
    listing.write_text("".join(f"file '{part.name}'\n" for part in parts))
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0",
                    "-i", str(listing), "-an", "-c", "copy", "-movflags", "+faststart", str(args.out)], check=True)
    seconds = float(subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(args.out)],
        capture_output=True, text=True, check=True).stdout.strip())
    print(json.dumps({"video": str(args.out), "seconds": round(seconds, 1), "audio": False}))


if __name__ == "__main__":
    main()
