import json
import subprocess
import sys
import tomllib
from pathlib import Path
from zipfile import ZipFile

import pytest

from taskfoundry.engine import DEFAULT_BASELINE, check_seed, gate, make_checkout, run_batch, run_check
from taskfoundry.models import CLICK_COMMIT
from taskfoundry.package import VERIFIER, check_baseline
from taskfoundry.verifier import FEATURE_FILE, counts, load_manifest


def test_seed_validation_rejects_bool_float_and_negative():
    assert check_seed(0) == 0
    assert check_seed(2_147_483_647) == 2_147_483_647
    for seed in (True, 1.5, -1, 2_147_483_648, "42", None):
        with pytest.raises(ValueError):
            check_seed(seed)


def result(cases, regressions, reward):
    return {
        "feature_cases": cases, "feature": counts(cases),
        "regression": counts(regressions), "reward": reward,
    }


def test_validity_distinguishes_expected_failure_from_infrastructure_and_regression():
    nop = result({"test_new": "failed"}, {"test_existing": "passed"}, 0.0)
    assert gate("nop", nop)[0] == "passed"
    assert gate("oracle", nop)[0] == "failed"
    assert gate("mutation", nop, "test_new")[0] == "passed"
    assert gate("mutation", nop, "test_different")[0] == "failed"

    regression = result({"test_new": "failed"}, {"test_existing": "failed"}, 0.0)
    assert gate("nop", regression)[0] == "failed"
    assert gate("nop", {"reward": None, "errors": ["Collection failed"]})[0] == "invalid"


def test_manifest_requires_unique_real_node_ids(tmp_path):
    manifest = tmp_path / "tests.json"
    manifest.write_text(json.dumps(["tests/test_local.py::test_foo"]))
    assert load_manifest(manifest) == ["tests/test_local.py::test_foo"]
    manifest.write_text(json.dumps(["test_foo", "test_foo"]))
    with pytest.raises(ValueError):
        load_manifest(manifest)


def test_staged_feature_failures_are_distinct_from_upstream_and_setup(tmp_path):
    repo = tmp_path / "upstream"
    upstream = repo / "tests"
    upstream.mkdir(parents=True)
    (repo / "pyproject.toml").write_text('[tool.pytest.ini_options]\naddopts = "-m \'not stress\'"\n')
    (upstream / "test_original.py").write_text("def test_existing():\n    assert True\n")
    stage = tmp_path / "staged"
    stage.mkdir()
    (stage / "fail_to_pass.json").write_text(json.dumps([f"tests/{FEATURE_FILE}::test_new"]))
    (stage / "pass_to_pass.json").write_text(json.dumps(["tests/test_original.py::test_existing"]))
    source = stage / FEATURE_FILE
    report = tmp_path / "report.json"
    reward = tmp_path / "reward.txt"
    command = [sys.executable, str(VERIFIER), "--repo", str(repo), "--tests", str(stage),
               "--report", str(report), "--reward", str(reward)]

    source.write_text("def test_new():\n    assert False\n")
    checked = subprocess.run(command, capture_output=True, check=False, text=True)
    evidence = json.loads(report.read_text())
    assert checked.returncode == 0, checked.stdout
    assert evidence["feature_cases"] == {"test_new": "failed"}
    assert evidence["regression"]["passed"] == 1
    assert reward.read_text().strip() == "0.0"
    assert not list(stage.rglob("*.pyc"))

    reward.unlink()
    source.write_text("def setup_function():\n    raise RuntimeError('setup')\n\ndef test_new():\n    assert False\n")
    checked = subprocess.run(command, capture_output=True, check=False, text=True)
    assert checked.returncode == 2, checked.stdout
    assert json.loads(report.read_text())["reward"] is None
    assert not reward.exists()


@pytest.mark.skipif(not (DEFAULT_BASELINE / ".git").exists(), reason="Fetch the pinned Click baseline first")
def test_generation_reproducibility_and_harbor_package_layout(tmp_path, monkeypatch):
    a, b, alternative = (tmp_path / name for name in ("first", "repeat", "alternative"))
    baseline_commit = subprocess.check_output(
        ["git", "-C", str(DEFAULT_BASELINE), "rev-parse", "HEAD"], text=True,
    ).strip()
    assert baseline_commit == CLICK_COMMIT
    first = run_batch(DEFAULT_BASELINE, a, 42, generate_only=True)
    settings = {
        "color.ui": "always", "diff.noprefix": "true", "diff.context": "8",
        "diff.algorithm": "patience", "core.abbrev": "12",
    }
    monkeypatch.setenv("GIT_CONFIG_COUNT", str(len(settings)))
    for index, (key, value) in enumerate(settings.items()):
        monkeypatch.setenv(f"GIT_CONFIG_KEY_{index}", key)
        monkeypatch.setenv(f"GIT_CONFIG_VALUE_{index}", value)
    repeated = run_batch(DEFAULT_BASELINE, b, 42, generate_only=True)
    alternate = run_batch(DEFAULT_BASELINE, alternative, 3, generate_only=True)

    assert len(first["tasks"]) == 5
    assert len({task["id"] for task in first["tasks"]}) == 5
    assert [task["files"] for task in first["tasks"]] == [task["files"] for task in repeated["tasks"]]
    assert any(left["instruction"] != right["instruction"]
               for left, right in zip(first["tasks"], alternate["tasks"], strict=True))

    required = {
        "instruction.md", "task.toml", "environment/Dockerfile", "solution/solve.sh",
        "solution/reference.patch", "tests/test.sh", "tests/verify.py",
        "tests/test_taskfoundry_feature.py", "tests/fail_to_pass.json", "tests/pass_to_pass.json",
    }
    for task in first["tasks"]:
        directory = a / "tasks" / task["id"]
        config = tomllib.loads((directory / "task.toml").read_text())
        assert config["metadata"]["base_commit"] == CLICK_COMMIT
        assert config["metadata"]["license"] == "BSD-3-Clause"
        assert {file["path"] for file in task["files"]} == required
        archive = a / "exports" / f"{task['id']}.zip"
        assert archive.read_bytes() == (b / "exports" / archive.name).read_bytes()
        with ZipFile(archive) as exported:
            assert {Path(name).relative_to(task["id"]).as_posix() for name in exported.namelist()} == required


@pytest.mark.skipif(not (DEFAULT_BASELINE / ".git").exists(), reason="Fetch the pinned Click baseline first")
def test_run_uses_pinned_regression_tests_and_config(tmp_path, monkeypatch):
    checkout = tmp_path / "candidate"
    make_checkout(DEFAULT_BASELINE, checkout)
    (checkout / "extra.txt").write_text("untracked fixture\n")
    monkeypatch.setenv("GIT_CONFIG_COUNT", "1")
    monkeypatch.setenv("GIT_CONFIG_KEY_0", "status.showUntrackedFiles")
    monkeypatch.setenv("GIT_CONFIG_VALUE_0", "no")
    with pytest.raises(ValueError, match="untracked files"):
        check_baseline(checkout)

    run_batch(DEFAULT_BASELINE, tmp_path / "batch", 42, generate_only=True)
    (checkout / "pyproject.toml").write_text("deliberately invalid configuration\n")
    (checkout / "tests" / "test_utils" / "test__expand_args.py").write_text(
        "def test_expand_args():\n    assert False\n"
    )
    evidence = tmp_path / "evidence"
    evidence.mkdir()
    report = run_check(checkout, tmp_path / "batch" / "tasks" / "choice-prefix", evidence, "nop")
    assert gate("nop", report)[0] == "passed", report


def test_candidate_that_does_not_import_scores_zero_not_invalid(tmp_path):
    repo = tmp_path / "candidate"
    (repo / "src" / "click").mkdir(parents=True)
    (repo / "src" / "click" / "__init__.py").write_text("def broken(:\n")
    stage = tmp_path / "staged"
    stage.mkdir()
    (stage / "fail_to_pass.json").write_text(json.dumps([f"tests/{FEATURE_FILE}::test_new"]))
    (stage / "pass_to_pass.json").write_text(json.dumps(["tests/test_original.py::test_existing"]))
    (stage / FEATURE_FILE).write_text("def test_new():\n    assert True\n")
    report, reward = tmp_path / "report.json", tmp_path / "reward.txt"
    checked = subprocess.run(
        [sys.executable, str(VERIFIER), "--repo", str(repo), "--tests", str(stage),
         "--report", str(report), "--reward", str(reward)],
        capture_output=True, check=False, text=True,
    )
    evidence = json.loads(report.read_text())
    assert checked.returncode == 0, checked.stdout
    assert evidence["reward"] == 0.0
    assert evidence["feature_cases"] == {"test_new": "failed"}
    assert "SyntaxError" in evidence["candidate_error"]
    assert reward.read_text().strip() == "0.0"
