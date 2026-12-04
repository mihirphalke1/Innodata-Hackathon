import json

import pytest

from taskfoundry import ai_factory
from taskfoundry.ai_factory import Rejected, apply_edits, run_factory
from taskfoundry.ai_factory import test_ids as collect_test_ids
from taskfoundry.engine import DEFAULT_BASELINE
from taskfoundry.llm import QuotaExhausted, ReplayClient, parse_json, prompt_hash, retry_after

ANCHOR = "    @property\n    def stdout(self) -> str:"
FEATURE = '''    @property
    def output_lines(self) -> list[str]:
        """The terminal output split into lines."""
        return self.output.splitlines()

'''
TESTS = '''import click
from click.testing import CliRunner


def _run(callback):
    return CliRunner().invoke(click.command()(callback))


def test_output_lines_basic():
    result = _run(lambda: (click.echo("a"), click.echo("b")))
    assert result.output_lines == ["a", "b"]


def test_output_lines_empty():
    assert _run(lambda: None).output_lines == []


def test_output_lines_include_stderr():
    result = _run(lambda: (click.echo("a"), click.echo("b", err=True)))
    assert result.output_lines == ["a", "b"]


def test_output_lines_is_list():
    assert isinstance(_run(lambda: click.echo("x")).output_lines, list)
'''


def draft(tests=TESTS):
    return {
        "title": "Add output_lines to CliRunner results",
        "summary": "Expose the captured output as a list of lines.",
        "instruction": "# Add output_lines to CliRunner results\n\nCLI authors split test output by hand.\n\n"
                       "## Requirements\n1. Add a read-only property `output_lines` to `click.testing.Result`.\n"
                       "2. It returns `output.splitlines()`: a list of lines without line endings, "
                       "including standard error, and an empty list when nothing was printed.\n",
        "edits": [{"path": "src/click/testing.py", "search": ANCHOR, "replace": FEATURE + ANCHOR}],
        "tests": tests,
        "mutants": [
            {"id": "keeps-trailing-empty-line", "label": "Split on newline characters", "test_id": "test_output_lines_basic",
             "edits": [{"path": "src/click/testing.py", "search": "return self.output.splitlines()",
                        "replace": 'return self.output.split("\\n")'}]},
            {"id": "stdout-only", "label": "Ignore standard error", "test_id": "test_output_lines_include_stderr",
             "edits": [{"path": "src/click/testing.py", "search": "return self.output.splitlines()",
                        "replace": "return self.stdout.splitlines()"}]},
        ],
    }


class ScriptedModel:
    """Stands in for the model: proposes once, authors a flawed task, then repairs it."""

    model = "scripted/test"

    def __init__(self):
        self.usage = {"calls": 0, "input_tokens": 0, "output_tokens": 0}
        self.authored = 0

    def complete(self, system, prompt, temperature=0.2, max_tokens=0):
        self.usage["calls"] += 1
        if prompt.startswith("Propose ONE"):
            answer = {"title": "Add output_lines to CliRunner results", "summary": "Lines of output.",
                      "rules": ["list of lines", "includes stderr", "empty list"], "files": ["src/click/testing.py"]}
        elif prompt.startswith("Review this"):
            answer = {"fair": True, "issues": []}
        else:
            self.authored += 1
            wrong = TESTS.replace('== ["a", "b"]\n\n\ndef test_output_lines_empty', '== ["a", "b", ""]\n\n\ndef test_output_lines_empty')
            answer = draft(wrong if self.authored == 1 else TESTS)
        return {"model": self.model, "prompt_sha256": prompt_hash(system, prompt), "text": json.dumps(answer),
                "input_tokens": 0, "output_tokens": 0, "seconds": 0}


def test_edits_tolerate_indentation_but_not_ambiguity():
    files = {"a.py": "class A:\n    def f(self):\n        return 1\n"}
    out = apply_edits(files, [{"path": "a.py", "search": "def f(self):\n    return 1\n",
                               "replace": "def f(self):\n    return 2\n"}], ("a.py",))
    assert "        return 2\n" in out["a.py"]
    with pytest.raises(Rejected, match="appears 2 times"):
        apply_edits({"a.py": "x = 1\nx = 1\n"}, [{"path": "a.py", "search": "x = 1", "replace": "y"}], ("a.py",))
    with pytest.raises(Rejected, match="outside the allowed files"):
        apply_edits(files, [{"path": "b.py", "search": "x", "replace": "y"}], ("a.py",))


def test_generated_tests_must_use_public_api_and_plain_functions():
    assert collect_test_ids(TESTS) == ("test_output_lines_basic", "test_output_lines_empty",
                               "test_output_lines_include_stderr", "test_output_lines_is_list")
    with pytest.raises(Rejected, match="public API"):
        collect_test_ids(TESTS + "\nfrom click.core import Context\n")
    with pytest.raises(Rejected, match="parametrize"):
        collect_test_ids(TESTS + "\n@pytest.mark.parametrize('x', [1])\ndef test_x(x):\n    pass\n")


def test_charter_static_checks():
    from taskfoundry.charter import attack_surface, lint_tests

    added = attack_surface({"a.py": "import os\n"}, {"a.py": "import os, subprocess\nsubprocess.run('x', shell=True)\n"})
    assert any(item.startswith("subprocess") for item in added) and any("shell=True" in item for item in added)
    assert attack_surface({"a.py": "eval('1')\n"}, {"a.py": "eval('1')\nx = 2\n"}) == []
    assert lint_tests("import time\ndef test_a():\n    time.sleep(1)\n")
    assert lint_tests("def test_a():\n    assert 1\n") == []


def test_duplicates_ignore_words_that_only_name_the_area():
    from taskfoundry.ai_factory import duplicate_of

    context = "Utilities click.utils: format_filename, get_app_dir, open_file, LazyFile"
    assert duplicate_of("Add allowed_extensions to open_file utility", ["Add backup support to open_file utility"],
                        context) is None
    assert duplicate_of("Add timestamp suffix support to open_file", ["Add timestamp suffix to open_file utility"],
                        context)


def test_discovery_reads_areas_from_the_code():
    from taskfoundry.discovery import discover_areas

    areas = discover_areas(DEFAULT_BASELINE, "click", limit=16)
    ids = {area["id"] for area in areas}
    assert {"core-option", "core-group", "testing-clirunner", "termui"} <= ids
    for area in areas:
        assert area["files"][0].startswith("src/click/") and area["tests"]
        assert all((DEFAULT_BASELINE / test).exists() for test in area["tests"])


def test_model_json_parsing_and_replay():
    assert parse_json('```json\n{"a": 1}\n```') == {"a": 1}
    record = {"prompt_sha256": prompt_hash("s", "p"), "text": "{}"}
    assert ReplayClient([record]).complete("s", "p") is record


def test_factory_repairs_a_flawed_task_and_ships_only_proven_packages(tmp_path, monkeypatch):
    area = next(a for a in ai_factory.AREAS if a["id"] == "testing-runner")
    monkeypatch.setattr(ai_factory, "AREAS", (area,))
    monkeypatch.setattr(ai_factory, "CATEGORY_ORDER", ("developer-experience",))
    model = ScriptedModel()
    monkeypatch.setattr(ai_factory, "Client", lambda *args, **kwargs: model)
    state = run_factory(DEFAULT_BASELINE, tmp_path / "run", seed=3, target=1, workers=1, areas="curated")

    assert state["status"] == "completed"
    assert state["stats"]["accepted"] == 1 and state["stats"]["repairs"] == 1
    task = state["tasks"][0]
    assert {c["id"]: c["status"] for c in task["checks"] if c["source"] == "local"} == {
        "local-nop": "passed", "local-oracle": "passed"}
    assert all(m["status"] == "passed" for m in task["mutants"])
    candidate = state["candidates"][0]
    assert [entry["step"] for entry in candidate["log"]].count("failed-gates") == 1
    package = tmp_path / "run" / "tasks" / task["id"]
    assert (package / "solution" / "reference.patch").read_text().count("output_lines") >= 1
    assert json.loads((package / "tests" / "fail_to_pass.json").read_text())[0].endswith("test_output_lines_basic")
    assert (tmp_path / "run" / "provenance" / "c01.json").is_file()
    charter = task["charter"]
    assert charter["category"] == "developer-experience"
    assert charter["determinism"]["stable"] == 3 and charter["fence_violations"] == []
    assert charter["upstream"]["passed"] == [] and charter["attack_surface_added"] == []
    assert charter["review"]["bug_fix"] is False

    replay = run_factory(DEFAULT_BASELINE, tmp_path / "replay", seed=3, target=1, workers=1,
                         replay=tmp_path / "run" / "provenance", areas="curated")
    original = (tmp_path / "run" / "exports" / f"{task['id']}.zip").read_bytes()
    assert (tmp_path / "replay" / "exports" / f"{task['id']}.zip").read_bytes() == original
    assert replay["stats"]["model_calls"] == state["stats"]["model_calls"]


def test_a_spent_daily_quota_stops_the_run_without_rejecting_candidates(tmp_path, monkeypatch):
    class SpentModel(ScriptedModel):
        def complete(self, system, prompt, temperature=0.2, max_tokens=0):
            raise QuotaExhausted("scripted/test has used its daily request quota.")

    area = next(a for a in ai_factory.AREAS if a["id"] == "testing-runner")
    monkeypatch.setattr(ai_factory, "AREAS", (area,))
    monkeypatch.setattr(ai_factory, "Client", lambda *args, **kwargs: SpentModel())
    state = run_factory(DEFAULT_BASELINE, tmp_path / "run", seed=3, target=2, workers=2, areas="curated")

    assert state["status"] == "failed" and "daily quota" in state["message"]
    assert state["stats"]["rejected"] == 0 and state["stats"]["accepted"] == 0
    assert {c["status"] for c in state["candidates"]} == {"interrupted"}
    assert len(state["candidates"]) == 1  # Nothing new is proposed once the quota is gone.


def test_duplicates_are_caught_by_the_api_names_they_add():
    known = {"Argument", "Path", "click", "exists"}
    first = {"title": "Add secure path traversal restriction to Argument via disallow_traversal",
             "rules": ["Accept `disallow_traversal: bool = False`"]}
    second = {"title": "Add disallow_traversal restriction to Argument", "rules": ["Reject '..' parts"]}
    other = {"title": "Add require_empty_dir to Path", "rules": ["`require_empty_dir=True` rejects files"]}
    claimed = {name: first["title"] for name in ai_factory.new_names(first, known)}
    assert ai_factory.reused_name(second, known, claimed) == ("disallow_traversal", first["title"])
    assert ai_factory.reused_name(other, known, claimed) is None
    assert ai_factory.new_names({"title": "Use exists", "rules": []}, known) == set()


def test_prompts_carry_no_user_or_machine_paths():
    text = "tmp_path = PosixPath('pytest-of-alice/pytest-0/t0') in /Users/alice/repo and /home/bob/x"
    assert "alice" not in ai_factory.stable(text) and "bob" not in ai_factory.stable(text)


def test_retry_delay_is_read_from_the_provider_answer():
    assert retry_after('{"retryDelay": "74797s"}') == 74797.0  # a spent daily quota: hours away
    assert retry_after('{"retryDelay": "12.5s"}') == 12.5  # an ordinary rate limit: wait and retry
    assert retry_after("") == 0.0


def test_platform_counts_and_cut_points_do_not_change_prompts():
    mac = "1 failed, 2436 passed, 25 skipped, 31000 deselected in 2.69s"
    linux = "1 failed, 2437 passed, 24 skipped, 31000 deselected in 3.10s"
    assert ai_factory.stable(mac) == ai_factory.stable(linux)
    assert "1 failed" in ai_factory.stable(mac)


def test_a_failed_model_call_replays_as_the_same_failure(tmp_path, monkeypatch):
    class FlakyModel(ScriptedModel):
        """The first authoring call fails like a busy provider; the repair then succeeds."""

        def complete(self, system, prompt, temperature=0.2, max_tokens=0):
            if prompt.startswith("Write a complete") and not getattr(self, "failed", False):
                self.failed = True
                raise ai_factory.ModelError("gemini/test returned HTTP 503.")
            return super().complete(system, prompt, temperature, max_tokens)

    area = next(a for a in ai_factory.AREAS if a["id"] == "testing-runner")
    monkeypatch.setattr(ai_factory, "AREAS", (area,))
    monkeypatch.setattr(ai_factory, "CATEGORY_ORDER", ("developer-experience",))
    monkeypatch.setattr(ai_factory, "Client", lambda *args, **kwargs: FlakyModel())
    state = run_factory(DEFAULT_BASELINE, tmp_path / "run", seed=3, target=1, workers=1, areas="curated")
    assert state["stats"]["accepted"] == 1
    records = json.loads((tmp_path / "run" / "provenance" / "c01.json").read_text())
    assert any(r.get("error") == "gemini/test returned HTTP 503." for r in records)

    replay = run_factory(DEFAULT_BASELINE, tmp_path / "replay", seed=3, target=1, workers=1,
                         replay=tmp_path / "run" / "provenance", areas="curated")
    task = state["tasks"][0]["id"]
    assert (tmp_path / "replay" / "exports" / f"{task}.zip").read_bytes() == \
        (tmp_path / "run" / "exports" / f"{task}.zip").read_bytes()
    assert replay["stats"]["model_calls"] == state["stats"]["model_calls"]
