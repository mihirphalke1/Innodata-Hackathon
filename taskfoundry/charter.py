"""The scope charter: what kinds of task the factory may ship, enforced by evidence.

The brief allows feature development and behaviour changes, including security
features, but rules out bug fixes, features that already exist upstream, code that
creates or exploits vulnerabilities, and tests that need the network or real
credentials. A keyword filter on the proposal would be easy to fool, so each rule
is checked against what the candidate actually does:

* Attack-surface diff: the reference patch may not add risky calls (eval, exec,
  subprocess, sockets, pickle, shell=True, ...) that the original file did not have.
* Capability fence: the hidden tests run under a Python audit hook. Opening a
  network connection, starting a process, loading native code or writing outside
  temporary directories during a test is a violation.
* Determinism: the hidden tests run three more times in forward, reversed and
  shuffled order under different hash seeds. Every run must give the same result,
  so wall-clock or order-dependent tests cannot ship. This is what makes
  performance tasks safe: they must count work, not time it.
* Upstream novelty: the hidden tests run against the newest upstream Click. If any
  of them passes there, the feature already exists upstream and the task is dropped.
* Category evidence: a security-hardening task must ship a fail-open mutant (the
  safeguard skipped) that its tests catch; a performance task must ship a
  redundant-work mutant that its tests catch.
"""

import ast
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from .package import apply_changes

UPSTREAM_REPO = "https://github.com/pallets/click.git"
UPSTREAM_COMMIT = "08b803cf32ceb2ae6a772c62d5da42757a897d44"  # Click main on 2026-12-04, after 8.5.1

CATEGORIES = {
    "behaviour": "a new option or rule that changes what a command accepts, rejects or does",
    "output": "a change to exactly what is printed (help, errors, prompts), with the exact text",
    "developer-experience": "a convenience API that removes boilerplate CLI authors or their test suites write today",
    "security-hardening": (
        "a defensive, opt-in safeguard that makes Click STRICTER: it refuses or neutralises unsafe input, such as "
        "path traversal in file arguments, terminal control characters in echoed values, or secrets shown in help "
        "or error text. It must never weaken an existing check, and it must not create, demonstrate or exploit "
        "a vulnerability"
    ),
    "performance": (
        "Click does less work: lazy, cached or short-circuit evaluation whose effect is measured by COUNTING calls "
        "or evaluations in the test (for example a default factory called once), never by timing"
    ),
    "extensibility": "a new public extension point (a hook, callback or registry) whose effect is observable through the public API",
}
CATEGORY_ORDER = tuple(CATEGORIES)
REQUIRED_MUTANT = {
    "security-hardening": ("fail-open", "the safeguard is skipped or only partly applied, so unsafe input gets through"),
    "performance": ("redundant-work", "the result is right but the work is repeated or done eagerly"),
}

RISKY_CALLS = {
    "eval", "exec", "compile", "__import__", "os.system", "os.popen", "os.exec", "os.spawn", "subprocess",
    "socket", "pickle.load", "pickle.loads", "marshal.load", "marshal.loads", "shelve.open", "ctypes",
    "urllib.request", "http.client", "requests", "yaml.load", "tempfile.mktemp",
}
TIMING = re.compile(r"\b(time\.(time|perf_counter|monotonic|sleep|process_time)|timeit|datetime\.(datetime\.)?now"
                    r"|datetime\.(datetime\.)?utcnow|date\.today)\b")
UNSEEDED_RANDOM = re.compile(r"\brandom\.(random|randint|choice|shuffle|sample|uniform)\(")
REAL_SECRET = re.compile(r"(sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|ghp_[A-Za-z0-9]{30,}|AIza[0-9A-Za-z_-]{30,}"
                         r"|xox[bap]-[A-Za-z0-9-]{20,})")


def dotted(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = dotted(node.value)
        return f"{base}.{node.attr}" if base else node.attr
    return None


def risky_uses(source):
    """Count risky calls and imports in a Python source, keyed by a readable name."""
    found = {}
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return found

    def add(name):
        for risky in RISKY_CALLS:
            if name == risky or name.startswith(risky + "."):
                found[risky] = found.get(risky, 0) + 1
                return

    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = dotted(node.func)
            if name:
                add(name)
            if any(k.arg == "shell" and isinstance(k.value, ast.Constant) and k.value.value is True
                   for k in node.keywords):
                found["shell=True"] = found.get("shell=True", 0) + 1
        elif isinstance(node, ast.Import):
            for alias in node.names:
                add(alias.name)
        elif isinstance(node, ast.ImportFrom) and node.module:
            add(node.module)
    return found


def attack_surface(originals, changes):
    """Risky uses the reference patch adds, compared with the original files."""
    added = []
    for path, text in changes.items():
        before, after = risky_uses(originals.get(path, "")), risky_uses(text)
        for name, count in sorted(after.items()):
            if count > before.get(name, 0):
                added.append(f"{name} in {path} (+{count - before.get(name, 0)})")
    return added


def lint_tests(source):
    problems = []
    if TIMING.search(source):
        problems.append("The tests read the clock or sleep. Tests must be deterministic: count calls or "
                        "evaluations instead of measuring time.")
    if UNSEEDED_RANDOM.search(source) and "random.seed(" not in source and "Random(" not in source:
        problems.append("The tests use unseeded randomness. Use fixed values.")
    if REAL_SECRET.search(source):
        problems.append("The tests contain something that looks like a real credential. Use an obviously fake value.")
    return problems


# --- Runtime probe: capability fence and determinism -----------------------------------------------

PROBE = r'''
import json, os, random, sys, tempfile
FORBIDDEN = {
    "socket.connect": "network", "socket.bind": "network", "socket.getaddrinfo": "network",
    "socket.sendto": "network", "socket.gethostbyname": "network",
    "subprocess.Popen": "process", "os.system": "process", "os.exec": "process", "os.posix_spawn": "process",
    "os.spawn": "process", "os.fork": "process", "pty.spawn": "process",
    "ctypes.dlopen": "native code", "ctypes.dlsym": "native code",
}
roots = [os.path.realpath(tempfile.gettempdir()), os.path.realpath(os.getcwd())]
active, events = [None], []

def writing(mode, flags):
    if isinstance(mode, str) and any(c in mode for c in "wax+"):
        return True
    return isinstance(flags, int) and bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT))

def hook(event, args):
    if active[0] is None:
        return
    kind = FORBIDDEN.get(event)
    detail = ""
    if kind is None and event == "open" and len(args) >= 3 and isinstance(args[0], (str, bytes)):
        if writing(args[1], args[2]):
            path = os.path.realpath(os.fsdecode(args[0]))
            if not any(path == r or path.startswith(r + os.sep) for r in roots):
                kind, detail = "write outside temporary directories", path
    if kind:
        if not detail and args and isinstance(args[0], (str, bytes, list, tuple)) and event != "socket.getaddrinfo":
            first = args[0] if isinstance(args[0], (str, bytes)) else " ".join(map(str, args[0][:3]))
            detail = os.fsdecode(first)[:120] if isinstance(first, bytes) else str(first)[:120]
        events.append({"test": active[0], "event": event, "kind": kind, "detail": detail})

sys.addaudithook(hook)
import pytest

order, target, out = sys.argv[1], sys.argv[2], sys.argv[3]
outcomes = {}

class Probe:
    def pytest_collection_modifyitems(self, items):
        if order == "reversed":
            items.reverse()
        elif order == "shuffled":
            random.Random(7).shuffle(items)

    @pytest.hookimpl(hookwrapper=True)
    def pytest_runtest_call(self, item):
        active[0] = item.name
        try:
            yield
        finally:
            active[0] = None

    def pytest_runtest_logreport(self, report):
        name = report.nodeid.rpartition("::")[2]
        if report.when == "call" or (report.when == "setup" and report.failed):
            outcomes[name] = report.outcome

code = pytest.main(["-q", "-p", "no:cacheprovider", "--rootdir", os.getcwd(), target], plugins=[Probe()])
json.dump({"exit": int(code), "outcomes": outcomes, "events": events}, open(out, "w"))
'''

RUNS = (("forward", "1"), ("reversed", "2"), ("shuffled", "3"))


def probe(source_root, tests, order, hash_seed, workdir):
    """Run the hidden tests alone against source_root/src. Returns outcomes and fence events."""
    with tempfile.TemporaryDirectory(dir=workdir) as directory:
        run = Path(directory)
        (run / "test_taskfoundry_feature.py").write_text(tests)
        (run / "probe.py").write_text(PROBE)
        out = run / "probe.json"
        env = {
            "PATH": os.environ.get("PATH", "/usr/bin:/bin"), "PYTHONPATH": str(source_root / "src"),
            "PYTHONHASHSEED": hash_seed, "PYTHONDONTWRITEBYTECODE": "1", "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
            "HOME": str(run), "TMPDIR": str(run), "LANG": "C.UTF-8",
        }
        try:
            subprocess.run([sys.executable, str(run / "probe.py"), order, "test_taskfoundry_feature.py", str(out)],
                           cwd=run, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           timeout=120, check=False)
        except subprocess.TimeoutExpired:
            return {"exit": None, "outcomes": {}, "events": [], "error": "timed out"}
        if not out.is_file():
            return {"exit": None, "outcomes": {}, "events": [], "error": "the probe produced no result"}
        return json.loads(out.read_text())


def ensure_upstream(cache):
    """A checkout of the newest upstream Click, pinned so replays see the same code."""
    target = cache / f"click-upstream-{UPSTREAM_COMMIT[:12]}"
    if (target / "src" / "click" / "__init__.py").is_file():
        return target
    cache.mkdir(parents=True, exist_ok=True)
    partial = cache / f".click-upstream-{os.getpid()}"
    subprocess.run(["git", "clone", "--quiet", "--filter=blob:none", "--no-checkout", UPSTREAM_REPO, str(partial)],
                   check=True, capture_output=True, timeout=300)
    subprocess.run(["git", "-C", str(partial), "checkout", "--quiet", UPSTREAM_COMMIT],
                   check=True, capture_output=True, timeout=300)
    partial.rename(target)
    return target


def check_charter(baseline, upstream, recipe, category, mutant_kinds, workdir, make_checkout):
    """Run the charter checks on a candidate that already passed NOP, Oracle and mutants.

    Returns (evidence, problems, fatal). Fatal problems cannot be repaired by rewriting the
    task, so the candidate is rejected straight away.
    """
    evidence = {"category": category, "upstream_commit": UPSTREAM_COMMIT}
    problems, fatal = [], []
    originals = {path: (baseline / path).read_text() for path in recipe.changes}

    added = attack_surface(originals, recipe.changes)
    evidence["attack_surface_added"] = added
    if added:
        problems.append("The reference patch adds risky calls that Click did not use here: " + "; ".join(added)
                        + ". Implement the feature without them.")
    lint = lint_tests(recipe.feature_tests)
    evidence["test_lint"] = lint
    problems += lint

    required = REQUIRED_MUTANT.get(category)
    evidence["required_mutant"] = required[0] if required else None
    if required and required[0] not in mutant_kinds:
        problems.append(f"A {category} task must include a mutant of kind \"{required[0]}\" ({required[1]}) "
                        "and a test that catches it.")

    with tempfile.TemporaryDirectory(dir=workdir) as directory:
        checkout = Path(directory) / "repo"
        make_checkout(baseline, checkout)
        apply_changes(checkout, recipe.changes)
        runs = [probe(checkout, recipe.feature_tests, order, seed, workdir) for order, seed in RUNS]
    expected = set(recipe.feature_ids)
    stable = [r for r in runs if set(r["outcomes"]) == expected and all(v == "passed" for v in r["outcomes"].values())]
    evidence["determinism"] = {"runs": len(runs), "stable": len(stable),
                               "orders": [order for order, _ in RUNS], "hash_seeds": [seed for _, seed in RUNS]}
    if len(stable) != len(runs):
        flaky = sorted({name for r in runs for name, v in r["outcomes"].items() if v != "passed"}
                       | {name for r in runs for name in expected - set(r["outcomes"])})
        problems.append("These tests do not pass reliably when run alone, in a different order or with a different "
                        "hash seed: " + ", ".join(flaky or ["(no result)"]) + ". Make each test independent and "
                        "deterministic.")
    events = [e for r in runs for e in r["events"]]
    unique = list({(e["test"], e["kind"], e["detail"]): e for e in events}.values())
    evidence["fence_violations"] = unique
    if unique:
        listing = "; ".join(f"{e['test']}: {e['kind']} ({e['event']} {e['detail']})" for e in unique[:5])
        problems.append("The tests or the reference implementation reached outside the sandbox while the tests ran: "
                        f"{listing}. Tasks may not use the network, start processes, load native code or write "
                        "outside temporary directories.")

    upstream_run = probe(upstream, recipe.feature_tests, "forward", "0", workdir)
    already = sorted(name for name, v in upstream_run["outcomes"].items() if v == "passed")
    evidence["upstream"] = {"passed": already, "total": len(expected)}
    if already:
        fatal.append(f"Upstream Click main ({UPSTREAM_COMMIT[:7]}) already passes {', '.join(already)}: "
                     "the feature, or part of it, already exists upstream.")
    return evidence, problems, fatal
