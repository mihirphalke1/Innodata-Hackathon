# TaskFoundry

**An automated Coding Task Factory for the Innodata AI Hackathon (Track 1).**
TaskFoundry reads [pallets/click](https://github.com/pallets/click) at a pinned commit and keeps producing new feature-development tasks for evaluating AI coding agents, as [Harbor](https://github.com/harbor-framework/harbor) packages. A model writes every task; **nothing it writes is trusted**. A task ships only after running code proves it is new, solvable, fairly specified, inside the allowed scope, and graded by tests that catch almost-right code.

![The factory floor: every proposal the model made and what the gates decided](docs/images/workbench.png)

| | |
|---|---|
| **Input** | A clean Click 8.5.1 checkout (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`), a seed, and how many tasks you want |
| **Output** | That many Harbor 0.25 task packages (requirements, reference patch, hidden tests, Docker environment) plus validation evidence for each |
| **Showcase run** | {{PROPOSED}} model proposals → **{{ACCEPTED}} tasks** that passed every gate and Harbor; {{REJECTED}} rejected with the reason recorded; {{REPAIRS}} automatic repairs; {{CALLS}} model calls in {{MINUTES}} minutes |
| **Proof per task** | NOP 0.0 and Oracle 1.0 locally and in Docker; Click's {{UPSTREAM}} upstream tests green; two planted mutants caught; capability fence, determinism and upstream-novelty checks passed |
| **Reproducible** | Every model answer is recorded with its prompt hash: `python -m taskfoundry replay` rebuilds the run offline, byte for byte |
| **Second engine** | A library of 17 hand-verified recipe variants (5 families, 384 batches) that needs no model, used as a control and to measure variation |

**Judges:** [judge quickstart](submission/judge-quickstart.md) · [requirements coverage](submission/requirements-coverage.md) · [technical explanation](submission/technical-explanation.md) · [walkthrough video](submission/walkthrough.mp4)

---

## The problem, in one paragraph

AI labs measure coding models with tasks like "add this feature to this real codebase". A useful task must be **new** (the feature isn't already there, so no model trained on the answer), **solvable** (a correct patch exists), and **well tested**: the hidden tests must reject code that looks right but isn't. Writing one such task by hand takes an engineer hours, and a weak test quietly rewards wrong answers. TaskFoundry is a factory for these tasks: it reads the repository, proposes features, writes the tasks, and proves each one with evidence a reviewer can re-run.

## How the factory works

```
 Click checkout ──► 1. Read the repo      ast finds work areas: public classes and modules,
                                           their docstrings, and the upstream tests that use them
                    2. Propose            area × category (behaviour, output, developer experience,
                                           security hardening, performance, extensibility)
                    3. Author             instruction.md, reference edits, hidden tests, 2 mutants
                    4. Gates              NOP → 0.0 · Oracle → 1.0 · upstream suite green · mutants caught
                    5. Scope charter      attack-surface diff · capability fence (audit hook) ·
                                           3 determinism runs · tests must FAIL on newer upstream Click
                    6. Repair             real pytest output goes back to the model (up to 3 times)
                    7. Review             fairness, and "is this a bug fix or vulnerability work?"
                    8. Harbor             NOP and Oracle again in Docker, network off
                    9. Package            ZIPs, evidence, and the prompt-hash provenance ledger
```

Candidates that fail are **rejected with the reason shown on the factory floor**. Rejections are expected: they are the gates doing their job.

### The scope charter

The guide allows security features but forbids vulnerability work, network access and real credentials. Rather than banning risky categories or filtering keywords, the factory **asks for security, performance and extensibility tasks on purpose** and checks what each one actually does:

- **Attack-surface diff:** the reference patch may not add `eval`, `exec`, `subprocess`, sockets, `pickle`, `shell=True` or similar to a file that didn't use them.
- **Capability fence:** the hidden tests run under a Python audit hook. A network connection, a new process, native code, or a file write outside temp directories blocks the task.
- **Determinism:** three more runs in forward, reversed and shuffled order with different hash seeds must agree. No clock, no sleep. Performance tasks count work instead of timing it.
- **Upstream novelty:** the hidden tests must fail on Click **main** (`08b803c`), not just on 8.5.1. Otherwise the feature already exists upstream.
- **Category evidence:** security tasks must catch a *fail-open* mutant; performance tasks must catch a *redundant-work* mutant.

![How one task was made: proposal, failed gate, automatic repair, charter, review, acceptance](docs/images/task-history.png)

Every package follows the organizer's Harbor layout:

```
<task>/
├── instruction.md            # the only file the AI under test sees
├── task.toml                 # base_commit, license, seed, policy, no-network runtime
├── environment/Dockerfile    # Click at the exact commit, pinned tools
├── solution/                 # reference.patch + solve.sh (used by Oracle)
└── tests/                    # feature tests, fail_to_pass.json, pass_to_pass.json, verifier
```

## The recipe library: five task families

The second engine is a library of hand-verified recipes. It needs no model, so it is a deterministic control set, and it is where variation can be measured exactly. The same gates validate it.


| Family | What the AI must build | Seeded behavior variants |
|---|---|---|
| Grouped option help | `help_group=` on options, rendered as separate `--help` sections | Heading order (alphabetical or declaration) × default "Options" section first or last: **4** |
| Option relationships | A declarative rule over options, such as "these two are mutually exclusive" | `at_most_one`, `all_or_none`, `exactly_one` or `at_least_one`: **4** |
| Command aliases | `Group.add_command_alias()` that keeps the canonical command identity | Aliases shown in help and completion, or hidden: **2** |
| Choice abbreviations | Accept `prod` for `production` when unambiguous | Default minimum prefix length 2, 3 or 4: **3** |
| Environment delimiters | `envvar_delimiter=` for splitting multi-value env vars | Keep or drop empty fields × keep or strip whitespace: **4** |

![Generated requirements for the grouped option help task](docs/images/requirements.png)

## Recipe library proof 1: each task is valid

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

## Recipe library proof 2: the variation is real

The brief says renaming or rewording doesn't count as variation, so we measure it. `python -m taskfoundry variation` takes each variant's reference solution and runs **every other variant's hidden tests** against it. If two variants could be solved by the same code, a cell would read `0/n`.

![Cross-policy matrix: every off-diagonal cell is nonzero](docs/images/variation-matrix.png)

- **44 of 44** variant pairs reject each other's solution, while every variant passes its own tests.
- **17 of 17** variants pass NOP, Oracle and mutation gates, with **34 of 34** mutants caught.
- A sweep of seeds 0–4095 produces all **384** possible batches.

Full tables: [submission/evidence/variation.md](submission/evidence/variation.md).

## Real AI agents attempt the tasks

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

Open <http://127.0.0.1:8765>, choose **AI factory**, pick how many tasks you want, choose **Local pytest + Harbor**, and click **Start the factory**. With no `GEMINI_API_KEY`, the AI factory replays the recorded showcase run instead, and every gate still runs for real. Choose **Recipe library** for the model-free engine. Without Docker, install `requirements.txt` instead and choose **Local pytest**.

**In Docker, with nothing else installed:**

```bash
docker build -t taskfoundry .
docker run --rm taskfoundry          # replays the recorded AI run offline and checks every archive is byte-identical
```

<img src="docs/images/mobile.png" alt="TaskFoundry on a phone-sized screen" width="260" align="right">

### Command line

| Command | What it does |
|---|---|
| `python -m taskfoundry factory --seed 42 --target 15 --harbor --out runs/ai` | AI factory: propose and write tasks until 15 pass every gate, then Harbor. Needs `GEMINI_API_KEY` |
| `python -m taskfoundry replay --out runs/replay` | Rebuild the recorded AI run offline from `submission/ai-run/` and check the archives are byte-identical |
| `python -m taskfoundry build --seed 42 --harbor --out runs/42` | Recipe library: generate, validate locally and in Harbor, and export |
| `python -m taskfoundry generate --seed 42 --out runs/gen` | Generate packages only |
| `python -m taskfoundry variation --out runs/variation` | Validate all 17 variants and build the cross-policy matrix (about 10 minutes, no Docker) |
| `python -m taskfoundry evaluate --tasks runs/42/tasks --model gemini/gemini-3.5-flash-lite --env-file .env.eval --out runs/eval` | Run real models on the tasks. Repeat `--model` for several |
| `python -m taskfoundry merge-evaluations runs/eval-a runs/eval-b --out runs/eval` | Combine evaluation runs into one report |
| `python3 scripts/audit_batch.py submission/taskfoundry-seed-42.zip` | Offline audit of a batch: hashes, manifests, rewards, mutations |
| `python -m pytest tests -q` | Unit and end-to-end tests, including a scripted factory run with repair and replay |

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
| An automated factory | A model writes tasks, gates prove them, failures are repaired from real pytest output, and the run continues until N tasks pass |
| Reads the repository | Work areas are discovered from the code with `ast`, not hand-listed |
| Features must not exist upstream | Hidden tests are run against newer upstream Click; any pass drops the task |
| Security scope | A scope charter enforced at run time: attack-surface diff, audit-hook capability fence, determinism runs |
| Repeatability in Docker | A recorded provenance ledger: replay rebuilds the AI run byte for byte, in Docker, without a key |
| Five distinct tasks | 17 validated variants and a measured 44/44 cross-policy matrix |
| NOP and Oracle checks | Linked mutation gate: 34/34 plausible wrong implementations rejected |
| A regression list | Upstream tests pinned to the Git commit, immune to test-file edits |
| Repeatable output | Byte-identical ZIPs per seed, SHA-256 manifests, and an offline auditor that rejects tampered archives |
| Tasks to evaluate AI | Offline agent evaluation through Harbor Terminus-2 with real models |
| A pipeline | A browser workbench to build, inspect and download batches, keyboard and mobile friendly |

## Repository map

| Path | Contents |
|---|---|
| `taskfoundry/ai_factory.py` | The AI factory: proposal, authoring, gates, repair, review, provenance and replay |
| `taskfoundry/charter.py` | Scope charter: attack-surface diff, capability fence, determinism and upstream novelty |
| `taskfoundry/discovery.py` | Finds work areas by reading the repository's code and tests |
| `taskfoundry/llm.py` | Dependency-free model client with recording and replay |
| `taskfoundry/recipes_cli.py`, `recipes_types.py` | The five source-anchored task recipes and their policies |
| `taskfoundry/families.py` | Policy registry and seeded selection |
| `taskfoundry/engine.py`, `package.py`, `verifier.py` | Batch pipeline, Harbor packaging and the in-container verifier |
| `taskfoundry/harbor.py`, `agent_eval.py`, `variation.py` | Harbor trials, agent evaluation and the variation matrix |
| `taskfoundry/server.py`, `static/` | Local browser workbench |
| `scripts/` | Archive auditor, browser end-to-end check and evidence image renderer |
| `submission/` | Sample batches, evidence, decks, walkthrough and write-ups ([index](submission/README.md)) |
| `docs/build/` | Architecture, decisions, QA log and build state |

## Limits, stated plainly

- Click is the one repository validated end to end. Discovery, proposal, authoring, gates and the charter work on any src-layout Python package with pytest. zod or jsoncpp would also need a runner adapter: the Dockerfile template and a vitest or ctest result parser.
- About one in three model proposals passes every gate. That is the price of trusting nothing. Rejected candidates and their reasons are shown, not hidden.
- Recipes are written for Click by design: they are the hand-verified control set.
- Mutants are purpose-built negative controls, not a population-wide mutation score.
- The verifier assumes ordinary feature work, not a candidate that actively attacks the verifier process.

## Credits and AI disclosure

Click is © Pallets, BSD-3-Clause ([license](licenses/Click-BSD-3-Clause.txt)). Harbor, pytest and Docker are used as published; see [references](submission/references.md).

OpenAI Codex with native specialist agents assisted with research, design, the first implementation, testing and packaging. Anthropic Claude Code (Claude Opus 5.5) assisted with the policy expansion, the cross-policy matrix, the agent evaluation harness, the walkthrough and the documentation. A separate Codex agent solved one task in an earlier blind pilot. Claude Code also built the AI factory, scope charter, discovery, replay and workbench redesign. The AI factory calls Gemini 3.5 Flash Lite to propose, write, repair and review tasks; the recipe library, validation and scoring make no model calls. `evaluate` calls models to measure the generated tasks.
