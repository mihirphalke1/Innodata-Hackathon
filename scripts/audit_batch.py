#!/usr/bin/env python3
"""Check a TaskFoundry batch archive and compare its observed mutation results."""

import argparse
import hashlib
import json
import re
import sys
import tomllib
from collections import Counter
from pathlib import Path
from zipfile import BadZipFile, ZipFile

CLICK_COMMIT = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"
CLICK_REPO = "https://github.com/pallets/click.git"
CLICK_TAG = "8.5.1"
HARBOR_VERSION = "0.25.0"

FAMILIES = {
    "grouped-option-help", "option-relationships", "command-aliases",
    "choice-prefix", "envvar-delimiter",
}
TASK_FILES = {
    "environment/Dockerfile", "instruction.md", "solution/reference.patch",
    "solution/solve.sh", "task.toml", "tests/fail_to_pass.json",
    "tests/pass_to_pass.json", "tests/test.sh", "tests/test_taskfoundry_feature.py",
    "tests/verify.py",
}
FEATURE_PREFIX = "tests/test_taskfoundry_feature.py::"
VERDICT_FIELDS = ("feature", "regression", "reward")
SHA256 = re.compile("[a-f0-9]{64}")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_json(archive, path):
    return json.loads(archive.read(path))


def unique_paths(archive):
    entries = archive.infolist()
    names = {entry.filename for entry in entries}
    require(len(names) == len(entries), "Archive contains duplicate member names")
    require(sum(entry.file_size for entry in entries) <= 16 * 1024 * 1024,
            "Batch archive exceeds 16 MiB uncompressed")
    for entry in entries:
        name = entry.filename
        require(set(name.split("/")).isdisjoint({"", ".", ".."}) and "\\" not in name,
                f"Unexpected archive path: {name}")
        require(name == "report.json" or name.startswith(("tasks/", "evidence/")),
                f"Unexpected archive member: {name}")
    invalid = archive.testzip()
    require(invalid is None, f"CRC check failed for {invalid}")
    return names


def manifest_ids(archive, path, prefix):
    ids = read_json(archive, path)
    require(isinstance(ids, list) and ids and all(
        isinstance(item, str) and item.startswith(prefix) and "::" in item
        and item.split("::", 1)[1] for item in ids
    ), f"Invalid test manifest: {path}")
    require(len(ids) == len(set(ids)), f"Duplicate test identifiers: {path}")
    return ids


def verify_task_files(archive, task, seed):
    family = task["id"]
    root = f"tasks/{family}"
    files = {item["path"]: item for item in task["files"]}
    require(len(task["files"]) == len(TASK_FILES) and files.keys() == TASK_FILES,
            f"{family}: manifest does not list the ten canonical files")
    for path, entry in files.items():
        content = archive.read(f"{root}/{path}")
        require(type(entry["bytes"]) is int and entry["bytes"] == len(content)
                and entry["sha256"] == hashlib.sha256(content).hexdigest(),
                f"{family}: byte count or SHA-256 mismatch for {path}")

    config = tomllib.loads(archive.read(f"{root}/task.toml").decode())
    metadata = config["metadata"]
    expected = {
        "base_commit": CLICK_COMMIT,
        "repository": CLICK_REPO,
        "repository_tag": CLICK_TAG,
        "harbor_version": HARBOR_VERSION,
        "license": "BSD-3-Clause",
        "factory": "TaskFoundry",
        "recipe": family,
        "seed": seed,
    }
    require(all(metadata.get(key) == value for key, value in expected.items())
            and type(metadata["seed"]) is int, f"{family}: incorrect task metadata")
    require(config.get("schema_version") == "1.4"
            and config["environment"].get("network_mode") == "no-network",
            f"{family}: unexpected task schema or network mode")

    feature = manifest_ids(archive, f"{root}/tests/fail_to_pass.json", FEATURE_PREFIX)
    regression = manifest_ids(archive, f"{root}/tests/pass_to_pass.json", "tests/")
    return [node.removeprefix(FEATURE_PREFIX) for node in feature], regression


def verify_outcomes(evidence, summary, feature_ids, regression_ids, context):
    require(summary["status"] == "passed" and evidence["errors"] == [],
            f"{context}: incomplete or invalid test run")
    require(type(summary["reward"]) in (int, float)
            and all(all(type(count) is int for count in summary[field].values())
                    for field in ("feature", "regression"))
            and all(summary[field] == evidence[field] for field in VERDICT_FIELDS),
            f"{context}: reported verdict disagrees with test evidence")

    cases = evidence["feature_cases"]
    require(cases.keys() == set(feature_ids) and set(cases.values()) <= {"passed", "failed"},
            f"{context}: missing or invalid feature case verdicts")
    passed = sum(outcome == "passed" for outcome in cases.values())
    feature_counts = {
        "passed": passed, "failed": len(cases) - passed, "skipped": 0, "total": len(cases),
    }
    require(evidence["feature"] == feature_counts
            and all(type(count) is int for count in evidence["feature"].values()),
            f"{context}: feature counts do not match case verdicts")
    require(type(evidence["reward"]) in (int, float) and evidence["reward"] == passed / len(cases)
            and type(evidence["pytest_exit"]) is int
            and evidence["pytest_exit"] == int(passed != len(cases)),
            f"{context}: feature verdict does not match reward or pytest exit")

    upstream = evidence["regression"]
    require(all(type(upstream.get(key)) is int and upstream[key] >= 0
                for key in ("passed", "failed", "skipped", "total"))
            and upstream["failed"] == 0 and upstream["passed"] >= len(regression_ids)
            and upstream["passed"] + upstream["skipped"] == upstream["total"],
            f"{context}: incomplete or failing upstream regression suite")
    require(evidence["regression_manifest"] == dict.fromkeys(regression_ids, "passed"),
            f"{context}: regression manifest verdicts are incomplete")
    return cases


def verify_trials(archive, task, feature_ids, regression_ids):
    family = task["id"]
    checks = {check["id"]: check for check in task["checks"]}
    require(len(task["checks"]) == 4 and checks.keys() == {
        "local-nop", "local-oracle", "harbor-nop", "harbor-oracle",
    }, f"{family}: incomplete NOP and Oracle checks")

    harbor_trials = {}
    for source in ("local", "harbor"):
        reference_counts = None
        for agent, expected, reward in (("nop", "failed", 0.0), ("oracle", "passed", 1.0)):
            context = f"{family} {source} {agent}"
            summary = checks[f"{source}-{agent}"]
            require(summary["source"] == source, f"{context}: incorrect evidence source")
            prefix = f"evidence/{family}/{source}/{agent}"
            evidence = read_json(archive, f"{prefix}.json")
            cases = verify_outcomes(evidence, summary, feature_ids, regression_ids, context)
            require(set(cases.values()) == {expected}, f"{context}: wrong feature verdict")
            if reference_counts is not None:
                require(evidence["regression"] == reference_counts,
                        f"{context}: upstream regression counts changed since NOP")
            reference_counts = evidence["regression"]

            if source == "harbor":
                trial = evidence["trial"]
                require(trial["agent"] == agent and trial["exception_type"] is None
                        and trial["name"].startswith(f"{family}__")
                        and SHA256.fullmatch(trial["task_checksum"])
                        and type(trial["harbor_reward"]) in (int, float)
                        and trial["harbor_reward"] == reward
                        and float(archive.read(f"{prefix}-reward.txt")) == reward,
                        f"{context}: Harbor trial metadata or reward is inconsistent")
                harbor_trials[agent] = {
                    "reward": reward,
                    "upstream_passed": evidence["regression"]["passed"],
                    "task_checksum": trial["task_checksum"],
                }

    require(harbor_trials["nop"]["task_checksum"] == harbor_trials["oracle"]["task_checksum"],
            f"{family}: Harbor task checksums differ between NOP and Oracle")
    return harbor_trials, checks["local-oracle"]["regression"]


def mutation_metrics(archive, task, feature_ids, regression_ids, upstream):
    family = task["id"]
    mutants = task["mutants"]
    require(len(mutants) == 2, f"{family}: expected two linked mutation runs")
    seen = {"nop", "oracle"}
    detections = Counter()
    full = 0
    for mutant in mutants:
        name = mutant["id"]
        context = f"{family} mutation {name}"
        require(re.fullmatch("[a-z][a-z0-9_-]*", name) and name not in seen,
                f"{context}: invalid or repeated mutation identifier")
        seen.add(name)
        prefix = f"evidence/{family}/local/{name}"
        evidence = read_json(archive, f"{prefix}.json")
        cases = verify_outcomes(evidence, mutant, feature_ids, regression_ids, context)
        require(mutant["feature_cases"] == cases
                and cases.get(mutant["test_id"]) == "failed"
                and evidence["regression"] == upstream
                and archive.read(f"{prefix}.patch"),
                f"{context}: linked case did not catch the mutation with clean regressions")
        failed = [case for case in feature_ids if cases[case] == "failed"]
        detections.update(failed)
        full += bool(failed)

    first = feature_ids[0]
    best = max(feature_ids, key=detections.__getitem__)
    return {
        "mutants": len(mutants),
        "first_case": first,
        "first_case_detected": detections[first],
        "best_single_case_in_hindsight": best,
        "best_single_case_detected": detections[best],
        "full_suite_detected": full,
    }


def audit_batch(path):
    with path.open("rb") as file:
        digest = hashlib.file_digest(file, "sha256").hexdigest()
        file.seek(0)
        with ZipFile(file) as archive:
            names = unique_paths(archive)
            expected_tasks = {f"tasks/{family}/{item}" for family in FAMILIES for item in TASK_FILES}
            require({name for name in names if name.startswith("tasks/")} == expected_tasks,
                    "Archive does not contain exactly five canonical Harbor task packages")
            report = read_json(archive, "report.json")
            require(report["status"] == "completed" and report["phase"] == "complete"
                    and report["harbor"] is True and report["harbor_version"] == HARBOR_VERSION
                    and report["commit"] == CLICK_COMMIT and report["repo"] == CLICK_REPO
                    and report["tag"] == CLICK_TAG, "This is not a completed pinned Harbor batch")
            seed = report["seed"]
            require(type(seed) is int and 0 <= seed <= 2_147_483_647, "Invalid batch seed")
            runtime = read_json(archive, "evidence/harbor-runtime.json")
            require(runtime["environment"] == "docker" and runtime["harbor"] == HARBOR_VERSION
                    and runtime["docker"], "Invalid Harbor runtime evidence")

            tasks = report["tasks"]
            require(len(tasks) == len(FAMILIES) and {task["id"] for task in tasks} == FAMILIES,
                    "Report does not list exactly five distinct task families")
            families = []
            for task in tasks:
                require(task["status"] == "validated", f"{task['id']}: task was not validated")
                features, regressions = verify_task_files(archive, task, seed)
                harbor_trials, upstream = verify_trials(archive, task, features, regressions)
                families.append({
                    "id": task["id"],
                    "variation": task["variation"],
                    "feature_cases": len(features),
                    "harbor": harbor_trials,
                    **mutation_metrics(archive, task, features, regressions, upstream),
                })

    return {
        "status": "verified",
        "seed": seed,
        "archive_sha256": digest,
        "baseline_commit": CLICK_COMMIT,
        "harbor_version": HARBOR_VERSION,
        "task_count": len(families),
        "harbor_trials": 2 * len(families),
        "upstream_failures": 0,
        **{metric: sum(family[metric] for family in families) for metric in (
            "feature_cases", "mutants", "first_case_detected",
            "best_single_case_detected", "full_suite_detected",
        )},
        "families": families,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    try:
        result = audit_batch(args.archive)
    except (BadZipFile, OSError, RuntimeError, ValueError, KeyError, AttributeError, TypeError) as error:
        print(json.dumps({"status": "invalid", "error": str(error)}), file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
