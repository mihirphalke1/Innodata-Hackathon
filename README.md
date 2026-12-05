<div align="center">

# TaskFoundry

**An AI writes coding tasks. TaskFoundry proves each one before it ships.**

Innodata AI Hackathon · Track 1: Coding Task Factory · Team Sunshine

[▶ Walkthrough video](submission/walkthrough.mp4) · [Slides](submission/TaskFoundry.pptx) · [Judge quickstart](submission/judge-quickstart.md) · [Requirements coverage](submission/requirements-coverage.md) · [Technical explanation](submission/technical-explanation.md)

</div>

![TaskFoundry workbench: the factory has finished, 15 of 38 model proposals passed every gate](docs/images/workbench.png)

## In one minute

AI labs test coding agents on tasks like *"add this feature to this real codebase"*. A good task needs hidden tests that **reject code that looks right but isn't**. Writing those by hand is slow, and a model that writes them gets them wrong more often than right.

TaskFoundry reads the [Click](https://github.com/pallets/click) library, lets **Gemini** propose and write feature tasks, and then **tries to break every one**. A task ships as a [Harbor](https://github.com/harbor-framework/harbor) package only if running code proves it is:

| | Check | Rule |
|---|---|---|
| 🆕 | **New** | Unchanged Click fails every new test (NOP reward 0.0), and so does newer upstream Click |
| ✅ | **Solvable** | The reference solution passes, and Click's own 2,434 tests still pass (Oracle reward 1.0) |
| 🎯 | **Strict** | Two planted almost-right solutions are each rejected by a named test |
| 🔒 | **Safe** | No new risky calls; no network, processes or stray writes; the same result in 3 test orders |
| 🐳 | **Official** | All of it again in Harbor, in Docker, with the network off |

A task that fails goes back to the model with the real pytest output (up to 3 repairs). If it still fails, it is dropped and the reason is kept.

## The recorded run

| Proposed | Shipped | Rejected | Repairs | Model calls | Time | Planted mistakes caught |
|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| 38 | **15** | 23 | 84 | 176 | 48 min | **30 / 30** |

Gemini 3.5 Flash Lite (free tier), seed 42, Click 8.5.1 at `cf19179`. The 15 shipped tasks cover **6 categories** across **13 parts of Click**, from *forbidden choices on `click.Choice`* to *a secure version-option decorator* and *lazy caching of default values*.

![The factory floor: every proposal, accepted or rejected, with its reason](docs/images/factory-floor.png)

**Anyone can rebuild it without our API key.** Every model answer is stored with a hash of its prompt, so a replay re-runs every gate for real:

```bash
docker build -t taskfoundry .
docker run --rm taskfoundry     # → "identical": 15 of 15 task archives, byte for byte
```

## What you get per task

```
add-forbidden-choices-validation-rule-to-choice/
├── instruction.md          the feature request (the only file the agent sees)
├── task.toml               base_commit, seed, no-network runtime
├── environment/Dockerfile  Click at the exact commit
├── solution/               reference.patch + solve.sh
└── tests/                  hidden tests, fail_to_pass / pass_to_pass, verifier
```

![How one task was made: proposal, failed gate, repair, charter, acceptance](docs/images/task-history.png)

## Run it yourself

Needs Python 3.12+, Git, and Docker for the Harbor checks.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-harbor.txt
git clone --depth 1 --branch 8.5.1 https://github.com/pallets/click.git .agent-run/baseline/click
python -m taskfoundry serve          # open http://127.0.0.1:8765
```

In the workbench, pick **AI factory**, a number of tasks, then **Start the factory**. Without a `GEMINI_API_KEY` it replays the recorded run, and every gate still runs for real. To use your own key, put `GEMINI_API_KEY=...` in `.env.eval` (gitignored; keys are redacted from logs).

| Command | What it does |
|---|---|
| `python -m taskfoundry factory --seed 42 --target 15 --harbor --out runs/ai` | Live AI factory until 15 tasks pass every gate |
| `python -m taskfoundry replay --out runs/replay` | Offline replay of the recorded run, byte-identical check |
| `python -m taskfoundry build --seed 42 --harbor --out runs/42` | Model-free recipe library batch |
| `python -m taskfoundry evaluate --tasks runs/42/tasks --model gemini/gemini-3.5-flash-lite --env-file .env.eval --out runs/eval` | Real AI agents attempt the tasks |
| `python3 scripts/audit_batch.py submission/taskfoundry-ai-seed-42.zip` | Offline audit of a batch: hashes, manifests, rewards |
| `python -m pytest tests -q` | Unit and end-to-end tests |

## Do real agents find the tasks fair?

Harbor's Terminus-2 agent attempted a batch, one try per task, scored by the same hidden tests:

| Model | Solved | Mean reward |
|---|:---:|:---:|
| Gemini 3.5 Flash Lite | **4 / 5** | 0.80 |
| Gemini 3.1 Flash Lite | 1 / 5 | 0.32 |

The tasks are solvable, and they separate a stronger model from a weaker one. One agent passed every new feature test and **still scored 0**, because its change broke one of Click's existing tests. That is the almost-right code TaskFoundry is built to catch. [Details](submission/evidence/agent-eval.md)

<details>
<summary><b>The second engine: a model-free recipe library</b></summary>

<br>

17 hand-verified task variants across 5 families (grouped option help, option relationships, command aliases, choice abbreviations, environment-variable delimiters). They need no model, so they serve as a deterministic control set and as a way to **measure** variation:

- Each variant's solution is run against **every other variant's** hidden tests: **44 of 44** pairs reject each other's solution.
- **17 / 17** variants pass NOP, Oracle and mutation checks; **34 / 34** mutants are caught.
- Seeds 0–4095 produce all **384** possible batches.

![Cross-policy matrix: every off-diagonal cell is nonzero](docs/images/variation-matrix.png)

Full tables: [variation.md](submission/evidence/variation.md).
</details>

<details>
<summary><b>How the scope charter keeps risky categories safe</b></summary>

<br>

The guide allows security features but forbids vulnerability work, network access and real credentials. Instead of banning risky categories, the factory **asks for** security, performance and extensibility tasks and checks what they do:

- **Attack-surface diff:** the reference patch may not add `eval`, `exec`, `subprocess`, sockets, `pickle`, `shell=True` and similar.
- **Capability fence:** hidden tests run under a Python audit hook. Network, new processes or writes outside temp directories block the task.
- **Determinism:** 3 more runs in forward, reversed and shuffled order must agree. Performance tasks count work instead of timing it.
- **Upstream novelty:** hidden tests must fail on Click `main` too, so the feature doesn't already exist.
- **Category evidence:** security tasks must catch a *fail-open* mutant; performance tasks a *redundant-work* mutant.

Code: [`taskfoundry/charter.py`](taskfoundry/charter.py).
</details>

## Submission contents

| | |
|---|---|
| 15 AI-written Harbor tasks with evidence | [`submission/taskfoundry-ai-seed-42.zip`](submission/taskfoundry-ai-seed-42.zip) |
| Replay ledger (every model answer + prompt hash) | [`submission/ai-run/`](submission/ai-run/) |
| Every rejection and its reason | [`evidence/ai-factory.json`](submission/evidence/ai-factory.json) |
| Docker replay result | [`evidence/ai-replay.json`](submission/evidence/ai-replay.json) |
| Recipe library batches | [seed 42](submission/taskfoundry-seed-42.zip) · [seed 25](submission/taskfoundry-seed-25.zip) |
| Slides · video · demo script | [TaskFoundry.pptx](submission/TaskFoundry.pptx) · [walkthrough.mp4](submission/walkthrough.mp4) · [demo-script.md](submission/demo-script.md) |
| Write-ups | [technical explanation](submission/technical-explanation.md) · [requirements coverage](submission/requirements-coverage.md) · [references](submission/references.md) |
| Everything, indexed | [`submission/README.md`](submission/README.md) |

## Repository map

| Path | What's in it |
|---|---|
| [`taskfoundry/ai_factory.py`](taskfoundry/ai_factory.py) | Proposal, authoring, gates, repair, review, provenance, replay |
| [`taskfoundry/charter.py`](taskfoundry/charter.py) | Scope charter |
| [`taskfoundry/discovery.py`](taskfoundry/discovery.py) | Finds work areas by reading Click's code and tests |
| [`taskfoundry/llm.py`](taskfoundry/llm.py) | Dependency-free model client with record and replay |
| [`taskfoundry/verifier.py`](taskfoundry/verifier.py), [`package.py`](taskfoundry/package.py), [`harbor.py`](taskfoundry/harbor.py) | In-container verifier, Harbor packaging, Harbor trials |
| [`taskfoundry/server.py`](taskfoundry/server.py), [`static/`](taskfoundry/static/) | The browser workbench |
| [`tests/`](tests/) · [`scripts/`](scripts/) | Test suite · auditor, browser check, evidence renderer |
| [`Dockerfile`](Dockerfile) | One-command offline replay |

## Limits, stated plainly

- Click is the one repository validated end to end. The factory works on any src-layout Python package with pytest; other languages need a runner adapter.
- About 2 in 5 model proposals pass every gate. Rejections are shown, not hidden.
- Mutants are purpose-built negative controls, not a population-wide mutation score.

## Team, credits and AI disclosure

**Team Sunshine:** Mihir Phalke (leader) and Aakanksha Singh, K. J. Somaiya College of Engineering, Mumbai.

Click is © Pallets, BSD-3-Clause ([license](licenses/Click-BSD-3-Clause.txt)). Harbor, pytest and Docker are used as published ([references](submission/references.md)).

Built with help from OpenAI Codex (research, design, first implementation, testing, packaging) and Anthropic Claude Code, Claude Opus 5.5 (AI factory, scope charter, discovery, replay, workbench, agent evaluation, walkthrough, documentation). The factory calls Gemini 3.5 Flash Lite to propose, write, repair and review tasks; the recipe library and all validation make no model calls.
