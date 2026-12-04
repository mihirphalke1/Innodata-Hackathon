"""Measure whether task variants differ in behavior, not just in wording.

For every task family the factory validates each policy variant on its own
(baseline fails, reference passes, mutants are caught). It then runs a
cross-policy matrix: the reference solution of variant A is graded by the
hidden feature tests of variant B. Variation is behavioral when every
off-diagonal cell rejects the other variant's reference solution.
"""

import os
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ElementTree
from collections import Counter
from pathlib import Path

from .engine import apply_report, derive_status, fresh_task, make_checkout, patch_for, validate_task_local
from .families import FAMILY_ORDER, build, choose, combination_count, policies, policy_label
from .models import CLICK_COMMIT
from .package import apply_changes, check_baseline, package_task, write_json
from .verifier import FEATURE_FILE


def slug(policy):
    return "-".join(f"{key}-{value}".lower().replace("_", "") for key, value in policy)


def feature_outcomes(checkout, tests, scratch):
    """Run only one variant's feature tests against a candidate checkout."""
    with tempfile.TemporaryDirectory(dir=scratch) as directory:
        directory = Path(directory)
        (directory / FEATURE_FILE).write_text(tests)
        report = directory / "junit.xml"
        env = os.environ.copy()
        env.update(
            PYTHONPATH=str(checkout / "src"), PYTHONDONTWRITEBYTECODE="1",
            PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTHONHASHSEED="0",
        )
        env.pop("PYTEST_ADDOPTS", None)
        subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
             f"--junitxml={report}", FEATURE_FILE],
            cwd=directory, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            timeout=120, check=False,
        )
        if not report.is_file():
            return {}
        outcomes = {}
        for case in ElementTree.parse(report).iter("testcase"):
            tags = {child.tag for child in case}
            outcomes[case.get("name")] = (
                "failed" if tags & {"failure", "error"} else "skipped" if "skipped" in tags
                else "passed"
            )
        return outcomes


def seed_sweep(count):
    seen = Counter()
    per_family = {family: Counter() for family in FAMILY_ORDER}
    for seed in range(count):
        chosen = choose(seed)
        seen[tuple(tuple(sorted(chosen[family].items())) for family in FAMILY_ORDER)] += 1
        for family in FAMILY_ORDER:
            per_family[family][policy_label(chosen[family])] += 1
    return {
        "seeds": count,
        "distinct_batches": len(seen),
        "possible_batches": combination_count(),
        "per_family": {family: dict(sorted(values.items())) for family, values in per_family.items()},
    }


def run_variation(baseline, out, validate=True, sweep=4096, log=print):
    baseline, out = baseline.resolve(), out.resolve()
    check_baseline(baseline)
    out.mkdir(parents=True, exist_ok=False)
    scratch = out / ".scratch"
    scratch.mkdir()
    started = time.monotonic()
    families = []

    for family in FAMILY_ORDER:
        variants = [build(family, baseline, policy) for policy in policies(family)]
        entries = []
        for recipe in variants:
            name = slug(recipe.policy)
            package = out / "variants" / family / name
            patch = patch_for(baseline, recipe.changes, scratch)
            package_task(package, recipe, -1, patch)
            entry = {
                "slug": name, "policy": dict(recipe.policy), "label": policy_label(recipe.policy),
                "variation": recipe.variation, "instruction_lines": recipe.instruction.count("\n"),
                "feature_tests": len(recipe.feature_ids), "mutants": len(recipe.mutants),
            }
            if validate:
                log(f"validate {family} [{entry['label']}]")
                task = fresh_task(recipe, use_harbor=False)
                evidence = out / "evidence" / family / name
                evidence.mkdir(parents=True)

                def update(check, report, task=task):
                    apply_report(task, "local", check, report)
                    derive_status(task)

                validate_task_local(baseline, package, evidence, recipe, scratch, update)
                entry["status"] = task["status"]
                entry["checks"] = {
                    item["id"]: item["status"] for item in task["checks"] if item["source"] == "local"
                }
                entry["mutants_caught"] = sum(item["status"] == "passed" for item in task["mutants"])
            entries.append(entry)

        log(f"cross-policy matrix {family}")
        matrix = []
        for solution in variants:
            row = []
            with tempfile.TemporaryDirectory(dir=scratch) as directory:
                checkout = Path(directory) / "repo"
                make_checkout(baseline, checkout)
                apply_changes(checkout, solution.changes)
                for grader in variants:
                    outcomes = feature_outcomes(checkout, grader.feature_tests, scratch)
                    failed = sorted(name for name, result in outcomes.items() if result != "passed")
                    complete = set(outcomes) == set(grader.feature_ids)
                    row.append({
                        "solution": slug(solution.policy), "tests": slug(grader.policy),
                        "complete": complete, "failed": failed, "total": len(grader.feature_ids),
                    })
            matrix.append(row)

        size = len(variants)
        diagonal_ok = all(matrix[i][i]["complete"] and not matrix[i][i]["failed"] for i in range(size))
        off = [matrix[i][j] for i in range(size) for j in range(size) if i != j]
        distinguished = sum(cell["complete"] and bool(cell["failed"]) for cell in off)
        families.append({
            "family": family, "variants": entries, "matrix": matrix,
            "diagonal_passes": diagonal_ok,
            "pairs": len(off), "pairs_distinguished": distinguished,
        })

    scratch.rmdir()
    summary = {
        "commit": CLICK_COMMIT,
        "families": len(families),
        "variants": sum(len(item["variants"]) for item in families),
        "possible_batches": combination_count(),
        "variants_validated": sum(
            entry.get("status") == "local-only" for item in families for entry in item["variants"]
        ) if validate else None,
        "mutants_caught": sum(
            entry.get("mutants_caught", 0) for item in families for entry in item["variants"]
        ) if validate else None,
        "mutants_total": sum(entry["mutants"] for item in families for entry in item["variants"]),
        "ordered_pairs": sum(item["pairs"] for item in families),
        "ordered_pairs_distinguished": sum(item["pairs_distinguished"] for item in families),
        "all_diagonals_pass": all(item["diagonal_passes"] for item in families),
        "seed_sweep": seed_sweep(sweep),
        "elapsed_seconds": round(time.monotonic() - started, 1),
    }
    report = {"summary": summary, "families": families}
    write_json(out / "variation.json", report)
    (out / "variation.md").write_text(render_markdown(report))
    return report


def render_markdown(report):
    summary = report["summary"]
    lines = [
        "# TaskFoundry variation evidence", "",
        f"- Pinned Click commit: `{summary['commit']}`",
        f"- Task families: {summary['families']}; policy variants: {summary['variants']}; "
        f"possible five-task batches: {summary['possible_batches']}",
    ]
    if summary["variants_validated"] is not None:
        lines.append(
            f"- Variants passing baseline, reference and mutation gates: "
            f"{summary['variants_validated']}/{summary['variants']}; mutants caught: "
            f"{summary['mutants_caught']}/{summary['mutants_total']}"
        )
    lines += [
        f"- Cross-policy pairs where variant B's tests reject variant A's reference solution: "
        f"{summary['ordered_pairs_distinguished']}/{summary['ordered_pairs']}",
        f"- Every variant's reference passes its own tests: {summary['all_diagonals_pass']}",
        f"- Seed sweep 0–{summary['seed_sweep']['seeds'] - 1}: "
        f"{summary['seed_sweep']['distinct_batches']} distinct batches observed",
        "",
        "Rows are reference solutions; columns are the hidden feature tests of each variant. "
        "Cells show failing feature tests out of the total. `0/n` on the diagonal is required; "
        "a nonzero count off the diagonal shows that the two variants demand different behavior.",
    ]
    for item in report["families"]:
        names = [entry["slug"] for entry in item["variants"]]
        labels = {entry["slug"]: entry["label"] for entry in item["variants"]}
        lines += ["", f"## {item['family']}", ""]
        for index, name in enumerate(names):
            lines.append(f"- V{index + 1}: {labels[name]}")
        lines += ["", "| Solution \\ Tests | " + " | ".join(f"V{i + 1}" for i in range(len(names))) + " |",
                  "|---" * (len(names) + 1) + "|"]
        for index, row in enumerate(item["matrix"]):
            cells = [
                f"{len(cell['failed'])}/{cell['total']}" if cell["complete"] else "incomplete"
                for cell in row
            ]
            lines.append(f"| V{index + 1} | " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"
