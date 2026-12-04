"""Generate and validate one reproducible Click task batch."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from .models import CLICK_COMMIT, CLICK_REPO, CLICK_TAG, HARBOR_VERSION
from .package import (
    apply_changes, archive, canonical_patch, check_baseline, files_at, git, inventory,
    package_task, write_json,
)

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_BASELINE = ROOT / ".agent-run" / "baseline" / "click"
DEFAULT_SEED = 42

CHECKS = (
    ("nop", "Baseline · feature tests should fail"),
    ("oracle", "Reference patch · all tests should pass"),
)


def recipe_batch(baseline, seed):
    from .recipes_cli import build_recipes as cli_recipes
    from .recipes_types import build_recipes as types_recipes

    recipes = cli_recipes(baseline, seed) + types_recipes(baseline, seed)
    if len(recipes) != 5 or len({recipe.id for recipe in recipes}) != 5:
        raise ValueError("The factory must produce five distinct task families.")
    return recipes


def check_seed(seed):
    if type(seed) is not int or not 0 <= seed <= 2_147_483_647:
        raise ValueError("Use a whole seed between 0 and 2147483647.")
    return seed


def make_checkout(baseline, destination):
    subprocess.run(
        ["git", "clone", "--quiet", "--local", "--no-hardlinks", "--", str(baseline), str(destination)],
        check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )


def sanitize_local_log(log, task, checkout=None):
    text = log.read_text(errors="replace")
    locations = [(task, "[task]"), (ROOT, "[workspace]"), (Path.home(), "[home]")]
    if checkout is not None:
        locations.insert(0, (checkout, "[checkout]"))
    for path, label in locations:
        text = text.replace(str(path), label)
    log.write_text(text)


def run_check(checkout, task, evidence, key):
    report = evidence / f"{key}.json"
    log = evidence / f"{key}.log"
    env = os.environ.copy()
    env.pop("PYTEST_ADDOPTS", None)
    env.pop("PYTEST_PLUGINS", None)
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    env["PYTHONHASHSEED"] = "0"
    command = [
        sys.executable, str(task / "tests" / "verify.py"), "--repo", str(checkout),
        "--baseline-commit", CLICK_COMMIT, "--report", str(report),
    ]
    with log.open("w") as output:
        try:
            subprocess.run(
                command, cwd=checkout, stdout=output, stderr=subprocess.STDOUT,
                env=env, timeout=180, check=False,
            )
        except subprocess.TimeoutExpired:
            output.write("\nTaskFoundry: verification exceeded 180 seconds.\n")
    sanitize_local_log(log, task, checkout)
    if report.is_file():
        return json.loads(report.read_text())
    invalid = {"reward": None, "errors": ["Verifier did not emit a report. Inspect the runner log."]}
    write_json(report, invalid)
    return invalid


def patch_for(baseline, changes, scratch):
    with tempfile.TemporaryDirectory(dir=scratch) as directory:
        checkout = Path(directory) / "repo"
        make_checkout(baseline, checkout)
        apply_changes(checkout, changes)
        patch = canonical_patch(checkout)
        if not patch.strip():
            raise ValueError("Recipe emitted an empty reference or mutant patch.")
        return patch


def apply_patch(checkout, patch):
    git(checkout, "apply", "--check", str(patch))
    git(checkout, "apply", str(patch))


def validate_task_local(baseline, task, evidence, recipe, scratch, update):
    with tempfile.TemporaryDirectory(dir=scratch) as directory:
        checkout = Path(directory) / "repo"
        make_checkout(baseline, checkout)
        update("nop", run_check(checkout, task, evidence, "nop"))

    with tempfile.TemporaryDirectory(dir=scratch) as directory:
        checkout = Path(directory) / "repo"
        make_checkout(baseline, checkout)
        apply_patch(checkout, task / "solution" / "reference.patch")
        oracle = run_check(checkout, task, evidence, "oracle")
        update("oracle", oracle)

    if gate("oracle", oracle)[0] != "passed":
        for mutant in recipe.mutants:
            update(mutant.id, {"reward": None, "errors": ["Reference patch failed validation."]})
        return

    for mutant in recipe.mutants:
        with tempfile.TemporaryDirectory(dir=scratch) as directory:
            checkout = Path(directory) / "repo"
            make_checkout(baseline, checkout)
            apply_patch(checkout, task / "solution" / "reference.patch")
            apply_changes(checkout, mutant.changes)
            patch = canonical_patch(checkout)
            (evidence / f"{mutant.id}.patch").write_bytes(patch)
            result = run_check(checkout, task, evidence, mutant.id)
            update(mutant.id, result)


def gate(check, report, target=None):
    if report.get("reward") is None:
        detail = "; ".join(report.get("errors", [])) or "Verifier produced no usable result."
        return "invalid", detail
    reg = report["regression"]
    feature = report["feature"]
    if reg["failed"]:
        return "failed", f"{reg['failed']} upstream regression checks failed."
    if check == "nop":
        if feature["failed"] == feature["total"] and report["reward"] == 0.0:
            return "passed", f"All {feature['total']} feature checks failed as expected. Upstream suite passed."
        return "failed", "One or more feature checks accepted the unchanged baseline."
    if check == "oracle":
        if report["reward"] == 1.0:
            return "passed", f"All {feature['total']} feature checks and the upstream suite passed."
        return "failed", f"{feature['failed']} feature checks rejected the reference patch."
    if report["feature_cases"].get(target) == "failed":
        return "passed", f"Rejected by {target}. Upstream suite passed."
    return "failed", f"The linked feature check {target} accepted the wrong behavior."


def fresh_task(recipe, use_harbor):
    task = {
        "id": recipe.id,
        "title": recipe.title,
        "summary": recipe.summary,
        "variation": recipe.variation,
        "instruction": recipe.instruction,
        "status": "pending",
        "files": [],
        "checks": [],
        "mutants": [
            {
                "id": mutant.id, "label": mutant.label, "test_id": mutant.test_id,
                "status": "pending", "detail": "Waiting for the local reference run.",
            }
            for mutant in recipe.mutants
        ],
    }
    for source in ("local", "harbor"):
        for key, label in CHECKS:
            status = "pending" if source == "local" or use_harbor else "unavailable"
            task["checks"].append({
                "id": f"{source}-{key}",
                "label": label,
                "source": source,
                "status": status,
                "detail": "Waiting to run." if status == "pending" else "This batch runs local pytest only.",
            })
    return task


def apply_report(task, source, check, report):
    if source == "local" and check not in ("nop", "oracle"):
        entry = next(entry for entry in task["mutants"] if entry["id"] == check)
        status, detail = gate(check, report, entry["test_id"])
    else:
        entry = next(entry for entry in task["checks"] if entry["id"] == f"{source}-{check}")
        status, detail = gate(check, report)
    entry.update(status=status, detail=detail)
    for key in ("feature", "regression", "reward"):
        if key in report:
            entry[key] = report[key]
    if "feature_cases" in report and check not in ("nop", "oracle"):
        entry["feature_cases"] = report["feature_cases"]


def derive_status(task):
    entries = task["checks"] + task["mutants"]
    if any(entry["status"] in ("failed", "invalid") for entry in entries):
        task["status"] = "failed"
    elif any(entry["status"] in ("pending", "running") for entry in entries):
        task["status"] = "running"
    elif any(entry["status"] == "unavailable" for entry in entries):
        task["status"] = "local-only"
    else:
        task["status"] = "validated"


def run_batch(baseline, out, seed, with_harbor=False, on_update=None, run_id=None, generate_only=False):
    baseline, out = baseline.resolve(), out.resolve()
    check_seed(seed)
    check_baseline(baseline)
    recipes = recipe_batch(baseline, seed)
    out.mkdir(parents=True, exist_ok=False)
    scratch = out / ".scratch"
    scratch.mkdir()
    state = {
        "id": run_id or out.name,
        "seed": seed,
        "harbor": with_harbor,
        "status": "running",
        "phase": "generation",
        "message": "Generating five packages from the pinned Click checkout.",
        "repo": CLICK_REPO,
        "commit": CLICK_COMMIT,
        "tag": CLICK_TAG,
        "harbor_version": HARBOR_VERSION,
        "tasks": [fresh_task(recipe, with_harbor) for recipe in recipes],
    }

    def publish():
        partial = out / ".report.json"
        write_json(partial, state)
        partial.replace(out / "report.json")
        if on_update:
            on_update(state)

    publish()
    for recipe, task in zip(recipes, state["tasks"], strict=True):
        package = out / "tasks" / recipe.id
        patch = patch_for(baseline, recipe.changes, scratch)
        package_task(package, recipe, seed, patch)
        task["files"] = inventory(package)
        publish()

    if generate_only:
        for task in state["tasks"]:
            task["status"] = "generated"
    else:
        for recipe, task in zip(recipes, state["tasks"], strict=True):
            package = out / "tasks" / recipe.id
            evidence = out / "evidence" / recipe.id / "local"
            evidence.mkdir(parents=True)
            state.update(phase="local", message=f"Running local pytest checks for {recipe.title}.")
            task["status"] = "running"
            publish()

            def local_report(check, report):
                apply_report(task, "local", check, report)
                derive_status(task)
                publish()

            validate_task_local(baseline, package, evidence, recipe, scratch, local_report)

    if with_harbor:
        from .harbor import validate_harbor

        def harbor_report(task_id, check, report):
            task = next(item for item in state["tasks"] if item["id"] == task_id)
            apply_report(task, "harbor", check, report)
            derive_status(task)
            publish()

        state.update(phase="harbor", message="Running Harbor NOP and Oracle in Docker.")
        publish()
        validate_harbor(out, harbor_report)

    state.update(phase="packaging", message="Writing task archives and validation evidence.")
    publish()
    exports = out / "exports"
    exports.mkdir()
    for task in state["tasks"]:
        package = out / "tasks" / task["id"]
        if inventory(package) != task["files"]:
            raise ValueError(f"Validation changed the generated package {task['id']}.")
        archive(exports / f"{task['id']}.zip", package.parent, files_at(package))
        if run_id:
            task["download_url"] = f"/api/runs/{run_id}/tasks/{task['id']}/download"

    failures = any(task["status"] == "failed" for task in state["tasks"])
    state.update(
        status="failed" if failures else "completed",
        phase="complete",
        message=(
            "The batch finished with validation failures. Inspect the checks and download the evidence."
            if failures else "Five Harbor packages generated and archived." if generate_only
            else "Five packages passed all local and Harbor gates." if with_harbor
            else "Five packages passed local gates. Harbor was not run."
        ),
    )
    if run_id:
        state["download_url"] = f"/api/runs/{run_id}/download"
    write_json(out / "report.json", state)
    archive(
        exports / "taskfoundry-batch.zip", out,
        [out / "report.json", *files_at(out / "tasks"), *files_at(out / "evidence")],
    )
    scratch.rmdir()
    publish()
    return state
