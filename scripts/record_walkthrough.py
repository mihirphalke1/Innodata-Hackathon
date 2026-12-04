#!/usr/bin/env python3
"""Record the TaskFoundry walkthrough from the real workbench, with captions and a voiceover.

The narration lives in submission/voiceover-script.md (one "## n. Title" section per scene,
with the spoken text in a blockquote). Each scene stays on screen for as long as its narration
takes to speak. Run with the workbench server stopped: the script starts its own server, starts a
real seed 42 batch with Harbor, records the start, waits for the batch to finish without
recording, then records the walkthrough of the finished batch and the evidence pages.
"""

import argparse
import html
import json
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from render_evidence import evaluation_card, variation_card  # noqa: E402

VIEW = {"width": 1440, "height": 900}
CAPTION_CSS = """
#tf-caption { position: fixed; left: 0; right: 0; bottom: 0; z-index: 99999; background: rgba(21,53,45,.96);
  color: #fff; padding: 18px 40px 20px; font: 400 22px/1.35 -apple-system, 'Helvetica Neue', Arial, sans-serif; }
#tf-caption b { display: block; font-size: 15px; letter-spacing: .08em; text-transform: uppercase; color: #a8d5bf; margin-bottom: 4px; }
"""


def parse_script(path):
    scenes = []
    for block in re.split(r"^## ", path.read_text(), flags=re.M)[1:]:
        title = block.splitlines()[0].split(". ", 1)[-1].split(" (")[0].strip()
        spoken = " ".join(
            line[1:].strip() for line in block.splitlines() if line.startswith(">")
        )
        caption = next((line.split(":", 1)[1].strip() for line in block.splitlines()
                        if line.startswith("Caption:")), title)
        scenes.append({"title": title, "text": spoken, "caption": caption})
    return scenes


def synthesize(scenes, work, voice, rate):
    for index, scene in enumerate(scenes):
        audio = work / f"voice-{index:02}.aiff"
        subprocess.run(["say", "-v", voice, "-r", str(rate), "-o", str(audio), scene["text"]], check=True)
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(audio)],
            capture_output=True, text=True, check=True,
        )
        scene["audio"] = audio
        scene["seconds"] = float(probe.stdout.strip()) + 0.8


def caption(page, scene):
    page.evaluate(
        """([css, title, text]) => {
            let style = document.getElementById('tf-caption-style');
            if (!style) { style = document.createElement('style'); style.id = 'tf-caption-style';
              style.textContent = css; document.head.appendChild(style); }
            let bar = document.getElementById('tf-caption');
            if (!bar) { bar = document.createElement('div'); bar.id = 'tf-caption'; document.body.appendChild(bar); }
            bar.innerHTML = '<b>' + title + '</b>' + text;
        }""",
        [CAPTION_CSS, html.escape(scene["title"]), html.escape(scene["caption"])],
    )


def card(page, inner, scene):
    page.set_content(
        "<!doctype html><html><head><meta charset='utf-8'></head><body style='margin:0;background:#f4f1ea'>"
        f"{inner}</body></html>"
    )
    caption(page, scene)


def title_html(heading, sub):
    return (
        "<div style='height:900px;display:flex;flex-direction:column;justify-content:center;padding:0 120px;"
        "font-family:Georgia,serif;color:#15352d'>"
        f"<div style='font-size:92px;font-weight:700'>{html.escape(heading)}</div>"
        f"<div style='font:400 30px/1.4 -apple-system,Arial,sans-serif;margin-top:18px;color:#3d5a50'>{sub}</div></div>"
    )


def terminal_html(command, lines):
    body = "<br>".join(html.escape(line) for line in lines)
    return (
        "<div style='padding:60px 80px'><div style='background:#0f1f1a;border-radius:10px;padding:34px 40px;"
        "font:20px/1.6 Menlo,monospace;color:#d7efe2;min-height:560px'>"
        f"<span style='color:#7fd1a8'>$</span> {html.escape(command)}<br><br>{body}</div></div>"
    )


def slow_scroll(page, selector, pixels, seconds):
    steps = max(1, int(seconds * 12))
    for _ in range(steps):
        page.evaluate(
            "([sel, dy]) => { const el = sel ? document.querySelector(sel) : null;"
            " (el || window).scrollBy(0, dy); }", [selector, pixels / steps])
        time.sleep(seconds / steps)


def hold(start, seconds):
    remaining = seconds - (time.monotonic() - start)
    if remaining > 0:
        time.sleep(remaining)


def wait_for_run(url, run_id, timeout=3600):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        state = json.loads(urllib.request.urlopen(f"{url}/api/runs/{run_id}", timeout=30).read())
        if state["status"] in ("completed", "failed"):
            return state
        time.sleep(10)
    raise TimeoutError("Batch did not finish")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--script", type=Path, default=ROOT / "submission/voiceover-script.md")
    parser.add_argument("--out", type=Path, default=ROOT / "submission/walkthrough.mp4")
    parser.add_argument("--silent-out", type=Path, default=ROOT / "submission/walkthrough-no-voice.mp4")
    parser.add_argument("--work", type=Path, default=ROOT / ".agent-run/walkthrough")
    parser.add_argument("--port", type=int, default=8773)
    parser.add_argument("--voice", default="Samantha")
    parser.add_argument("--rate", type=int, default=178)
    args = parser.parse_args()
    args.work.mkdir(parents=True, exist_ok=True)
    for stale in [*args.work.glob("a/*.webm"), *args.work.glob("b/*.webm")]:
        stale.unlink()
    scenes = parse_script(args.script)
    if len(scenes) != 10:
        raise SystemExit(f"Expected 10 scenes, found {len(scenes)}")
    synthesize(scenes, args.work, args.voice, args.rate)
    url = f"http://127.0.0.1:{args.port}"
    variation = json.loads((ROOT / "submission/evidence/variation.json").read_text())
    evaluation = json.loads((ROOT / "submission/evidence/agent-eval.json").read_text())
    audit = json.loads(subprocess.run(
        [sys.executable, "scripts/audit_batch.py", "submission/taskfoundry-seed-42.zip"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout)

    server = subprocess.Popen(
        [sys.executable, "-m", "taskfoundry", "serve", "--port", str(args.port)], cwd=ROOT,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    marks = []
    try:
        time.sleep(3)
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()

            # Part A: title and the real start of a seed 42 Harbor batch.
            context = browser.new_context(viewport=VIEW, bypass_csp=True, record_video_dir=str(args.work / "a"),
                                          record_video_size=VIEW)
            origin = time.monotonic()
            page = context.new_page()
            start = time.monotonic()
            card(page, title_html("TaskFoundry", "A Coding Task Factory for Click · Innodata AI Hackathon, Track 1"),
                 scenes[0])
            marks.append(("a", start - origin, scenes[0]))
            hold(start, scenes[0]["seconds"])

            start = time.monotonic()
            page.goto(url)
            caption(page, scenes[1])
            marks.append(("a", start - origin, scenes[1]))
            page.locator("#build").wait_for(state="visible")
            page.locator("#seed").fill("42")
            page.locator("#mode").select_option("harbor")
            time.sleep(1.5)
            with page.expect_response(lambda r: r.request.method == "POST" and r.url.endswith("/api/runs")) as resp:
                page.locator("#build").click()
            run_id = resp.value.json()["id"]
            caption(page, scenes[1])
            hold(start, scenes[1]["seconds"])
            context.close()
            video_a = Path(page.video.path())

            state = wait_for_run(url, run_id)
            if state["status"] != "completed":
                raise SystemExit(f"Batch failed: {state['message']}")

            # Part B: the finished batch and the evidence.
            context = browser.new_context(viewport=VIEW, bypass_csp=True, record_video_dir=str(args.work / "b"),
                                          record_video_size=VIEW)
            origin = time.monotonic()
            page = context.new_page()
            page.goto(url)
            page.evaluate("id => sessionStorage.setItem('taskfoundry.run', id)", run_id)
            page.reload()
            page.get_by_text("Batch complete").wait_for()

            start = time.monotonic()
            page.get_by_role("button", name=re.compile("Unique choice abbreviations")).click()
            page.get_by_role("tab", name="Requirements").click()
            caption(page, scenes[2])
            marks.append(("b", start - origin, scenes[2]))
            time.sleep(2)
            slow_scroll(page, None, 420, scenes[2]["seconds"] - 4)
            hold(start, scenes[2]["seconds"])

            start = time.monotonic()
            page.evaluate("window.scrollTo(0, 380)")
            page.get_by_role("tab", name="Validation").click()
            caption(page, scenes[3])
            marks.append(("b", start - origin, scenes[3]))
            time.sleep(2)
            slow_scroll(page, None, 560, scenes[3]["seconds"] - 4)
            hold(start, scenes[3]["seconds"])

            start = time.monotonic()
            page.get_by_text("Behavior mutations").scroll_into_view_if_needed()
            caption(page, scenes[4])
            marks.append(("b", start - origin, scenes[4]))
            time.sleep(scenes[4]["seconds"] * 0.55)
            page.get_by_text("Verifier log").click()
            slow_scroll(page, None, 300, 2)
            hold(start, scenes[4]["seconds"])

            start = time.monotonic()
            page.evaluate("window.scrollTo(0, 380)")
            page.get_by_role("tab", name="Package").click()
            caption(page, scenes[5])
            marks.append(("b", start - origin, scenes[5]))
            time.sleep(2)
            slow_scroll(page, None, 380, scenes[5]["seconds"] - 4)
            hold(start, scenes[5]["seconds"])

            start = time.monotonic()
            page.set_content(variation_card(variation))
            caption(page, scenes[6])
            marks.append(("b", start - origin, scenes[6]))
            hold(start, scenes[6]["seconds"])

            start = time.monotonic()
            page.set_content(evaluation_card(evaluation))
            caption(page, scenes[7])
            marks.append(("b", start - origin, scenes[7]))
            hold(start, scenes[7]["seconds"])

            start = time.monotonic()
            lines = [
                f"status            {audit['status']}",
                f"seed              {audit['seed']}",
                f"baseline_commit   {audit['baseline_commit']}",
                f"harbor_version    {audit['harbor_version']}",
                f"tasks             {audit['task_count']}",
                f"harbor_trials     {audit['harbor_trials']}",
                f"upstream_failures {audit['upstream_failures']}",
                f"feature_cases     {audit['feature_cases']}",
                f"mutants caught    {audit['full_suite_detected']}/{audit['mutants']} "
                f"(best single test: {audit['best_single_case_detected']}/{audit['mutants']})",
                f"archive_sha256    {audit['archive_sha256'][:32]}…",
            ]
            card(page, terminal_html("python3 scripts/audit_batch.py submission/taskfoundry-seed-42.zip", lines),
                 scenes[8])
            marks.append(("b", start - origin, scenes[8]))
            hold(start, scenes[8]["seconds"])

            start = time.monotonic()
            card(page, title_html("TaskFoundry", "New · solvable · graded by tests that catch almost-right code"
                                  "<br><span style='font-size:22px'>17 variants · 384 batches · NOP 0.0 / Oracle 1.0 "
                                  "in Docker · 34/34 mutants caught · 44/44 variant pairs distinct</span>"),
                 scenes[9])
            marks.append(("b", start - origin, scenes[9]))
            hold(start, scenes[9]["seconds"] + 1)
            context.close()
            video_b = Path(page.video.path())
            browser.close()
    finally:
        server.terminate()

    render(args, video_a, video_b, marks)


def render(args, video_a, video_b, marks):
    work = args.work
    # Trim each part to start at its first scene, then join.
    parts = []
    offsets = {}
    for name, video in (("a", video_a), ("b", video_b)):
        first = min(mark[1] for mark in marks if mark[0] == name)
        last = max(mark[1] + mark[2]["seconds"] for mark in marks if mark[0] == name)
        clip = work / f"part-{name}.mp4"
        subprocess.run([
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{first:.2f}", "-i", str(video),
            "-t", f"{last - first:.2f}", "-r", "30", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-pix_fmt", "yuv420p", str(clip),
        ], check=True)
        offsets[name] = (first, last - first)
        parts.append(clip)
    listing = work / "parts.txt"
    listing.write_text("".join(f"file '{part.name}'\n" for part in parts))
    silent = work / "silent.mp4"
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0",
                    "-i", str(listing), "-c", "copy", str(silent)], check=True)
    total = sum(duration for _, duration in offsets.values())

    inputs, filters = [], []
    for index, (name, at, scene) in enumerate(marks):
        start = at - offsets[name][0] + (0 if name == "a" else offsets["a"][1])
        inputs += ["-i", str(scene["audio"])]
        delay = int(max(0, start + 0.3) * 1000)
        filters.append(f"[{index + 1}:a]adelay={delay}|{delay}[v{index}]")
    mix = "".join(f"[v{i}]" for i in range(len(marks)))
    filters.append(f"{mix}amix=inputs={len(marks)}:normalize=0,apad[aout]")
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(silent), *inputs,
        "-filter_complex", ";".join(filters), "-map", "0:v", "-map", "[aout]", "-t", f"{total:.2f}",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(args.out),
    ], check=True)
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(silent), "-c", "copy",
                    "-movflags", "+faststart", str(args.silent_out)], check=True)
    print(json.dumps({"video": str(args.out), "silent": str(args.silent_out), "seconds": round(total, 1)}))


if __name__ == "__main__":
    main()
