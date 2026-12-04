#!/usr/bin/env python3
"""Capture README and deck screenshots of a finished AI factory run in the workbench."""

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from load_run import load  # noqa: E402
from record_walkthrough import RUN_ID, showcase_task  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", type=Path, default=ROOT / ".agent-run/ai-42")
    parser.add_argument("--port", type=int, default=8774)
    parser.add_argument("--out", type=Path, default=ROOT / "docs/images")
    args = parser.parse_args()
    load(args.run, RUN_ID)
    task = showcase_task(json.loads((args.run / "report.json").read_text()))
    server = subprocess.Popen([sys.executable, "-m", "taskfoundry", "serve", "--port", str(args.port)], cwd=ROOT,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        time.sleep(3)
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
            page.goto(f"http://127.0.0.1:{args.port}")
            page.evaluate("id => sessionStorage.setItem('taskfoundry.run', id)", RUN_ID)
            page.reload()
            page.locator("#floor").wait_for(state="visible")
            time.sleep(1)
            page.screenshot(path=str(args.out / "workbench.png"))
            page.locator("#floor").screenshot(path=str(args.out / "factory-floor.png"))
            page.locator(".candidate", has_text=task["title"][:40]).get_by_role("button", name="Inspect task").click()
            page.get_by_role("tab", name="How it was made").click()
            time.sleep(0.8)
            page.locator("#inspector").screenshot(path=str(args.out / "task-history.png"))
            page.get_by_role("tab", name="Validation").click()
            time.sleep(0.8)
            page.locator("#inspector").screenshot(path=str(args.out / "validation-mutants.png"))
            page.get_by_role("tab", name="Requirements").click()
            time.sleep(0.5)
            page.locator("#inspector").screenshot(path=str(args.out / "requirements.png"))
            page.get_by_role("tab", name="Package").click()
            time.sleep(0.5)
            page.locator("#inspector").screenshot(path=str(args.out / "package.png"))
            mobile = browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True)
            mobile.goto(f"http://127.0.0.1:{args.port}")
            mobile.evaluate("id => sessionStorage.setItem('taskfoundry.run', id)", RUN_ID)
            mobile.reload()
            mobile.locator("#floor").wait_for(state="visible")
            time.sleep(1)
            mobile.screenshot(path=str(args.out / "mobile.png"), full_page=False)
            browser.close()
    finally:
        server.terminate()
    print(json.dumps({"task": task["id"], "images": sorted(p.name for p in args.out.glob("*.png"))}))


if __name__ == "__main__":
    main()
