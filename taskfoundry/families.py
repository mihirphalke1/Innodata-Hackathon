"""Registry of task families and the semantic policies each one can take."""

from dataclasses import replace
from math import prod
from pathlib import Path

from . import recipes_cli, recipes_types
from .models import Recipe

FAMILY_ORDER = (
    "grouped-option-help", "option-relationships", "command-aliases",
    "choice-prefix", "envvar-delimiter",
)
CLI_FAMILIES = FAMILY_ORDER[:3]


def policies(family: str) -> tuple[dict, ...]:
    module = recipes_cli if family in CLI_FAMILIES else recipes_types
    return module.policies(family)


def choose(seed: int) -> dict[str, dict]:
    chosen = {**recipes_cli.choose_policies(seed), **recipes_types.choose_policies(seed)}
    return {family: chosen[family] for family in FAMILY_ORDER}


def build(family: str, baseline: Path, policy: dict) -> Recipe:
    if family in CLI_FAMILIES:
        source = (baseline / recipes_cli.CORE).read_text(encoding="utf-8")
        recipe = recipes_cli.build_family(family, source, policy)
    else:
        recipe = recipes_types.build_family(family, baseline, policy)
    return replace(recipe, policy=tuple(sorted(policy.items())))


def build_batch(baseline: Path, seed: int) -> list[Recipe]:
    return [build(family, baseline, policy) for family, policy in choose(seed).items()]


def combination_count() -> int:
    return prod(len(policies(family)) for family in FAMILY_ORDER)


def policy_label(policy) -> str:
    return ", ".join(f"{key}={value}" for key, value in dict(policy).items())
