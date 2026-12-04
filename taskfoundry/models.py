from dataclasses import dataclass

CLICK_REPO = "https://github.com/pallets/click.git"
CLICK_COMMIT = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"
CLICK_TAG = "8.5.1"
HARBOR_VERSION = "0.25.0"


@dataclass(frozen=True)
class Mutant:
    id: str
    label: str
    test_id: str
    changes: dict[str, str]


@dataclass(frozen=True)
class Recipe:
    id: str
    title: str
    summary: str
    instruction: str
    feature_tests: str
    feature_ids: tuple[str, ...]
    regressions: tuple[str, ...]
    changes: dict[str, str]
    mutants: tuple[Mutant, ...]
    variation: str
    policy: tuple[tuple[str, object], ...] = ()


def replace_once(source: str, old: str, new: str) -> str:
    """Reject ambiguous or missing anchors before the factory emits a patch."""
    if source.count(old) != 1:
        raise ValueError(f"Expected one source anchor: {old.splitlines()[0]!r}")
    return source.replace(old, new, 1)
