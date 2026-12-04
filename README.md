# TaskFoundry

**A Coding Task Factory for the Innodata AI Hackathon (Track 1).**
TaskFoundry turns a pinned commit of [pallets/click](https://github.com/pallets/click) into ready-to-run [Harbor](https://github.com/harbor-framework/harbor) coding tasks. Every task ships with proof that it is new, solvable, and graded by tests that catch almost-right code.

![TaskFoundry workbench showing a seed 42 batch where all five tasks passed local and Harbor gates](docs/images/workbench.png)

| | |
|---|---|
| **Input** | A clean Click 8.5.1 checkout (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) and an integer seed |
| **Output** | Five Harbor 0.25 task packages: requirements, reference patch, hidden tests, Docker environment, plus validation evidence |
| **Variety** | 5 feature families, 17 behavior variants, 384 possible five-task batches |
| **Proof** | NOP 0.0 and Oracle 1.0 in Docker, 34/34 planted bugs caught, 44/44 variant pairs require different code |
| **Cost** | Generation and grading make no model calls and need no API key |

**Judges:** the [judge quickstart](submission/judge-quickstart.md) verifies everything in a few commands.

---

## The problem, in one paragraph

AI labs measure coding models with tasks like "add this feature to this real codebase". A useful task must be **new** (the feature isn't already there), **solvable** (a correct patch exists), and **well tested**: the hidden tests must reject code that looks right but isn't. Writing one such task by hand takes an engineer hours, and a weak test quietly rewards wrong answers. TaskFoundry generates these tasks automatically and checks every one of those properties with evidence a reviewer can re-run.

## How it works

```
 clean Click checkout + seed
            │
            ▼
 ┌─────────────────────┐   5 recipes read Click's source, find exact code anchors,
 │ 1. Generate         │   and take one behavior policy each from the seed
 └─────────────────────┘
            │  instruction.md · reference.patch · hidden tests · Dockerfile · task.toml
            ▼
 ┌─────────────────────┐   NOP:      unchanged Click must FAIL the new tests  → reward 0.0
 │ 2. Validate         │   Oracle:   reference patch must PASS everything      → reward 1.0
 │    (every task)     │   Mutation: 2 plausible wrong patches must each fail their linked test
 └─────────────────────┘   Harbor:   NOP and Oracle repeated in Docker, network off
            │
            ▼
 ┌─────────────────────┐   ZIP per task and per batch, SHA-256 manifest,
 │ 3. Export           │   structured verdicts and logs. Same seed gives the same bytes.
 └─────────────────────┘
```

Every package follows the organizer's Harbor layout:

```
<task>/
├── instruction.md            # the only file the AI under test sees
├── task.toml                 # base_commit, license, seed, policy, no-network runtime
├── environment/Dockerfile    # Click at the exact commit, pinned tools
├── solution/                 # reference.patch + solve.sh (used by Oracle)
└── tests/                    # feature tests, fail_to_pass.json, pass_to_pass.json, verifier
```

## The five task families

| Family | What the AI must build | Seeded behavior variants |
|---|---|---|
| Grouped option help | `help_group=` on options, rendered as separate `--help` sections | Heading order (alphabetical or declaration) × default "Options" section first or last: **4** |
| Option relationships | A declarative rule over options, such as "these two are mutually exclusive" | `at_most_one`, `all_or_none`, `exactly_one` or `at_least_one`: **4** |
| Command aliases | `Group.add_command_alias()` that keeps the canonical command identity | Aliases shown in help and completion, or hidden: **2** |
| Choice abbreviations | Accept `prod` for `production` when unambiguous | Default minimum prefix length 2, 3 or 4: **3** |
| Environment delimiters | `envvar_delimiter=` for splitting multi-value env vars | Keep or drop empty fields × keep or strip whitespace: **4** |

![Generated requirements for the grouped option help task](docs/images/requirements.png)

## Proof 1: each task is valid

For every task the factory runs the same hidden tests four ways:

| Check | What must happen | Seed 42 result |
|---|---|---|
| **NOP** (unchanged Click) | All new feature tests fail; Click's own tests still pass | 5/5 tasks reward **0.0**, 18/18 feature tests fail |
| **Oracle** (reference patch) | Everything passes | 5/5 tasks reward **1.0**, 18/18 feature tests pass |
| **Upstream regressions** | Click's full suite stays green | **2,434** passed, **0** failed in every Docker trial |
| **Mutation** (plausible wrong patches) | Each fails the test for the rule it breaks | **10/10** caught |

Seed 25 differs from seed 42 in all seven policy settings and gives the same results. Click's upstream tests are read straight from the pinned Git commit, so a solution can't pass by editing the test files.

![Harbor NOP and Oracle results and the two caught mutations for the choice abbreviation task](docs/images/validation-mutants.png)

**Why mutations matter.** Suppose each task kept only one feature test. The best single test per task, even picked with hindsight, catches just **7 of 10** planted bugs. The full suites catch **10 of 10**.

## Proof 2: the variation is real

The brief says renaming or rewording doesn't count as variation, so we measure it. `python -m taskfoundry variation` takes each variant's reference solution and runs **every other variant's hidden tests** against it. If two variants could be solved by the same code, a cell would read `0/n`.

![Cross-policy matrix: every off-diagonal cell is nonzero](docs/images/variation-matrix.png)

- **44 of 44** variant pairs reject each other's solution, while every variant passes its own tests.
- **17 of 17** variants pass NOP, Oracle and mutation gates, with **34 of 34** mutants caught.
- A sweep of seeds 0–4095 produces all **384** possible batches.

Full tables: [submission/evidence/variation.md](submission/evidence/variation.md).

## Proof 3: real AI agents attempt the tasks

`python -m taskfoundry evaluate` runs Harbor's **Terminus-2** agent with real models on the generated packages. The agent calls the model from the host while the task container keeps its network **disabled**, so it can't look up a solution. Scoring uses the same hidden tests.

We ran two free-tier Gemini models on the seed 42 tasks, one attempt per task, up to 50 turns each.

![Agent evaluation: per-task outcomes for two models](docs/images/agent-eval.png)

| Model | Solved | Mean reward | What went wrong |
|---|---:|---:|---|
| Gemini 3.5 Flash Lite | **4/5** | 0.80 | Choice prefix: passed all 4 feature tests but broke Click's upstream `test_info_dict` test, so the reward is 0 |
| Gemini 3.1 Flash Lite | **1/5** | 0.32 | Two partial solutions (1/3 and 1/4 tests) and two edits that left Click unable to import |

What this shows:

- **The tasks are solvable** by a small free model, so they are not broken or impossible.
- **The tasks separate models.** The stronger model scores 0.80, the weaker 0.32. Only grouped option help was solved by both.
- **Regression tests matter.** One agent got every feature test right and still scored 0, because its change broke existing Click behavior.
- **Running real agents made the verifier better.** An agent that left a syntax error used to produce no reward, which Harbor treats as a crashed environment. The verifier now checks that Click still imports and scores such attempts 0.0.

Three trials hit provider rate limits before running and were rerun; each model and task keeps exactly one scored attempt. Gemini 3.5 Flash and 3 Flash preview were also tried, but their free tier allows only 20 requests a day, too few for a full run, so they are not scored. Full details: [submission/evidence/agent-eval.md](submission/evidence/agent-eval.md).

## Quick start

You need Python 3.12+, Git and, for container checks, Docker with Docker Compose.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-harbor.txt
git clone --depth 1 --branch 8.5.1 https://github.com/pallets/click.git .agent-run/baseline/click
python -m taskfoundry serve
```

Open <http://127.0.0.1:8765>, keep seed **42**, choose **Local pytest + Harbor**, and click **Build and validate**. Without Docker, install `requirements.txt` instead and choose **Local pytest**.

<img src="docs/images/mobile.png" alt="TaskFoundry on a phone-sized screen" width="260" align="right">

### Command line

| Command | What it does |
|---|---|
| `python -m taskfoundry build --seed 42 --harbor --out runs/42` | Generate, validate locally and in Harbor, and export |
| `python -m taskfoundry generate --seed 42 --out runs/gen` | Generate packages only |
| `python -m taskfoundry variation --out runs/variation` | Validate all 17 variants and build the cross-policy matrix (about 10 minutes, no Docker) |
| `python -m taskfoundry evaluate --tasks runs/42/tasks --model gemini/gemini-3.5-flash-lite --env-file .env.eval --out runs/eval` | Run real models on the tasks. Repeat `--model` for several |
| `python -m taskfoundry merge-evaluations runs/eval-a runs/eval-b --out runs/eval` | Combine evaluation runs into one report |
| `python3 scripts/audit_batch.py submission/taskfoundry-seed-42.zip` | Offline audit of a batch: hashes, manifests, rewards, mutations |
| `python -m pytest -q` | Factory unit tests |

Run one exported task directly in Harbor:

```bash
harbor run -p runs/42/tasks/choice-prefix -a nop -k 1 -o harbor-jobs -y      # expect 0.0
harbor run -p runs/42/tasks/choice-prefix -a oracle -k 1 -o harbor-jobs -y   # expect 1.0
```

Put model keys in `.env.eval` in the project root (git ignores it), for example `GEMINI_API_KEY=...`. Keys are redacted from all logs.

<br clear="right">

## What we built beyond the brief

| The brief asked for | TaskFoundry adds |
|---|---|
| Five distinct tasks | 17 validated variants and a measured 44/44 cross-policy matrix |
| NOP and Oracle checks | Linked mutation gate: 34/34 plausible wrong implementations rejected |
| A regression list | Upstream tests pinned to the Git commit, immune to test-file edits |
| Repeatable output | Byte-identical ZIPs per seed, SHA-256 manifests, and an offline auditor that rejects tampered archives |
| Tasks to evaluate AI | Offline agent evaluation through Harbor Terminus-2 with real models |
| A pipeline | A browser workbench to build, inspect and download batches, keyboard and mobile friendly |

## Repository map

| Path | Contents |
|---|---|
| `taskfoundry/recipes_cli.py`, `recipes_types.py` | The five source-anchored task recipes and their policies |
| `taskfoundry/families.py` | Policy registry and seeded selection |
| `taskfoundry/engine.py`, `package.py`, `verifier.py` | Batch pipeline, Harbor packaging and the in-container verifier |
| `taskfoundry/harbor.py`, `agent_eval.py`, `variation.py` | Harbor trials, agent evaluation and the variation matrix |
| `taskfoundry/server.py`, `static/` | Local browser workbench |
| `scripts/` | Archive auditor, browser end-to-end check and evidence image renderer |
| `submission/` | Sample batches, evidence, decks, walkthrough and write-ups ([index](submission/README.md)) |
| `docs/build/` | Architecture, decisions, QA log and build state |

## Limits, stated plainly

- Recipes are written for Click. A new family is one recipe that the same gates validate automatically. Another starter repository needs its own source adapter.
- Mutants are purpose-built negative controls, not a population-wide mutation score.
- The verifier assumes ordinary feature work, not a candidate that actively attacks the verifier process.

## Credits and AI disclosure

Click is © Pallets, BSD-3-Clause ([license](licenses/Click-BSD-3-Clause.txt)). Harbor, pytest and Docker are used as published; see [references](submission/references.md).

OpenAI Codex with native specialist agents assisted with research, design, the first implementation, testing and packaging. Anthropic Claude Code (Claude Opus 5.5) assisted with the policy expansion, the cross-policy matrix, the agent evaluation harness, the walkthrough and the documentation. A separate Codex agent solved one task in an earlier blind pilot. Task generation, validation and scoring are deterministic Python and pytest with no model calls. Only `evaluate` calls models, to measure the generated tasks.
