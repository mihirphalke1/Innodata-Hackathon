"""Exercise TaskFoundry in Chromium and save evidence from the real workbench."""

import argparse
import json
import os
import re
import shutil
from pathlib import Path
from zipfile import ZipFile

from playwright.sync_api import expect, sync_playwright


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default="http://127.0.0.1:8765")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--mode", choices=("local", "harbor"), default="harbor")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--resume-run", help="Recheck and recapture a run the browser already started.")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    evidence = {}
    checks = []

    with sync_playwright() as playwright:
        chromium = os.environ.get("TASKFOUNDRY_CHROMIUM")
        chrome = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
        if chromium:
            browser = playwright.chromium.launch(executable_path=chromium)
        elif Path(playwright.chromium.executable_path).is_file():
            browser = playwright.chromium.launch()
        elif chrome.is_file() or shutil.which("google-chrome"):
            browser = playwright.chromium.launch(channel="chrome")
        else:
            browser = playwright.chromium.launch(executable_path=shutil.which("chromium"))
        desktop = browser.new_context(viewport={"width": 1440, "height": 1000})
        page = desktop.new_page()
        browser_errors = []
        page.on("pageerror", lambda error: browser_errors.append(str(error)))

        def capture(name):
            page.screenshot(path=args.out / f"{name}.png", animations="disabled")

        page.goto(args.url)
        config = page.request.get(f"{args.url}/api/config").json()
        assert config["baseline_available"]
        assert len(config["families"]) == 5
        if args.mode == "harbor":
            assert config["harbor_available"], config.get("harbor_error")
        evidence["chromium"] = browser.version
        if args.resume_run:
            run_id = args.resume_run
            page.evaluate("id => sessionStorage.setItem('taskfoundry.run', id)", run_id)
            page.reload()
        else:
            expect(page.locator("#build")).to_be_enabled(timeout=30_000)
            page.locator("#seed").fill(str(args.seed))
            page.locator("#mode").select_option(args.mode)
            capture("01-workbench")

            invalid = page.request.post(f"{args.url}/api/runs", data={"seed": -1, "harbor": False})
            assert invalid.status == 400
            blocked = page.request.post(
                f"{args.url}/api/runs", data={"seed": 0, "harbor": False},
                headers={"Origin": "https://unrelated.example"},
            )
            assert blocked.status == 403
            checks.extend(["invalid seed rejected", "cross-origin request rejected"])

            with page.expect_response(lambda response: response.request.method == "POST" and
                                      response.url.endswith("/api/runs")) as response:
                page.locator("#build").click()
            assert response.value.status == 202
            run_id = response.value.json()["id"]
            busy = page.request.post(f"{args.url}/api/runs", data={"seed": args.seed, "harbor": False})
            assert busy.status == 409
            expect(page.locator("#task-list button").first).to_be_enabled(timeout=30_000)
            expect(page.locator("#run-status")).to_have_text("Batch in progress", timeout=30_000)
            capture("02-running")
            page.reload()
            expect(page.locator("#run-status")).to_have_text("Batch in progress", timeout=30_000)
            checks.extend(["real build POST accepted", "overlapping run rejected", "run resumed after refresh"])
            print(f"Browser started run {run_id}", flush=True)
        evidence["run_id"] = run_id

        expected = "Batch complete" if args.mode == "harbor" else "Local validation complete"
        expect(page.locator("#run-status")).to_have_text(
            re.compile(r"^(Batch complete|Local validation complete|Batch stopped|Batch finished with failed checks)$"),
            timeout=900_000,
        )
        state = page.request.get(f"{args.url}/api/runs/{run_id}").json()
        (args.out / "report.json").write_text(json.dumps(state, indent=2) + "\n")
        assert state["status"] == "completed", state["message"]
        assert state["seed"] == args.seed and state["harbor"] == (args.mode == "harbor")
        expect(page.locator("#run-status")).to_have_text(expected)
        expect(page.locator("#task-list button")).to_have_count(5)
        case = page.locator("#task-list button").first
        case.click()
        expect(page.get_by_role("tabpanel", name="Requirements")).to_contain_text("help_group")
        capture("03-requirements")

        page.get_by_role("tab", name="Requirements").focus()
        page.keyboard.press("ArrowRight")
        expect(page.get_by_role("tab", name="Validation")).to_be_focused()
        expect(page.get_by_role("tabpanel", name="Validation")).to_contain_text("Expected feature failure")
        expect(page.get_by_role("tabpanel", name="Validation")).to_contain_text("Behavior mutations")
        if args.mode == "harbor":
            expect(page.get_by_role("tabpanel", name="Validation")).to_contain_text("Harbor reward 1.00")
        capture("04-validation")
        page.locator("#mutants").scroll_into_view_if_needed()
        capture("05-mutants")
        page.get_by_text("Verifier log", exact=True).click()
        expect(page.locator("#log-text")).to_contain_text("TASKFOUNDRY_RESULT=", timeout=15_000)
        page.locator("#log-text").scroll_into_view_if_needed()
        capture("06-verifier-log")
        checks.extend(["five task rows, requirements inspectable", "keyboard moves across evidence tabs",
                       "verifier log rendered"])

        page.get_by_role("tab", name="Package").click()
        expect(page.get_by_role("tabpanel", name="Package")).to_contain_text("solution/reference.patch")
        capture("07-package")
        page.locator("#task-list button").filter(has_text="Unique choice abbreviations").click()
        page.get_by_role("tab", name="Validation").click()
        page.locator("#mutants").scroll_into_view_if_needed()
        expect(page.locator("#mutants")).to_contain_text("test_ambiguous_prefix_lists_matches")
        capture("08-choice-validation")
        case.click()
        page.get_by_role("tab", name="Package").click()
        with page.expect_download() as single:
            page.get_by_role("link", name="Download task").click()
        with ZipFile(single.value.path()) as package:
            assert package.testzip() is None
            assert len(package.namelist()) == 10
        with page.expect_download() as batch:
            page.get_by_role("link", name="Download batch").click()
        batch.value.save_as(args.out / "downloaded-batch.zip")
        with ZipFile(args.out / "downloaded-batch.zip") as package:
            assert package.testzip() is None
            assert len([name for name in package.namelist() if name.endswith("/task.toml")]) == 5
            assert "report.json" in package.namelist()
        checks.append("real single and batch download archives opened successfully")

        page.set_viewport_size({"width": 390, "height": 844})
        page.reload()
        expect(page.locator("#task-list button")).to_have_count(5)
        page.locator("#task-list button").first.click()
        page.get_by_role("tab", name="Validation").click()
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
        capture("09-mobile")
        assert not browser_errors, browser_errors
        checks.extend(["mobile viewport has no horizontal page overflow", "no uncaught browser errors"])
        browser.close()

    evidence["checks"] = checks
    evidence["mode"] = args.mode
    evidence["seed"] = args.seed
    (args.out / "browser-checks.json").write_text(json.dumps(evidence, indent=2) + "\n")
    print(json.dumps(evidence, indent=2))


if __name__ == "__main__":
    main()
