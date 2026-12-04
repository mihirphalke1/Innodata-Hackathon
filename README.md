# TaskFoundry

TaskFoundry generates and verifies five software feature tasks for Innodata’s Coding Task Factory. It starts from a pinned Click checkout, writes a Harbor task for each feature, and shows which tests reject an unchanged checkout or a plausible wrong implementation.

A benchmark curator can inspect the task instructions, controlled failures, regression counts and reference patch before sharing a package. Each task can also run independently in Harbor.

For the submitted examples and the fastest way to check them, start with the [judge quickstart](submission/judge-quickstart.md).

## Quick start

Use Python 3.12+, Git, and a running Docker engine with Docker Compose. Install Node only if you prefer `npm run dev` as a launcher.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-harbor.txt
git clone --depth 1 --branch 8.5.1 https://github.com/pallets/click.git .agent-run/baseline/click
git -C .agent-run/baseline/click rev-parse HEAD
python -m taskfoundry serve
```

The checkout must report `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`, with a clean working tree. Open [TaskFoundry on localhost](http://127.0.0.1:8765). Select **Local pytest + Harbor**, use seed **42**, and click **Build and validate**. Pick any task to compare its requirements, validation and package files. Download one task or the full batch.

The first Docker build downloads the pinned Python base image, Debian Git and pager packages, Click source and pinned Python dependencies. Harbor then runs tests with container networking disabled. Generation and verification require no model API key. To work without Docker, install `requirements.txt` and select **Local pytest**. The workbench marks Harbor evidence unavailable for such a run.

## Terminal workflow

Create a new output directory per run.

```bash
python -m taskfoundry build --seed 42 --harbor --out .agent-run/my-run
python -m taskfoundry generate --seed 42 --out .agent-run/my-packages
python -m pytest -q
```

- `build` generates packages and runs local verification. Add `--harbor` for containerized NOP and Oracle trials.
- `generate` emits packages without running checks.
- `--baseline PATH` accepts another local clone of the same clean commit.
- `TASKFOUNDRY_HARBOR` can point to a Harbor 0.25.0 executable outside `PATH`.

For a single task, use the task path in `tasks/` after extracting the archive.

```bash
harbor run -p .agent-run/my-run/tasks/grouped-option-help -a nop -k 1 -o .agent-run/manual-harbor -y
harbor run -p .agent-run/my-run/tasks/grouped-option-help -a oracle -k 1 -o .agent-run/manual-harbor -y
```

NOP leaves Click untouched. The expected reward is `0.0`, with real feature failures and passing regressions. Oracle applies the reference patch and should earn `1.0`, with passing feature and regression tests. A failed setup or collection emits no reward and fails validation.

## What the factory generates

| Task family | Behavior |
|---|---|
| Grouped option help | Place visible CLI options under named headings with a defined ordering policy |
| Option relationships | Enforce exclusive or all-or-none rules using explicit parameter sources |
| Command aliases | Resolve an alias with the canonical command context and configured discoverability |
| Choice abbreviations | Handle exact matches, unique prefixes and ambiguity with a configurable minimum |
| Environment value splitting | Split repeated or tuple option values with a per-option delimiter |

Each recipe binds requirements, public-behavior tests and source anchors to the pinned commit. The seed selects semantic policies across the five families. The same baseline and seed generate byte-identical task ZIPs. Trial logs and timings reflect their actual executions.

Every package includes `instruction.md`, `task.toml`, a pinned Docker environment, a reference patch, F2P and P2P JSON manifests, and the executable verifier. The verifier gets the upstream tests and pytest configuration directly from the pinned Git commit and runs them against the candidate source along with the declared feature tests. It records skipped and expected-failure upstream cases, and treats missing or skipped required cases as invalid.

Mutation checks run locally in fresh checkouts. Each deliberate wrong implementation must fail its linked feature test while passing upstream regressions. The generated submission includes package digests, structured verdicts, native Harbor evidence and diagnostic logs. Task recipes target Click’s supported feature seams. Extending to a different repository requires new source adapters and validated recipes.

## Submission and provenance

The [submission index](submission/README.md) includes the primary batch, a second fully validated batch, the evidence, walkthrough, official-template deck and technical explanation. The [organizer guide](https://docs.google.com/document/d/1dk_C057AJFQsL5UzmNZ1YoQB7AWSml7go0NUrX-UrCM/edit?tab=t.0) defines the Harbor contract. See [Click’s license](licenses/Click-BSD-3-Clause.txt) and the [references](submission/references.md) for reused components.

OpenAI Codex with native specialist agents assisted in research, design, implementation, testing, and packaging. A separate Codex agent attempted one challenge in a pilot solve. Task generation and scoring use deterministic Python and pytest and make no model calls.
