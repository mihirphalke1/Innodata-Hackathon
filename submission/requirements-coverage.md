# Requirements coverage

Every requirement from the official participant guide and from the Track 1 briefing by Innodata's software engineering lead, with where TaskFoundry meets it and the evidence a judge can check. Numbers for the AI factory come from the recorded seed 42 run in [`ai-run/`](ai-run/), which anyone can rebuild offline with `python -m taskfoundry replay --out runs/replay`.

## What the briefing asked for

| Briefing point | How TaskFoundry meets it | Evidence |
|---|---|---|
| "Automatically create realistic software development tasks": new features or changed behaviour | The AI factory proposes, writes and proves feature tasks with no human editing. A model writes each candidate, and the gates decide if it ships. | `python -m taskfoundry factory --target N`; [run report](ai-run/run.json) |
| "Not about generating the task but about the factory" | The factory runs continuously until N tasks pass every gate. The number of tasks is a parameter, not a fixed list. | Workbench **Tasks** field; `--target` |
| "Reusable… switch to a different repository" | Work areas are **discovered by reading the code** (`taskfoundry/discovery.py`): public classes and modules, their docstrings, and the upstream test files that use them. Nothing in discovery is specific to Click. | `--areas discovered` (default); [discovery test](../tests/test_ai_factory.py) |
| Task anatomy: requirement, reference code, tests | `instruction.md`, `solution/reference.patch`, and `tests/` with hidden feature tests, `fail_to_pass.json` and `pass_to_pass.json` | Any task folder in the batch archive |
| "Multiple tasks from one repository" | {{ACCEPTED}} accepted AI tasks from {{PROPOSED}} proposals in the showcase run, plus a library of 17 hand-verified recipe variants | [report](ai-run/run.json), [variation](evidence/variation.md) |
| Validation: the repository works before the change, the feature passes after it, and the feature tests fail without it | NOP gate (feature tests fail, upstream suite green → 0.0), Oracle gate (everything passes → 1.0), run locally and again in Harbor inside Docker | Validation tab; `evidence/<task>/` |
| "Clear, solvable, reliable" | A fairness review checks the instruction states everything the tests assert. The Oracle proves the task can be solved. Determinism runs prove the tests are reliable. | Validation tab → Scope charter |
| Live demo showing the evidence | Browser workbench with factory floor, per-task history, gates and downloads; silent captioned walkthrough | [walkthrough.mp4](walkthrough.mp4), [demo-script.md](demo-script.md) |
| Meaningful variation ("not a Black Friday marquee vs a Christmas marquee") | Every candidate gets a different area × category pair (behaviour, output, developer experience, security hardening, performance, extensibility). Near-duplicate proposals are refused before any code is written. For the recipe library, each variant's solution fails every sibling's tests. | Category chips on the factory floor; [variation matrix](evidence/variation.md) |
| Relates to SWE-bench, SWE-bench Verified and LiveCodeBench | Like Verified, every task is validated, and its fairness and solvability are checked. Like LiveCodeBench, tasks are **new**: the upstream-novelty gate proves the feature exists neither at the base commit nor in newer upstream Click, so no model can have trained on the solution. | Scope charter → Not upstream |

## What the participant guide requires

| Requirement | Status | Where |
|---|---|---|
| Automated pipeline, not hand-crafted tasks | Met | `taskfoundry/ai_factory.py` |
| Feature development or behaviour change; **no bug fixes** | Met. The prompt forbids them, and the review reads the documentation of the code being changed. If the docs already promise the tested behaviour, the task is a bug fix and is dropped. | `review_prompt`, `touched_docs` |
| Start from a real commit where all existing tests pass | Met: Click 8.5.1 at `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`; the upstream suite is run on it and must stay green in every NOP and Oracle run | `pass_to_pass.json`, verifier logs |
| One of the three starter repositories | Met: `pallets/click` | `task.toml` |
| Full 40-character commit in `task.toml` `base_commit` | Met | every `task.toml` |
| **Generated features must not exist upstream** | Met, and proven per task: the hidden tests run against Click main at `08b803c`; if any passes, the task is dropped | Scope charter → Not upstream |
| Tasks run with the repository's own language and test runner | Met: Python and pytest | `environment/Dockerfile`, `tests/test.sh` |
| Harbor 0.25.x package: `instruction.md`, `solution/`, `tests/`, `environment/`, `task.toml` | Met | Package tab |
| `harbor run … -a nop` → 0.0 and `-a oracle` → 1.0 | Met for every accepted task | Harbor rows in the Validation tab; `evidence/<task>/harbor` |
| Reward rule: any regression → 0, else share of feature tests; null for crashes | Met. A candidate that no longer imports scores 0.0, not null. | `taskfoundry/verifier.py` |
| Runnable source with setup instructions | Met | [README](../README.md), root `Dockerfile` |
| Sample outputs tagged to the starting commit | Met | `taskfoundry-ai-seed-42.zip`, `taskfoundry-seed-42.zip` |
| Validation evidence: logs, metrics, **failure cases**, **documented manual fixes**, mutation testing | Met. Every rejected candidate and its reason is recorded. Accepted AI tasks had **zero manual fixes**: every correction was made by the factory's own repair loop and is in the provenance. Each task carries two mutants that its tests must catch. | Factory floor; `ai-run/provenance/` |
| Technical explanation: design, assumptions, reused components, model choices, variation strategy | Met | [technical-explanation.md](technical-explanation.md) |
| Walkthrough video of the pipeline end to end | Met: silent, captioned, follows the demo script | [walkthrough.mp4](walkthrough.mp4) |
| Judges execute in a standardized Docker environment | Met: the root `Dockerfile` replays the recorded AI run with no model key and runs every gate for real | `docker build -t taskfoundry . && docker run --rm taskfoundry` |
| Security features allowed as standard feature work; no vulnerabilities, malicious code, network or real credentials in tests | Met and **enforced at run time** by the scope charter (below) | Scope charter |
| All tools and models declared | Met | Technical explanation → Tools and models |
| Keys in environment variables | Met: `.env.eval` (git-ignored) or the environment; never logged | `taskfoundry/llm.py` |

## Scope charter: security, performance and architecture tasks

The guide allows security features but forbids vulnerability work, network access and real credentials. Performance and architecture tasks are not forbidden, but they are where flaky or ungradable tasks come from. Rather than banning these categories, or filtering them by keywords a model can talk its way around, the factory **asks for them on purpose** and then checks each candidate's actual behaviour:

| Category | What makes it risky | What the factory requires, checked by running it |
|---|---|---|
| Security hardening | Could create or demonstrate a weakness, or quietly weaken a check | Must make Click stricter. The reference patch may not add risky calls (`eval`, `exec`, `subprocess`, sockets, `pickle`, `shell=True`, …): **attack-surface diff**. Must ship a **fail-open mutant** (the safeguard skipped) that the tests catch. The review must not judge it vulnerability work. |
| Performance | Timing tests are flaky in shared containers | No clock or sleep in tests (lint). Work is measured by **counting calls or evaluations**. Must ship a **redundant-work mutant** (right answer, extra work) that the tests catch. |
| Architecture / extensibility | A pure refactor changes no behaviour, so it cannot be graded | The NOP gate rejects anything whose tests already pass on unchanged Click, so only extension points with an observable effect survive |
| Every task | Tests that touch the outside world, or that pass by luck | **Capability fence**: the hidden tests run under a Python audit hook, and any network connection, new process, native library load or file write outside temporary directories is reported and blocks the task. **Determinism**: three more runs in forward, reversed and shuffled order with different hash seeds must agree. **Upstream novelty**: no hidden test may pass on newer upstream Click. |

## Known limits

- One repository profile, Click, is validated end to end. Discovery itself works on any src-layout Python package. Supporting zod or jsoncpp would also need a runner adapter: the Dockerfile template and a vitest or ctest result parser in place of the pytest verifier.
- The upstream-novelty gate compares against one pinned upstream commit, so replays are reproducible. A newer upstream release needs a new pin.
- Model judgements (the fairness and scope review) are an extra filter. Every acceptance decision that matters is made by running code.
