"""Build a Harbor task from independently inspectable package files."""

import hashlib
import json
import shutil
import subprocess
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from .models import CLICK_COMMIT, CLICK_REPO, CLICK_TAG, HARBOR_VERSION, Recipe
from .verifier import FEATURE_FILE

VERIFIER = Path(__file__).with_name("verifier.py")
TEST_RUNNER = f"""#!/usr/bin/env bash
set -eu
mkdir -p /logs/verifier
python /tests/verify.py --repo /app --baseline-commit {CLICK_COMMIT} --report /logs/verifier/taskfoundry.json --reward /logs/verifier/reward.txt
"""
SOLVER = """#!/usr/bin/env bash
set -eu
cd /app
git apply --check /solution/reference.patch
git apply /solution/reference.patch
"""
DOCKERFILE = f"""FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64
RUN apt-get update \\
    && apt-get install -y --no-install-recommends git less tmux \\
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
RUN git init -q \\
    && git remote add origin {CLICK_REPO} \\
    && git fetch --depth 1 origin {CLICK_COMMIT} \\
    && git checkout -q --detach FETCH_HEAD \\
    && test "$(git rev-parse HEAD)" = "{CLICK_COMMIT}"
RUN python -m pip install --no-cache-dir flit_core==3.12.0 pytest==9.0.2 \\
    iniconfig==2.1.0 packaging==25.0 pluggy==1.6.0 pygments==2.19.2 \\
    && python -m pip install --no-cache-dir --no-build-isolation --no-deps -e .
ENV PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONHASHSEED=0
"""


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n")


def git(repo, *args):
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    ).stdout


def canonical_patch(repo):
    return git(
        repo, "diff", "--no-color", "--no-ext-diff", "--no-textconv",
        "--src-prefix=a/", "--dst-prefix=b/", "--diff-algorithm=myers",
        "--unified=3", "--inter-hunk-context=0", "--indent-heuristic", "--abbrev=7",
        "--binary", "HEAD",
    )


def check_baseline(repo):
    if not repo.is_dir():
        raise ValueError("Click checkout is missing. Run the setup commands in the README.")
    try:
        commit = git(repo, "rev-parse", "HEAD").decode().strip()
        top = Path(git(repo, "rev-parse", "--show-toplevel").decode().strip()).resolve()
        dirty = git(repo, "status", "--porcelain", "--untracked-files=all")
    except subprocess.CalledProcessError as exc:
        raise ValueError("The configured Click baseline is not a readable Git checkout.") from exc
    if top != repo.resolve() or commit != CLICK_COMMIT:
        raise ValueError(f"Check out Click {CLICK_TAG} at {CLICK_COMMIT} before generating.")
    if dirty:
        raise ValueError("The Click baseline has uncommitted or untracked files.")


def apply_changes(repo, changes):
    repo = repo.resolve()
    for filename, content in changes.items():
        target = (repo / filename).resolve()
        if not target.is_relative_to(repo / "src" / "click") or not target.is_file():
            raise ValueError(f"Recipe targets an unsupported file: {filename}")
        target.write_text(content)


def write_executable(path, content):
    path.write_text(content)
    path.chmod(0o755)


def policy_text(recipe: Recipe):
    return "; ".join(f"{key}={value}" for key, value in recipe.policy)


def package_task(path, recipe: Recipe, seed, patch):
    for directory in ("environment", "solution", "tests"):
        (path / directory).mkdir(parents=True, exist_ok=False)

    (path / "instruction.md").write_text(recipe.instruction.rstrip() + "\n")
    (path / "task.toml").write_text(f"""schema_version = "1.4"

[metadata]
base_commit = "{CLICK_COMMIT}"
repository = "{CLICK_REPO}"
repository_tag = "{CLICK_TAG}"
license = "BSD-3-Clause"
factory = "TaskFoundry"
recipe = "{recipe.id}"
seed = {seed}
harbor_version = "{HARBOR_VERSION}"
policy = "{policy_text(recipe)}"

[verifier]
timeout_sec = 180.0

[agent]
timeout_sec = 900.0

[environment]
build_timeout_sec = 600.0
cpus = 2
memory_mb = 2048
storage_mb = 4096
network_mode = "no-network"
""")
    (path / "environment" / "Dockerfile").write_text(DOCKERFILE)
    (path / "solution" / "reference.patch").write_bytes(patch)
    write_executable(path / "solution" / "solve.sh", SOLVER)
    write_executable(path / "tests" / "test.sh", TEST_RUNNER)
    shutil.copyfile(VERIFIER, path / "tests" / "verify.py")
    (path / "tests" / FEATURE_FILE).write_text(recipe.feature_tests.rstrip() + "\n")
    write_json(path / "tests" / "fail_to_pass.json", [
        f"tests/{FEATURE_FILE}::{test_id}" for test_id in recipe.feature_ids
    ])
    write_json(path / "tests" / "pass_to_pass.json", list(recipe.regressions))


def files_at(path):
    return sorted(file for file in path.rglob("*") if file.is_file())


def inventory(path):
    return [{
        "path": file.relative_to(path).as_posix(),
        "bytes": file.stat().st_size,
        "sha256": hashlib.sha256(file.read_bytes()).hexdigest(),
    } for file in files_at(path)]


def archive(output, root, files):
    with ZipFile(output, "w", compression=ZIP_DEFLATED) as bundle:
        for file in sorted(files):
            entry = ZipInfo.from_file(file, file.relative_to(root).as_posix())
            entry.date_time = (1980, 1, 1, 0, 0, 0)
            bundle.writestr(entry, file.read_bytes(), compress_type=ZIP_DEFLATED)
