"""Standalone pytest verifier copied into generated Harbor packages."""

import argparse
import io
import json
import os
import re
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

FEATURE_FILE = "test_taskfoundry_feature.py"


class Results:
    def __init__(self, feature_file):
        self.feature_file = feature_file
        self.feature_nodes = set()
        self.feature = {}
        self.regression = {}
        self.errors = []

    def pytest_collection_modifyitems(self, items):
        self.feature_nodes = {
            item.nodeid for item in items if item.path.resolve() == self.feature_file
        }

    def pytest_collectreport(self, report):
        if report.failed:
            self.errors.append(f"Collection failed: {report.nodeid}")

    def pytest_runtest_logreport(self, report):
        if report.nodeid in self.feature_nodes:
            results = self.feature
            node_id = report.nodeid.partition("::")[2]
        else:
            results = self.regression
            node_id = report.nodeid

        if report.when == "teardown":
            if report.failed:
                self.errors.append(f"Teardown failed: {report.nodeid}")
            return

        if report.when == "setup":
            if report.passed:
                return
            if report.failed:
                self.errors.append(f"Setup failed: {report.nodeid}")
                return

        if node_id in results:
            self.errors.append(f"Duplicate pytest result: {report.nodeid}")
        outcome = "skipped" if hasattr(report, "wasxfail") else report.outcome
        results[node_id] = outcome


def counts(results):
    return {
        **{name: sum(actual == name for actual in results.values())
           for name in ("passed", "failed", "skipped")},
        "total": len(results),
    }


def load_manifest(path):
    items = json.loads(path.read_text())
    if not isinstance(items, list) or not items or any(
        not isinstance(item, str) or not item for item in items
    ) or len(set(items)) != len(items):
        raise ValueError(f"Invalid test manifest: {path.name}")
    return items


def run(repo, tests, regression_root):
    os.chdir(regression_root)
    os.environ.pop("PYTEST_ADDOPTS", None)
    os.environ.pop("PYTEST_PLUGINS", None)
    os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    source = str(repo / "src")
    os.environ["PYTHONPATH"] = source
    os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
    sys.dont_write_bytecode = True
    sys.path.insert(0, source)
    import pytest

    feature_ids = load_manifest(tests / "fail_to_pass.json")
    prefix = f"tests/{FEATURE_FILE}::"
    if any(not node_id.startswith(prefix) for node_id in feature_ids):
        raise ValueError("Feature manifest must use canonical package node IDs")
    expected_feature = {node_id.removeprefix(prefix) for node_id in feature_ids}
    expected_regression = load_manifest(tests / "pass_to_pass.json")

    feature_file = tests / FEATURE_FILE
    results = Results(feature_file)
    exit_code = int(pytest.main([
        "-q", "-p", "no:cacheprovider", "--tb=short",
        "-c", str(regression_root / "pyproject.toml"),
        "--rootdir", str(regression_root), str(regression_root / "tests"), str(feature_file),
    ], plugins=[results]))

    if exit_code not in (0, 1):
        results.errors.append(f"pytest exited {exit_code}")
    if expected_feature != results.feature.keys():
        results.errors.append("Collected feature outcomes do not match the manifest")
    if any(outcome == "skipped" for outcome in results.feature.values()):
        results.errors.append("A required feature case was skipped")
    if not results.regression:
        results.errors.append("The upstream suite produced no results")
    for node_id in expected_regression:
        if results.regression.get(node_id) not in ("passed", "failed"):
            results.errors.append(f"Required regression produced no usable result: {node_id}")

    feature = counts(results.feature)
    regression = counts(results.regression)
    reward = None
    if not results.errors:
        reward = 0.0 if regression["failed"] else feature["passed"] / feature["total"]
    return {
        "pytest_exit": exit_code,
        "feature": feature,
        "regression": regression,
        "feature_cases": results.feature,
        "regression_manifest": {
            node_id: results.regression.get(node_id) for node_id in expected_regression
        },
        "errors": results.errors,
        "reward": reward,
    }


def candidate_import_error(repo, tests):
    """Score a candidate whose package no longer imports as a failed attempt, not an infrastructure error.

    The unchanged baseline and the reference patch always import, so this never changes NOP or
    Oracle. Without it, a syntax error left by an agent would block pytest collection and produce
    no reward, which Harbor treats as an environment crash.
    """
    source = repo / "src"
    if not (source / "click" / "__init__.py").is_file():
        return None
    env = {**os.environ, "PYTHONPATH": str(source), "PYTHONDONTWRITEBYTECODE": "1"}
    probe = subprocess.run(
        [sys.executable, "-c", "import click, click.core, click.types, click.testing"],
        capture_output=True, text=True, timeout=60, env=env, cwd=str(repo), check=False,
    )
    if probe.returncode == 0:
        return None
    lines = [line for line in probe.stderr.strip().splitlines() if line.strip()]
    detail = lines[-1] if lines else "import failed"
    prefix = f"tests/{FEATURE_FILE}::"
    feature_cases = {
        node_id.removeprefix(prefix): "failed" for node_id in load_manifest(tests / "fail_to_pass.json")
    }
    return {
        "pytest_exit": None,
        "candidate_error": f"Candidate source does not import: {detail}",
        "feature": counts(feature_cases),
        "regression": counts({}),
        "feature_cases": feature_cases,
        "regression_manifest": {},
        "errors": [],
        "reward": 0.0,
    }


def verify(repo, tests, baseline_commit):
    broken = candidate_import_error(repo, tests)
    if broken is not None:
        return broken
    if baseline_commit is None:
        return run(repo, tests, repo)
    if not re.fullmatch(r"[0-9a-f]{40}", baseline_commit):
        raise ValueError("Expected the full pinned Git commit for the regression suite")
    snapshot = subprocess.run(
        ["git", "-C", str(repo), "archive", "--format=tar", baseline_commit, "--",
         "pyproject.toml", "tests"],
        capture_output=True, timeout=20, check=False,
    )
    if snapshot.returncode != 0:
        raise ValueError("Could not load regression tests from the pinned Git commit")

    original = Path.cwd()
    with tempfile.TemporaryDirectory(prefix="taskfoundry-regressions-") as directory:
        regression_root = Path(directory).resolve()
        with tarfile.open(fileobj=io.BytesIO(snapshot.stdout), mode="r:") as archive:
            archive.extractall(regression_root, filter="data")
        try:
            return run(repo, tests, regression_root)
        finally:
            os.chdir(original)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--tests", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--baseline-commit")
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--reward", type=Path)
    args = parser.parse_args()
    args.report.parent.mkdir(parents=True, exist_ok=True)
    try:
        result = verify(args.repo.resolve(), args.tests.resolve(), args.baseline_commit)
    except (OSError, ValueError, tarfile.TarError, subprocess.TimeoutExpired) as exc:
        result = {"reward": None, "errors": [str(exc)]}
    args.report.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    # Harbor captures test output and the verifier log directory.
    print("TASKFOUNDRY_RESULT=" + json.dumps(result, sort_keys=True), flush=True)
    if result["reward"] is None:
        return 2
    if args.reward:
        args.reward.write_text(f'{result["reward"]}\n')
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
