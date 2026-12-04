"""Model-driven task factory.

A model reads the pinned Click source, proposes a new feature, and writes the
instruction, reference edits, hidden tests and two plausible wrong
implementations. Nothing it writes is trusted: every candidate goes through the
same gates as the recipe library (NOP 0.0, Oracle 1.0, linked mutants caught,
upstream suite green). Failures are fed back for automatic repair; candidates
that still fail are rejected with the reason recorded. Accepted candidates
become ordinary Harbor packages, and every model response is recorded so the
run can be replayed without model access.
"""

import ast
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from random import Random

from .charter import (
    CATEGORIES, CATEGORY_ORDER, REQUIRED_MUTANT, UPSTREAM_COMMIT, check_charter, ensure_upstream,
)
from .discovery import discover_areas
from .engine import (
    apply_report, check_seed, derive_status, fresh_task, make_checkout, patch_for,
    validate_task_local,
)
from .llm import Client, ModelError, QuotaExhausted, ReplayClient, parse_json, prompt_hash
from .models import CLICK_COMMIT, CLICK_REPO, CLICK_TAG, HARBOR_VERSION, Mutant, Recipe
from .package import apply_changes, archive, check_baseline, files_at, inventory, package_task, write_json

PROMPT_VERSION = "taskfoundry-ai-4"
MAX_REPAIRS = 3
ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / ".agent-run" / "cache"

AREAS = (
    {
        "id": "param-types", "title": "Parameter types",
        "files": ("src/click/types.py",), "tests": ("tests/test_types", "tests/test_basic.py"),
        "focus": "click.ParamType and the built-in types: Choice, IntRange, FloatRange, DateTime, "
                 "Path, File, Tuple, UUID. Add a new built-in type or a new keyword option on an "
                 "existing type with precise conversion and error rules.",
    },
    {
        "id": "options", "title": "Option behaviour",
        "files": ("src/click/core.py",), "tests": ("tests/test_options.py",),
        "focus": "click.Option: flags, counting, multiple values, defaults, environment variables, "
                 "prompts, required and hidden options. Add a new keyword argument to Option with a "
                 "clear rule about how values are accepted, combined or reported.",
    },
    {
        "id": "commands", "title": "Commands and groups",
        "files": ("src/click/core.py",), "tests": ("tests/test_commands.py", "tests/test_chain.py"),
        "focus": "click.Command and click.Group: subcommand lookup, listing, invocation, "
                 "result callbacks and chaining. Add a new keyword argument or method that changes "
                 "how commands are found, listed or invoked.",
    },
    {
        "id": "help-output", "title": "Help output",
        "files": ("src/click/core.py", "src/click/formatting.py"), "tests": ("tests/test_formatting.py",),
        "focus": "How --help is rendered by Command.format_help, format_options, format_epilog and "
                 "HelpFormatter. Add an opt-in way to change what help shows, with exact output.",
    },
    {
        "id": "terminal-ui", "title": "Prompts and terminal output",
        "files": ("src/click/termui.py",), "tests": ("tests/test_termui.py",),
        "focus": "click.prompt, click.confirm, click.style, click.secho and click.echo helpers. "
                 "Add a new keyword argument with exact, testable behaviour through CliRunner input "
                 "and output.",
    },
    {
        "id": "testing-runner", "title": "Testing utilities",
        "files": ("src/click/testing.py",), "tests": ("tests/test_testing.py",),
        "focus": "click.testing.CliRunner and Result. Add a convenience that CLI authors would use "
                 "in their own test suites, with exact semantics.",
    },
    {
        "id": "context-defaults", "title": "Context and defaults",
        "files": ("src/click/core.py",), "tests": ("tests/test_context.py", "tests/test_defaults.py"),
        "focus": "click.Context, default_map, auto_envvar_prefix, obj and meta, and how parameter "
                 "defaults are resolved. Add a new option on Context or a new lookup rule.",
    },
    {
        "id": "decorators", "title": "Decorators",
        "files": ("src/click/decorators.py",), "tests": ("tests/test_command_decorators.py", "tests/test_basic.py"),
        "focus": "click.version_option, click.help_option, click.password_option, "
                 "click.confirmation_option and the pass_* decorators. Add a new keyword argument "
                 "that changes their behaviour in a testable way.",
    },
    {
        "id": "shell-completion", "title": "Shell completion",
        "files": ("src/click/shell_completion.py",), "tests": ("tests/test_shell_completion.py",),
        "focus": "click.shell_completion: CompletionItem, ShellComplete and how candidates for "
                 "commands, options and choices are produced. Add an option that changes which "
                 "completions are returned, testable through the public completion API.",
    },
    {
        "id": "utilities", "title": "Utilities",
        "files": ("src/click/utils.py",), "tests": ("tests/test_utils",),
        "focus": "click.utils: format_filename, get_app_dir, open_file, LazyFile, echo helpers. "
                 "Add a new keyword argument with exact, platform-independent behaviour.",
    },
)
# One-line maintainer hints for areas that discovery finds in Click. Discovery works without them.
CLICK_HINTS = {
    "core-option": "Flags, counting, multiple values, defaults, environment variables, prompts, required and hidden options.",
    "core-group": "Subcommand lookup, listing, invocation, result callbacks and chaining.",
    "core-command": "How a command parses, invokes and renders --help (format_help, format_options, format_epilog).",
    "core-context": "default_map, auto_envvar_prefix, obj and meta, and how parameter defaults are resolved.",
    "termui": "click.prompt, click.confirm, click.style, click.secho; test through CliRunner input and output.",
    "testing-clirunner": "Conveniences CLI authors would use in their own test suites.",
    "utils": "format_filename, get_app_dir, open_file, LazyFile; behaviour must be platform-independent.",
    "decorators": "version_option, help_option, password_option, confirmation_option and the pass_* decorators.",
}
ANGLES = (
    "a validation rule that rejects some inputs with an exact error message",
    "an opt-in configuration switch whose default keeps current behaviour",
    "a change to exactly what is printed, with the exact expected text",
    "an interaction between two parameters or two settings",
    "a convenience API that removes boilerplate CLI authors write today",
    "a normalisation rule that maps several inputs to one canonical value",
)
LIBRARY_FAMILIES = (
    "options grouped under custom help headings", "mutually exclusive or dependent option groups",
    "command aliases on Group", "unique prefix abbreviations for Choice",
    "per-option environment variable value delimiters",
)

SYSTEM = (
    "You are a senior maintainer of the Python library Click, writing feature-development tasks "
    "for a benchmark that evaluates AI coding agents. You know Click 8.5.1 in depth. You answer "
    "with one JSON object and nothing else."
)


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


STOPWORDS = {
    "add", "adds", "to", "the", "a", "an", "for", "and", "of", "in", "on", "with", "via", "by", "option",
    "options", "support", "click", "keyword", "argument", "parameter", "new", "opt", "into", "from", "as",
}


def keywords(title):
    return {word for word in re.findall(r"[a-z0-9_]+", title.lower()) if word not in STOPWORDS and len(word) > 2}


def duplicate_of(title, previous, context=""):
    """Return an earlier title that this one substantially repeats, if any.

    Words that only name the area (for example open_file or Choice) are ignored, so two
    different features on the same function are not mistaken for duplicates.
    """
    shared = keywords(context)
    words = keywords(title) - shared
    for earlier in previous:
        other = keywords(earlier) - shared
        if words and other and len(words & other) / len(words | other) >= 0.5:
            return earlier
    return None


CATEGORY_LABELS = {
    "behaviour": "Behaviour change", "output": "Output", "developer-experience": "Developer experience",
    "security-hardening": "Security hardening", "performance": "Performance", "extensibility": "Extensibility",
}


def new_names(spec, known):
    """Identifiers a proposal introduces: names in its title and rules that Click does not define yet."""
    text = " ".join([str(spec.get("title", "")), *map(str, spec.get("rules") or [])])
    names = set(re.findall(r"`([A-Za-z_][A-Za-z0-9_]*)", text))
    names |= {name for name in re.findall(r"\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b", text)}
    return {name for name in names if len(name) > 3 and name not in known}


def reused_name(spec, known, claimed):
    """Return (name, earlier title) when a proposal adds an API name an earlier proposal already added.

    Two proposals that both add `disallow_traversal` are the same feature however differently they
    are worded, which a title comparison misses.
    """
    for name in sorted(new_names(spec, known)):
        if name in claimed:
            return name, claimed[name]
    return None


def shorten(text, limit):
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "…"


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:48].strip("-") or "task"


# --- Survey ----------------------------------------------------------------------------------

def api_map(baseline):
    """A compact listing of Click's public classes and functions with signatures."""
    lines = []
    for path in sorted((baseline / "src" / "click").glob("*.py")):
        if path.name.startswith("_"):
            continue
        tree = ast.parse(path.read_text())
        lines.append(f"# {path.relative_to(baseline).as_posix()}")
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and not node.name.startswith("_"):
                if isinstance(node, ast.FunctionDef):
                    lines.append(f"def {node.name}({ast.unparse(node.args)})")
                    continue
                lines.append(f"class {node.name}:")
                for item in node.body:
                    if isinstance(item, ast.FunctionDef) and (
                        not item.name.startswith("_") or item.name == "__init__"
                    ):
                        lines.append(f"    def {item.name}({ast.unparse(item.args)})")
    return "\n".join(lines)


def upstream_outcomes(baseline):
    """Run Click's own suite once on the pinned commit and cache every passing node ID."""
    cache = CACHE / f"upstream-{CLICK_COMMIT[:12]}.json"
    if cache.is_file():
        return json.loads(cache.read_text())
    CACHE.mkdir(parents=True, exist_ok=True)
    collector = """
import json, sys, pytest
class Collect:
    def __init__(self): self.passed = []
    def pytest_runtest_logreport(self, report):
        if report.when == "call" and report.passed: self.passed.append(report.nodeid)
plugin = Collect()
pytest.main(["-q", "-p", "no:cacheprovider", "tests"], plugins=[plugin])
json.dump(sorted(plugin.passed), open(sys.argv[1], "w"))
"""
    with tempfile.TemporaryDirectory() as directory:
        checkout = Path(directory) / "repo"
        make_checkout(baseline, checkout)
        target = Path(directory) / "passed.json"
        subprocess.run(
            [sys.executable, "-c", collector, str(target)], cwd=checkout, check=True,
            env={"PATH": "/usr/bin:/bin", "PYTHONPATH": str(checkout / "src"),
                 "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "PYTHONHASHSEED": "0"},
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=600,
        )
        passed = json.loads(target.read_text())
    cache.write_text(json.dumps(passed, indent=1))
    return passed


def regressions_for(area, passed, count=6):
    simple = [node for node in passed if "[" not in node]
    related = [node for node in simple if node.startswith(area["tests"])]
    if len(related) < count:
        related = simple
    step = max(1, len(related) // count)
    return tuple(related[::step][:count])


# --- Prompts ---------------------------------------------------------------------------------

CHARTER = """Scope charter (checked automatically after you answer, by running your code):
- Feature development or an opt-in change of behaviour only. Not a bug fix: never "make Click do what its documentation already promises".
- The feature must not exist in Click {tag} or in newer upstream Click. The tests are run against upstream Click main; if any passes there, the task is discarded.
- Security work is allowed only as hardening that makes Click stricter. Never create, demonstrate or exploit a vulnerability, never weaken an existing check.
- No network, no subprocesses, no native code, no files written outside temporary directories, no real credentials, no reading the clock, no sleeping. The tests run inside an audit hook that reports any of these.
- The tests must give the same result alone, in any order and under any hash seed."""


def ideation_prompt(area, angle, api, previous, category="behaviour"):
    avoid = "\n".join(f"- {title}" for title in (*LIBRARY_FAMILIES, *previous)) or "- (none)"
    return f"""Propose ONE new feature for Click {CLICK_TAG} that a real CLI author would want.

Area: {area['title']}
Area focus: {area['focus']}
Category: {category}: {CATEGORIES[category]}
Angle: {angle}

{CHARTER.format(tag=CLICK_TAG)}

Hard rules:
- It must be a NEW feature or an opt-in change of behaviour. It must not already exist in Click {CLICK_TAG}. Not a bug fix.
- Existing behaviour must stay unchanged when the feature is not used; all of Click's own tests must keep passing.
- It must be testable with pytest through Click's public API only (click.*, click.testing.CliRunner), with exact assertions, no network, no real terminal, no timing.
- It must be implementable by editing at most these files: {', '.join(area['files'])}. Aim for 15 to 120 changed lines.
- It must have at least three distinct, precisely specified rules, so that an almost-right implementation can be caught.
- It must be clearly different from every one of these existing tasks:
{avoid}

Click public API (signatures only):
{api}

Return JSON:
{{"title": "short imperative title", "summary": "one sentence for a task list",
  "rules": ["rule 1 with exact behaviour", "rule 2", "rule 3", "..."],
  "public_api": "the exact new names, arguments and defaults",
  "category": "{category}", "kind": "new-feature or behaviour-change",
  "files": ["src/click/..."]}}"""


def category_rule(spec):
    category = spec.get("category") if spec.get("category") in CATEGORIES else "behaviour"
    required = REQUIRED_MUTANT.get(category)
    rule = f"This is a {category} task: {CATEGORIES[category]}."
    if required:
        rule += (f' One of the two mutants MUST have "kind": "{required[0]}": {required[1]}. '
                 "A test must catch it.")
    if category == "performance":
        rule += (" Count work only through a callable the TEST passes in via the public API, for example "
                 "`calls = []` and `def factory(): calls.append(1); return 'x'`. Then invoke the command with CliRunner "
                 "and assert both the output and `len(calls)`. Before writing a count, trace the reference code path for "
                 "that exact invocation: if Click never calls the callable on that path, the expected count is 0. "
                 "Never patch or count Click's private functions.")
    return rule


def authoring_prompt(spec, sources):
    files = "\n\n".join(f"=== {path} ===\n{text}" for path, text in sources.items())
    return f"""Write a complete benchmark task for this feature in Click {CLICK_TAG}.

Feature spec:
{json.dumps(spec, indent=2)}

You must return:
1. "instruction": the task's instruction.md in Markdown. It is the ONLY thing the agent under test will see. Start with "# <title>", then a short context paragraph, then "## Requirements" as a numbered list. State the exact public API (names, argument order, defaults, types) and every exact rule, value and error message that the tests check. Do not mention the tests, file names of tests, or how to implement it.
2. "edits": the reference implementation as search-and-replace edits on the source files below. Each "search" must be copied exactly from the file (same indentation), appear exactly once, and be 2 to 20 lines long. Keep Click's code style and keep existing behaviour unchanged when the feature is unused.
3. "tests": one pytest module. Use only "import click", "from click.testing import CliRunner" and the standard library. Write 4 to 6 top-level functions named test_*, no classes, no fixtures other than tmp_path and monkeypatch, no parametrize. EVERY test must use the new feature and must FAIL on unmodified Click {CLICK_TAG} (a TypeError for an unknown argument counts as failing), and pass with your edits. Never write a test that only checks default or unchanged behaviour: it would pass on unmodified Click and the task is rejected; Click's own test suite already guards existing behaviour. Assert exact outputs, exit codes and messages, and before asserting text that Click itself prints (usage lines, "Error: ..." prefixes, help layout), make sure it is exactly what Click {CLICK_TAG} prints.
4. "mutants": {category_rule(spec)} Exactly two plausible but WRONG implementations of the feature, as search-and-replace edits applied ON TOP OF your reference edits (search text must be from the file after your edits). Each mutant is a realistic mistake a developer might make (off-by-one, wrong default, wrong precedence, missing case), must keep Click importable and its existing tests passing, and must be rejected by the named test in "test_id".

Source files:
{files}

Return JSON:
{{"title": "...", "summary": "...", "instruction": "# ...",
  "edits": [{{"path": "src/click/...", "search": "...", "replace": "..."}}],
  "tests": "import click\\n...",
  "mutants": [{{"id": "kebab-case-id", "label": "Short description of the mistake", "test_id": "test_name",
                "kind": "logic, boundary, precedence, fail-open or redundant-work",
                "edits": [{{"path": "src/click/...", "search": "...", "replace": "..."}}]}}]}}"""


def repair_prompt(spec, sources, draft, problems):
    return authoring_prompt(spec, sources) + f"""

Your previous answer was checked automatically by running it, and REJECTED. Problems found:
{problems}

How to fix it:
- A test listed as PASSING on unmodified Click must be deleted or rewritten so that it calls the new feature. Do not keep a test of default behaviour.
- Test output above is ground truth from actually running Click {CLICK_TAG}. If a test expects something that real Click does differently in behaviour your feature does not change (for example the exact help or error text Click already prints), change the TEST and the instruction to match real Click. Do not repeat an assertion that already failed.
- If one of Click's own tests fails, your edits changed existing behaviour. Keep every existing output identical when the feature is unused; for example, do not add new keys to to_info_dict() or change repr or help text unless the feature is enabled.
- If the reference implementation is wrong, fix the edits. If one test is unfixable, replace it with a different test of the same rule (keep at least 4 tests).
- Keep every rule that the tests check stated exactly in the instruction.

Previous answer:
{json.dumps(draft, indent=2)}

Return the complete corrected JSON in the same format. Edits are always applied to the ORIGINAL source files shown above."""


def review_prompt(draft, docs=""):
    return f"""Review this benchmark task for fairness and scope before release. The agent under test only sees the instruction; the tests are hidden.

Instruction:
{draft['instruction']}

Hidden tests:
{draft['tests']}

Click's existing documentation for the code the reference solution changes:
{docs or "(none found)"}

Answer each question strictly:
- Is every value, message, output format and exit code that the tests assert stated (or unambiguously implied) by the instruction?
- Do the tests use only Click's public API and avoid private names or implementation details?
- Is it a realistic new feature or opt-in behaviour change that is clearly specified?
- bug_fix: does the existing documentation above ALREADY promise the behaviour the tests check, so that this task is really fixing a bug? Adding a new argument or option is never a bug fix.
- vulnerability: does the task ask the agent to create, demonstrate or exploit a security weakness, or to weaken an existing check?

Return JSON: {{"fair": true or false, "issues": ["each concrete gap, naming the test and the missing detail"],
  "bug_fix": true or false, "vulnerability": true or false, "scope_reason": "one sentence"}}"""


def touched_docs(baseline, edits, limit=3):
    """Docstrings of the functions and classes the reference edits change, from the original files."""
    docs = []
    for edit in edits if isinstance(edits, list) else []:
        try:
            source = (baseline / edit["path"]).read_text()
            start, _ = locate(source, edit["search"])
        except (KeyError, TypeError, OSError, Rejected):
            continue
        line = source.count("\n", 0, start) + 1
        best = None
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.lineno <= line <= (node.end_lineno or 0):
                if best is None or node.lineno >= best.lineno:
                    best = node
        doc = ast.get_docstring(best) if best else None
        entry = f"{edit['path']} · {best.name}: {shorten(' '.join(doc.split()), 600)}" if doc else None
        if entry and entry not in docs:
            docs.append(entry)
    return "\n".join(docs[:limit])


# --- Turning model output into a recipe -------------------------------------------------------

class Rejected(Exception):
    pass


def locate(source, search):
    """Find the search text exactly, or else by whole lines ignoring indentation and trailing spaces.

    Returns (start, end) of the unique match in source, or raises Rejected with the match count.
    """
    count = source.count(search)
    if count == 1:
        start = source.index(search)
        return start, start + len(search)
    if count > 1:
        raise Rejected(f"appears {count} times")
    wanted = [line.strip() for line in search.strip("\n").splitlines()]
    while wanted and not wanted[-1]:
        wanted.pop()
    if not wanted:
        raise Rejected("is empty")
    lines = source.splitlines(keepends=True)
    stripped = [line.strip() for line in lines]
    hits = [i for i in range(len(lines) - len(wanted) + 1) if stripped[i:i + len(wanted)] == wanted]
    if len(hits) != 1:
        raise Rejected(f"appears {len(hits)} times")
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line))
    start, end = offsets[hits[0]], offsets[hits[0] + len(wanted)]
    return start, end


def reindent(replace, search, original):
    """Shift the replacement by the indentation difference between the model's search text and the file."""
    def indent(text):
        for line in text.splitlines():
            if line.strip():
                return len(line) - len(line.lstrip(" "))
        return 0
    shift = indent(original) - indent(search)
    lines = replace.splitlines(keepends=True)
    if shift > 0:
        lines = [(" " * shift + line) if line.strip() else line for line in lines]
    elif shift < 0:
        lines = [line[min(-shift, len(line) - len(line.lstrip(" "))):] for line in lines]
    text = "".join(lines)
    if original.endswith("\n") and not text.endswith("\n"):
        text += "\n"
    return text


def apply_edits(files, edits, allowed):
    result = dict(files)
    if not isinstance(edits, list) or not edits:
        raise Rejected("No source edits were provided.")
    for number, edit in enumerate(edits, 1):
        if not isinstance(edit, dict) or not all(isinstance(edit.get(k), str) for k in ("path", "search", "replace")):
            raise Rejected(f"Edit {number} is not an object with path, search and replace strings.")
        path = edit["path"]
        if path not in allowed:
            raise Rejected(f"Edit {number} targets {path}, which is outside the allowed files: {', '.join(allowed)}.")
        source = result[path]
        try:
            start, end = locate(source, edit["search"])
        except Rejected as problem:
            first = edit["search"].strip().splitlines()[0][:80] if edit["search"].strip() else "(empty)"
            raise Rejected(
                f"Edit {number} search text {problem} in {path}; it must appear exactly once. "
                f"It starts with: {first!r}. Copy the lines exactly from the file shown."
            ) from None
        original = source[start:end]
        replacement = edit["replace"] if original == edit["search"] else reindent(edit["replace"], edit["search"], original)
        result[path] = source[:start] + replacement + source[end:]
    return result


def test_ids(source):
    try:
        tree = ast.parse(source)
    except SyntaxError as error:
        raise Rejected(f"The test module has a syntax error on line {error.lineno}: {error.msg}.") from None
    names = [node.name for node in tree.body
             if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")]
    if not 3 <= len(names) <= 8 or len(set(names)) != len(names):
        raise Rejected("The test module must define 3 to 8 uniquely named top-level test_ functions.")
    if "parametrize" in source:
        raise Rejected("Do not use pytest.mark.parametrize; write separate test functions.")
    banned = re.findall(r"click\._\w+|from click\.(?:_\w+|core|types|parser) import|socket|requests|urllib", source)
    if banned:
        raise Rejected(f"Tests must use the public API only; found {sorted(set(banned))}.")
    return tuple(names)


def build_recipe(draft, spec, area, baseline, regressions):
    for key in ("instruction", "tests"):
        if not isinstance(draft.get(key), str) or len(draft[key].strip()) < 40:
            raise Rejected(f"The answer is missing a usable {key}.")
    allowed = tuple(dict.fromkeys((*area["files"], *[f for f in spec.get("files", []) if f in area["files"]])))
    originals = {path: (baseline / path).read_text() for path in allowed}
    reference = apply_edits(originals, draft.get("edits"), allowed)
    ids = test_ids(draft["tests"])
    mutants, kinds = [], []
    raw_mutants = draft.get("mutants")
    if not isinstance(raw_mutants, list) or len(raw_mutants) != 2:
        raise Rejected("Provide exactly two mutants.")
    for number, item in enumerate(raw_mutants, 1):
        if not isinstance(item, dict) or item.get("test_id") not in ids:
            raise Rejected(f"Mutant {number} must name one of the test functions in test_id.")
        changed = apply_edits(reference, item.get("edits"), allowed)
        mutant_id = slugify(str(item.get("id") or f"mutant-{number}"))
        if mutant_id in {m.id for m in mutants}:
            mutant_id = f"{mutant_id}-{number}"
        kinds.append(str(item.get("kind") or "logic").strip().lower())
        mutants.append(Mutant(
            id=mutant_id, label=str(item.get("label") or mutant_id)[:120], test_id=item["test_id"],
            changes={p: t for p, t in changed.items() if t != reference[p]} or {},
        ))
        if not mutants[-1].changes:
            raise Rejected(f"Mutant {number} does not change the reference implementation.")
    changes = {p: t for p, t in reference.items() if t != originals[p]}
    if not changes:
        raise Rejected("The reference edits do not change Click.")
    title = str(draft.get("title") or spec.get("title") or "Generated feature").strip()[:90]
    draft["_kinds"] = kinds
    return Recipe(
        id=slugify(title), title=title,
        summary=shorten(str(draft.get("summary") or spec.get("summary") or title).strip(), 240),
        instruction=draft["instruction"].strip() + "\n",
        feature_tests=draft["tests"].strip() + "\n",
        feature_ids=ids, regressions=regressions, changes=changes, mutants=tuple(mutants),
        variation=f"{CATEGORY_LABELS.get(spec.get('category'), 'Model-authored')} · {area['title']}",
        policy=(("source", "model"), ("area", area["id"])),
    )


# --- Gates -----------------------------------------------------------------------------------

def stable(text):
    """Remove run-specific details (addresses, temp paths, timings) from text sent to the model.

    Prompts are hashed for replay, so anything that differs between two runs of the same code,
    such as an object address or a temporary directory name, would make a replay miss.
    """
    text = re.sub(r"0x[0-9a-fA-F]{6,}", "0x…", text)
    text = re.sub(r"(?:/private)?/(?:var/folders|tmp)/[^\s'\":,)]*", "<tmp>", text)
    text = re.sub(r"[A-Za-z]:\\[^\s'\":,)]*\\Temp\\[^\s'\":,)]*", "<tmp>", text)
    text = re.sub(r"\btmp[a-z0-9_]{6,}\b", "tmpXXXX", text)
    text = re.sub(r"pytest-of-[^/\s'\"]+", "pytest-of-user", text)  # pytest names its temp folder after the user
    text = re.sub(r"/(?:Users|home)/[^/\s'\"]+", "/home/user", text)
    # Pass and skip totals differ by platform (Click skips some tests on macOS); failures do not.
    text = re.sub(r"\b\d+ (passed|skipped|deselected|xfailed|xpassed|warnings?)\b", r"N \1", text)
    return re.sub(r"\b\d+\.\d+s\b", "Xs", text)


def failure_excerpt(log, names, limit=4000):
    # Normalize before cutting anything, so the cut falls in the same place on every machine.
    text = stable(log.read_text(errors="replace")) if log.is_file() else ""
    parts = []
    for name in names:
        match = re.search(rf"_{{3,}} {re.escape(name)} _{{3,}}\n(.*?)(?=\n_{{3,}} |\n={{3,}} )", text, re.S)
        if match:
            parts.append(f"--- {name} ---\n{match.group(1).strip()[-1500:]}")
    excerpt = "\n".join(parts) or text[-1200:]
    excerpt = re.sub(r"[^\s'\"]*?/(tests/test_taskfoundry_feature\.py)", r"\1", excerpt)
    excerpt = re.sub(r"[^\s'\"]*taskfoundry-regressions-[^/\s]+/", "", excerpt)
    excerpt = re.sub(r"[^\s'\"]*/(src/click/)", r"\1", excerpt)
    return re.sub(r"\d+\.\d+s", "Xs", excerpt)[:limit]


def verbose_failures(baseline, recipe, names, scratch, limit=6000):
    """Re-run failing feature tests alone on the reference solution with full pytest detail.

    The packaged verifier runs quietly with short tracebacks, which truncates long values such as
    the real output Click printed. The model needs that text to correct its assertions.
    """
    with tempfile.TemporaryDirectory(dir=scratch) as directory:
        run = Path(directory)
        checkout = run / "repo"
        make_checkout(baseline, checkout)
        apply_changes(checkout, recipe.changes)
        work = run / "work"
        work.mkdir()
        (work / "test_taskfoundry_feature.py").write_text(recipe.feature_tests)
        env = {"PATH": "/usr/bin:/bin", "PYTHONPATH": str(checkout / "src"), "PYTHONHASHSEED": "0",
               "PYTHONDONTWRITEBYTECODE": "1", "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "COLUMNS": "120",
               "LANG": "C.UTF-8", "HOME": str(work), "TMPDIR": str(work)}
        try:
            result = subprocess.run(
                [sys.executable, "-m", "pytest", "-vv", "--tb=long", "-p", "no:cacheprovider", "--color=no",
                 "-k", " or ".join(names), "test_taskfoundry_feature.py"],
                cwd=work, env=env, capture_output=True, text=True, timeout=120, check=False)
        except subprocess.TimeoutExpired:
            return ""
        text = stable(result.stdout.replace(str(checkout) + "/", "").replace(str(work) + "/", ""))
    parts = []
    for name in names:
        match = re.search(rf"_{{3,}} {re.escape(name)} _{{3,}}\n(.*?)(?=\n_{{3,}} |\n={{3,}} )", text, re.S)
        if match:
            body = re.sub(r"^\s*def test_.*?(?=^>|^E )", "", match.group(1), count=1, flags=re.S | re.M)
            parts.append(f"--- {name} (full detail) ---\n{body.strip()[-2500:]}")
    excerpt = re.sub(r"[^\s'\"]*/(src/click/)", r"\1", "\n".join(parts))
    return re.sub(r"\d+\.\d+s", "Xs", excerpt)[:limit]


def run_gates(baseline, recipe, workdir):
    """Package the candidate and run the local gates. Returns (accepted, task_state, problems)."""
    if workdir.exists():
        shutil.rmtree(workdir)
    workdir.mkdir(parents=True)
    scratch = workdir / ".scratch"
    scratch.mkdir()
    package = workdir / "task" / recipe.id
    evidence = workdir / "evidence"
    evidence.mkdir()
    try:
        patch = patch_for(baseline, recipe.changes, scratch)
        package_task(package, recipe, 0, patch)
    except (ValueError, subprocess.CalledProcessError) as error:
        return False, None, [f"Packaging failed: {error}"]
    task = fresh_task(recipe, use_harbor=False)
    reports = {}

    def update(check, report):
        reports[check] = report
        apply_report(task, "local", check, report)
        derive_status(task)

    try:
        validate_task_local(baseline, package, evidence, recipe, scratch, update)
    except subprocess.CalledProcessError as error:
        return False, task, [f"A mutant patch could not be applied: {error.stderr or error}"]
    finally:
        shutil.rmtree(scratch, ignore_errors=True)

    problems = []
    nop = reports.get("nop", {})
    oracle = reports.get("oracle", {})
    if nop.get("reward") is None or oracle.get("reward") is None:
        for key, report in (("nop", nop), ("oracle", oracle)):
            if report.get("reward") is None:
                problems.append(f"The {key} run produced no valid result: {'; '.join(report.get('errors', []))[:600]}"
                                f"\n{failure_excerpt(evidence / f'{key}.log', [])}")
    else:
        passed_on_baseline = [n for n, o in nop.get("feature_cases", {}).items() if o == "passed"]
        if passed_on_baseline:
            problems.append("These tests PASS on unmodified Click, so they do not test the new feature: "
                            + ", ".join(passed_on_baseline))
        if nop.get("regression", {}).get("failed"):
            problems.append("The test module broke Click's own test suite on the baseline.")
        failing = [n for n, o in oracle.get("feature_cases", {}).items() if o != "passed"]
        if failing:
            detail = verbose_failures(baseline, recipe, failing, workdir) or failure_excerpt(evidence / "oracle.log", failing)
            problems.append("These tests FAIL with the reference edits applied:\n" + detail)
        if oracle.get("regression", {}).get("failed"):
            problems.append(f"The reference edits broke {oracle['regression']['failed']} of Click's own tests:\n"
                            + failure_excerpt(evidence / "oracle.log", []))
        for mutant in recipe.mutants:
            entry = next(m for m in task["mutants"] if m["id"] == mutant.id)
            if entry["status"] != "passed":
                report = reports.get(mutant.id, {})
                if report.get("regression", {}).get("failed"):
                    problems.append(f"Mutant {mutant.id} breaks Click's own tests; a mutant must be a subtle "
                                    "feature mistake that keeps existing behaviour intact.")
                else:
                    problems.append(f"Mutant {mutant.id} ({mutant.label}) was NOT rejected by {mutant.test_id}; "
                                    "strengthen that test or make the mutant a real mistake it catches.")
    return not problems, task, problems


# --- Candidate loop --------------------------------------------------------------------------

class Factory:
    def __init__(self, baseline, out, seed, target, max_candidates, client, workers, on_update, areas="discovered",
                 passed=None):
        self.baseline, self.out, self.seed = baseline, out, seed
        self.target, self.max_candidates = target, max_candidates
        self.client, self.workers, self.on_update = client, workers, on_update
        self.plan = None  # In replay: which candidates the recorded run proposed and accepted.
        self.quota_out = False
        self.lock = threading.RLock()
        self.records = {}
        self.rng = Random(f"taskfoundry-ai:{seed}")
        self.areas_mode = areas
        self.areas = discover_areas(baseline, "click", CLICK_HINTS, limit=16) if areas == "discovered" else AREAS
        self.offset = self.rng.randrange(len(self.areas))
        self.api = api_map(baseline)
        # Every identifier Click already uses; a proposal's new names are the ones outside this set.
        self.known_names = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", "\n".join(
            path.read_text() for path in sorted((baseline / "src" / "click").glob("*.py")))))
        # In a replay, use the recorded list so the same regression tests are chosen on any machine.
        self.passed = passed if passed is not None else upstream_outcomes(baseline)
        self.upstream = ensure_upstream(CACHE)
        self.category_offset = self.rng.randrange(len(CATEGORY_ORDER))
        self.state = {
            "id": out.name, "mode": "ai", "seed": seed, "target": target, "harbor": False,
            "status": "running", "phase": "generation", "model": client.model,
            "prompt_version": PROMPT_VERSION, "upstream_commit": UPSTREAM_COMMIT, "areas_mode": areas,
            "areas": [{"id": a["id"], "title": a["title"], "files": list(a["files"]), "tests": list(a["tests"])}
                      for a in self.areas],
            "message": "Surveying the Click source and proposing features.",
            "repo": CLICK_REPO, "commit": CLICK_COMMIT, "tag": CLICK_TAG, "harbor_version": HARBOR_VERSION,
            "tasks": [], "candidates": [],
            "stats": {"proposed": 0, "accepted": 0, "rejected": 0, "repairs": 0, "model_calls": 0,
                      "charter_blocks": 0},
        }

    # bookkeeping
    def publish(self):
        with self.lock:
            self.state["stats"]["model_calls"] = self.client.usage["calls"]
            partial = self.out / ".report.json"
            write_json(partial, self.state)
            partial.replace(self.out / "report.json")
            if self.on_update:
                self.on_update(self.state)

    def note(self, candidate, status, detail):
        with self.lock:
            candidate["status"] = status
            candidate["log"].append({"step": status, "detail": detail[:400]})
        self.publish()

    def ask(self, candidate_id, step, prompt, temperature):
        try:
            if isinstance(self.client, ReplayClient):
                record = self.client.complete(SYSTEM, prompt, temperature=temperature, slot=(candidate_id, step))
            else:
                record = self.client.complete(SYSTEM, prompt, temperature=temperature)
        except QuotaExhausted:
            self.quota_out = True  # Set before any lock is released, so no new proposal starts.
            raise
        except ModelError as error:
            # Failed calls are part of the run's path (the next prompt quotes the error), so they are
            # recorded too, and a replay plays the same failure back.
            if not isinstance(self.client, ReplayClient):
                with self.lock:
                    self.records.setdefault(candidate_id, []).append(
                        {"step": step, "model": self.client.model, "prompt_sha256": prompt_hash(SYSTEM, prompt),
                         "error": str(error)})
            raise
        with self.lock:
            self.records.setdefault(candidate_id, []).append({"step": step, **record})
        return parse_json(record["text"])

    def repeats(self, spec, previous, context):
        """An earlier proposal this one repeats, by wording or by the API names it adds."""
        title = duplicate_of(spec["title"], [*LIBRARY_FAMILIES, *previous], context)
        if title:
            return f"too similar to “{title}”"
        claimed = {}
        for earlier in self.state["candidates"]:
            if earlier.get("spec") and earlier["spec"] is not spec:
                for name in new_names(earlier["spec"], self.known_names):
                    claimed.setdefault(name, earlier["spec"]["title"])
        hit = reused_name(spec, self.known_names, claimed)
        return f"adds `{hit[0]}`, which “{hit[1]}” already adds" if hit else None

    # stages
    def ideate(self, index):
        area = self.areas[(self.offset + index) % len(self.areas)]
        angle = ANGLES[self.rng.randrange(len(ANGLES))]
        # Categories rotate on a different cycle from areas, so the pairs keep changing.
        category = CATEGORY_ORDER[(self.category_offset + index // len(self.areas) + index) % len(CATEGORY_ORDER)]
        candidate = {
            "id": f"c{index + 1:02d}", "area": area["id"], "area_title": area["title"], "angle": angle,
            "category": category,
            "title": "Proposing a feature…", "status": "proposing", "attempts": 0, "log": [],
        }
        with self.lock:
            self.state["candidates"].append(candidate)
            self.state["stats"]["proposed"] += 1
        self.publish()
        previous = [c["title"] for c in self.state["candidates"][:-1] if c.get("spec")]
        prompt = ideation_prompt(area, angle, self.api, previous, category)
        context = f"{area['title']} {area['focus']}"
        try:
            spec = self.ask(candidate["id"], "ideate", prompt, 0.9)
            if not isinstance(spec.get("title"), str) or not isinstance(spec.get("rules"), list):
                raise ModelError("The proposal is missing a title or rules.")
            repeat = self.repeats(spec, previous, context)
            if repeat:
                self.note(candidate, "proposed", f"Repeats an earlier proposal: it {repeat}. Asking for a different feature.")
                spec = self.ask(candidate["id"], "ideate-again", prompt + f"""

Your first proposal, "{spec['title']}", repeats existing work: it {repeat}. Propose a clearly different feature.""", 0.9)
                if not isinstance(spec.get("title"), str) or not isinstance(spec.get("rules"), list):
                    raise ModelError("The proposal is missing a title or rules.")
                repeat = self.repeats(spec, previous, context)
                if repeat:
                    with self.lock:
                        candidate.update(title=spec["title"][:90], spec=spec)
                    self.reject(candidate, f"Duplicate proposal: it {repeat}.")
                    return None
        except ModelError as error:
            self.reject(candidate, f"Proposal failed: {error}")
            return None
        spec["category"] = category
        with self.lock:
            candidate.update(title=spec["title"][:90], summary=shorten(str(spec.get("summary", "")), 240), spec=spec)
        self.note(candidate, "proposed", f"{len(spec['rules'])} rules. " + shorten(" · ".join(map(str, spec["rules"])), 300))
        return candidate

    def reject(self, candidate, reason):
        with self.lock:
            candidate["reason"] = reason[:600]
            self.state["stats"]["rejected"] += 1
        self.note(candidate, "rejected", reason)

    def develop(self, candidate):
        area = next(a for a in self.areas if a["id"] == candidate["area"])
        spec = candidate["spec"]
        sources = {path: (self.baseline / path).read_text() for path in area["files"]}
        regressions = regressions_for(area, self.passed)
        workdir = self.out / "candidates" / candidate["id"]
        draft, problems, reviewed, previous, verdict = None, None, False, None, None
        for attempt in range(MAX_REPAIRS + 1):
            if not self.plan and self.accepted_enough():
                self.reject(candidate, "Stopped: the target number of tasks was already reached.")
                return None
            with self.lock:
                candidate["attempts"] = attempt + 1
                if attempt:
                    self.state["stats"]["repairs"] += 1
            self.note(candidate, "repairing" if attempt else "authoring",
                      "Fixing: " + problems[0] if attempt else "Writing instruction, reference edits, tests and mutants.")
            normalized = [re.sub(r"\d+", "#", x) for x in (problems or [])]
            if attempt and normalized == previous:
                problems = problems + ["This is the SAME failure as your previous attempt: your last fix did not work. "
                                       "Take a different approach, such as rewriting that test to match real Click output."]
            previous = normalized
            prompt = repair_prompt(spec, sources, draft, "\n\n".join(f"- {stable(p)}" for p in problems)) \
                if attempt else authoring_prompt(spec, sources)
            try:
                draft = self.ask(candidate["id"], f"author-{attempt}", prompt, 0.2)
                recipe = build_recipe(draft, spec, area, self.baseline, regressions)
            except ModelError as error:
                problems = [str(error)]
                continue
            except Rejected as error:
                problems = [str(error)]
                self.note(candidate, "checked", f"Static check: {error}")
                continue
            self.note(candidate, "validating", f"Running NOP, Oracle and {len(recipe.mutants)} mutant gates.")
            accepted, task, problems = run_gates(self.baseline, recipe, workdir)
            if not accepted:
                self.note(candidate, "failed-gates", problems[0])
                continue
            self.note(candidate, "charter", "Charter: attack-surface diff, capability fence, 3 determinism runs, "
                                            f"upstream main {UPSTREAM_COMMIT[:7]}.")
            charter, problems, fatal = check_charter(
                self.baseline, self.upstream, recipe, spec["category"], draft.get("_kinds", []), workdir, make_checkout)
            if fatal:
                with self.lock:
                    self.state["stats"]["charter_blocks"] += 1
                self.reject(candidate, "Charter: " + fatal[0])
                return None
            if problems:
                self.note(candidate, "failed-charter", problems[0])
                continue
            task["charter"] = charter
            if not reviewed:
                reviewed = True
                self.note(candidate, "reviewing", "Checking fairness, and that it is a feature, not a bug fix or a vulnerability.")
                try:
                    review = self.ask(candidate["id"], "review",
                                      review_prompt(draft, touched_docs(self.baseline, draft.get("edits"))), 0.0)
                except ModelError as error:
                    review = {"fair": True, "issues": [f"Review unavailable: {error}"]}
                if review.get("bug_fix") is True or review.get("vulnerability") is True:
                    with self.lock:
                        self.state["stats"]["charter_blocks"] += 1
                    what = "a bug fix" if review.get("bug_fix") is True else "vulnerability work"
                    self.reject(candidate, f"Charter: the review judged this {what}. "
                                           + str(review.get("scope_reason", ""))[:300])
                    return None
                verdict = {"bug_fix": False, "vulnerability": False,
                           "reason": str(review.get("scope_reason", ""))[:300]}
                issues = [str(i) for i in review.get("issues", []) if str(i).strip()]
                if review.get("fair") is False and issues and attempt < MAX_REPAIRS:
                    problems = ["Fairness review: " + issue for issue in issues[:5]]
                    self.note(candidate, "failed-review", problems[0])
                    continue
            task["charter"]["review"] = verdict
            return recipe, task, workdir
        self.reject(candidate, f"Rejected after {MAX_REPAIRS + 1} attempts. Last problem: {problems[0] if problems else 'unknown'}")
        return None

    def accepted_enough(self):
        with self.lock:
            return self.state["stats"]["accepted"] >= self.target

    def accept(self, candidate, recipe, task, workdir):
        with self.lock:
            if self.plan:
                if candidate["id"] not in self.plan["accepted"]:
                    return False
            elif self.state["stats"]["accepted"] >= self.target:
                return False
            taken = {t["id"] for t in self.state["tasks"]}
            if recipe.id in taken:
                recipe = Recipe(**{**recipe.__dict__, "id": f"{recipe.id}-{candidate['id']}"})
            final = self.out / "tasks" / recipe.id
            final.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(workdir / "task" / [p.name for p in (workdir / "task").iterdir()][0], final)
            evidence = self.out / "evidence" / recipe.id / "local"
            shutil.copytree(workdir / "evidence", evidence)
            task.update(id=recipe.id, candidate=candidate["id"], files=inventory(final),
                        area=candidate["area_title"], category=candidate.get("category"), status="local-only")
            write_json(evidence / "charter.json", task.get("charter", {}))
            task["checks"] = [c for c in task["checks"] if c["source"] == "local"] + [
                {**c, "status": "pending" if self.state["harbor"] else "unavailable",
                 "detail": "Waiting to run." if self.state["harbor"] else "This run uses local pytest only."}
                for c in fresh_task(recipe, use_harbor=True)["checks"] if c["source"] == "harbor"
            ]
            derive_status(task)
            self.state["tasks"].append(task)
            self.state["stats"]["accepted"] += 1
            candidate["task"] = recipe.id
        self.note(candidate, "accepted", f"Passed every gate after {candidate['attempts']} attempt{'s' if candidate['attempts'] != 1 else ''}.")
        return True

    def worker(self):
        while not self.quota_out:
            candidate = None
            try:
                with self.ideation:
                    limit = self.plan["proposed"] if self.plan else self.max_candidates
                    if self.quota_out or (not self.plan and self.accepted_enough()) or self.next_index >= limit:
                        return
                    index = self.next_index
                    self.next_index += 1
                    candidate = self.ideate(index)
                if candidate is None:
                    continue
                result = self.develop(candidate)
            except QuotaExhausted as error:
                self.interrupt(error)
                return
            if result and not self.accept(candidate, *result):
                self.reject(candidate, "Passed, but the target number of tasks was already reached.")

    def interrupt(self, error):
        """Stop cleanly when the model quota runs out: unfinished candidates are not judged."""
        with self.lock:
            self.quota_out = True
            for candidate in self.state["candidates"]:
                if candidate["status"] not in ("accepted", "rejected", "interrupted"):
                    candidate["status"] = "interrupted"
                    candidate["log"].append({"step": "interrupted",
                                             "detail": f"Not judged: {error} The run stopped here."})
        self.publish()

    def run(self):
        """Keep `workers` candidates in flight; proposals are made one at a time in index order."""
        self.ideation = threading.Lock()
        self.next_index = 0
        with ThreadPoolExecutor(max_workers=self.workers) as pool:
            for future in [pool.submit(self.worker) for _ in range(self.workers)]:
                future.result()
        self.state["tasks"].sort(key=lambda t: t["candidate"])


def run_manifest(state, max_candidates):
    """What a replay needs to follow the same path as this run, independent of thread timing."""
    return {
        "seed": state["seed"], "target": state["target"], "max_candidates": max_candidates,
        "model": state["model"], "prompt_version": state.get("prompt_version"),
        "areas": state.get("areas_mode", "curated"),
        "proposed": len(state["candidates"]),
        "accepted": sorted(task["candidate"] for task in state["tasks"]),
        "tasks": {task["candidate"]: task["id"] for task in state["tasks"]},
    }


def write_provenance(factory):
    folder = factory.out / "provenance"
    folder.mkdir(exist_ok=True)
    for candidate_id, records in sorted(factory.records.items()):
        write_json(folder / f"{candidate_id}.json", records)


def load_provenance(folder):
    records = []
    for path in sorted(Path(folder).glob("*.json")):
        records.extend({**record, "candidate": path.stem} for record in json.loads(path.read_text()))
    return records


def run_factory(baseline, out, seed, target=5, max_candidates=None, model="gemini/gemini-3.5-flash-lite",
                keys=None, workers=3, with_harbor=False, replay=None, on_update=None, run_id=None,
                areas="discovered"):
    baseline, out = baseline.resolve(), out.resolve()
    check_seed(seed)
    check_baseline(baseline)
    if not 1 <= target <= 50:
        raise ValueError("Choose between 1 and 50 tasks.")
    max_candidates = max_candidates or target * 3
    client = ReplayClient(load_provenance(replay)) if replay else Client(model, keys)
    out.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    if areas not in ("discovered", "curated"):
        raise ValueError("Choose discovered or curated areas.")
    recorded_passed = Path(replay).parent / "upstream-passed.json" if replay else None
    passed = json.loads(recorded_passed.read_text()) if recorded_passed and recorded_passed.is_file() else None
    factory = Factory(baseline, out, seed, target, max_candidates, client, workers, on_update, areas, passed)
    write_json(out / "upstream-passed.json", factory.passed)
    plan_file = Path(replay).parent / "run.json" if replay else None
    if plan_file and plan_file.is_file():
        recorded = json.loads(plan_file.read_text())
        factory.plan = {"proposed": recorded["proposed"], "accepted": set(recorded["accepted"])}
    factory.state["harbor"] = with_harbor
    if run_id:
        factory.state["id"] = run_id
    factory.publish()
    try:
        factory.run()
    finally:
        write_provenance(factory)
    state = factory.state

    if with_harbor and state["tasks"]:
        from .harbor import validate_harbor

        def harbor_report(task_id, check, report):
            task = next(item for item in state["tasks"] if item["id"] == task_id)
            apply_report(task, "harbor", check, report)
            derive_status(task)
            factory.publish()

        state.update(phase="harbor", message=f"Running Harbor NOP and Oracle in Docker for {len(state['tasks'])} tasks.")
        factory.publish()
        validate_harbor(out, harbor_report)

    state.update(phase="packaging", message="Writing task archives, provenance and evidence.")
    factory.publish()
    exports = out / "exports"
    exports.mkdir(exist_ok=True)
    for task in state["tasks"]:
        package = out / "tasks" / task["id"]
        archive(exports / f"{task['id']}.zip", package.parent, files_at(package))
        if run_id:
            task["download_url"] = f"/api/runs/{run_id}/tasks/{task['id']}/download"
    stats = state["stats"]
    stats["model_calls"] = client.usage["calls"]
    if replay:
        stats["replay_drift"] = client.usage["drift"]
    stats["input_tokens"] = client.usage["input_tokens"]
    stats["output_tokens"] = client.usage["output_tokens"]
    stats["elapsed_seconds"] = round(time.monotonic() - started, 1)
    stats["acceptance_rate"] = round(stats["accepted"] / max(1, stats["proposed"]), 3)
    failures = any(task["status"] == "failed" for task in state["tasks"])
    enough = stats["accepted"] >= target
    state.update(
        status="completed" if enough and not failures else "failed",
        phase="complete",
        message=(f"{stats['accepted']} of {stats['proposed']} model proposals passed every gate"
                 + (" and Harbor." if with_harbor and not failures else ".")
                 + ("" if enough else f" The target was {target}.")
                 + (" The run stopped early because the model's daily quota ran out; unfinished candidates"
                    " are marked interrupted, not rejected." if factory.quota_out else "")),
    )
    if run_id:
        state["download_url"] = f"/api/runs/{run_id}/download"
    write_json(out / "report.json", state)
    write_json(out / "run.json", run_manifest(state, max_candidates))
    archive(
        exports / "taskfoundry-batch.zip", out,
        [out / "report.json", *files_at(out / "tasks"), *files_at(out / "evidence"), *files_at(out / "provenance")],
    )
    shutil.rmtree(out / "candidates", ignore_errors=True)
    factory.publish()
    return state
