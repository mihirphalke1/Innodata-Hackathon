from taskfoundry.agent_eval import load_env_file, outcome, redact
from taskfoundry.engine import DEFAULT_BASELINE
from taskfoundry.families import FAMILY_ORDER, build, choose, combination_count, policies
from taskfoundry.package import check_baseline
from taskfoundry.recipes_cli import RELATIONSHIP_RULES
from taskfoundry.variation import seed_sweep


def test_every_policy_variant_builds_distinct_requirements_and_tests():
    check_baseline(DEFAULT_BASELINE)
    for family in FAMILY_ORDER:
        variants = [build(family, DEFAULT_BASELINE, policy) for policy in policies(family)]
        assert len(variants) >= 2
        assert len({recipe.instruction for recipe in variants}) == len(variants)
        assert len({recipe.feature_tests for recipe in variants}) == len(variants)
        assert len({tuple(recipe.changes.values()) for recipe in variants}) == len(variants)
        assert all(recipe.policy and recipe.id == family for recipe in variants)


def test_seed_choice_is_deterministic_and_covers_every_combination():
    assert choose(42) == choose(42)
    assert combination_count() == 384
    sweep = seed_sweep(4096)
    assert sweep["distinct_batches"] == combination_count()
    assert all(
        len(sweep["per_family"][family]) == len(policies(family)) for family in FAMILY_ORDER
    )


def test_relationship_rules_disagree_on_some_presence_count():
    rules = list(RELATIONSHIP_RULES.values())
    for index, first in enumerate(rules):
        for second in rules[index + 1:]:
            assert any(first[2](count, 2) != second[2](count, 2) for count in range(3))


def test_env_file_parsing_and_redaction(tmp_path):
    path = tmp_path / ".env.eval"
    path.write_text("# keys\nGEMINI_API_KEY='abc12345xyz'\nexport GROQ_API_KEY=gsk_00000000\nEMPTY=\n")
    values = load_env_file(path)
    assert values == {"GEMINI_API_KEY": "abc12345xyz", "GROQ_API_KEY": "gsk_00000000"}
    assert redact("key abc12345xyz used", values.values()) == "key [redacted] used"


def test_agent_outcomes_separate_partial_regression_and_error():
    assert outcome({"reward": None, "regression_failed": None}) == "error"
    assert outcome({"reward": 1.0, "regression_failed": 0}) == "solved"
    assert outcome({"reward": 0.5, "regression_failed": 0}) == "partial"
    assert outcome({"reward": 0.0, "regression_failed": 3}) == "broke-regressions"
    assert outcome({"reward": 0.0, "regression_failed": 0}) == "failed"


def test_merged_evaluation_reports_each_model_and_trial(tmp_path):
    import json

    from taskfoundry.agent_eval import merge_reports

    def run(name, model, reward, broken):
        folder = tmp_path / name
        folder.mkdir()
        trial = {
            "model": model, "task": "choice-prefix", "trial": "t1", "reward": reward,
            "feature_cases": {"test_a": "passed"}, "regression_failed": len(broken),
            "regressions_broken": broken, "exception": None,
        }
        (folder / "evaluation.json").write_text(json.dumps({
            "agent": "terminus-2", "harbor": "docker", "models": [model], "attempts_per_task": 1,
            "max_turns": 50, "tasks": ["choice-prefix"], "trials": [trial], "elapsed_seconds": 5,
        }))
        return folder

    merged = merge_reports(
        [run("a", "gemini/strong", 1.0, []), run("b", "gemini/weak", 0.0, ["tests/test_x.py::test_y"])],
        tmp_path / "out",
    )
    assert merged["by_model"]["gemini/strong"]["solved"] == 1
    assert merged["by_model"]["gemini/weak"]["outcomes"]["broke-regressions"] == 1
    assert merged["by_task"]["choice-prefix"]["solve_rate"] == 0.5
    assert "broke upstream `tests/test_x.py::test_y`" in (tmp_path / "out" / "agent-eval.md").read_text()


def test_unimportable_candidate_is_its_own_outcome():
    assert outcome({"reward": 0.0, "regression_failed": 0, "candidate_error": "SyntaxError"}) == "broke-build"
