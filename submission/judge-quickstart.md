# Judge quickstart

TaskFoundry is an automated Coding Task Factory. A model proposes and writes feature tasks for Click; the factory ships only those that running code proves are new, solvable, fairly specified, within scope and graded by tests that catch almost-right code. A second engine, a hand-verified recipe library, needs no model and serves as a control set.

## 0. The AI factory in one Docker command (no API key)

```bash
docker build -t taskfoundry .
docker run --rm taskfoundry
```

This replays the recorded seed 42 AI run from [`ai-run/`](ai-run/). Every model answer comes from the provenance ledger, matched by the hash of the prompt that produced it. Every gate runs again for real: NOP, Oracle, mutants and the scope charter. The command ends by checking that each rebuilt task archive is **byte-identical** to the recorded one. Expected output: `"status": "identical"` with `"identical": 15` out of `"expected": 15`. It takes about 15–25 minutes, because every gate really runs. `"prompt_drift"` counts model answers served by candidate and step because a prompt's text differed slightly on this machine; our Docker run reported 13, all for candidates that were never accepted. See [ai-replay.json](evidence/ai-replay.json) and the replay section of the [technical explanation](technical-explanation.md).

Without Docker, after the setup in the [README](../README.md):

```bash
python -m taskfoundry replay --out review-replay
```

To run the factory live with your own key (`GEMINI_API_KEY` in `.env.eval`):

```bash
python -m taskfoundry factory --seed 7 --target 5 --harbor --out review-ai
```

The accepted AI tasks are in [`taskfoundry-ai-seed-42.zip`](taskfoundry-ai-seed-42.zip). Every requirement in the guide and briefing is mapped to evidence in [requirements coverage](requirements-coverage.md).

## Recipe library

## 1. Check the evidence in seconds

From the project directory, run these commands with Python 3.12 or later. The archive auditor uses only the standard library.

```bash
python3 scripts/audit_batch.py submission/taskfoundry-seed-42.zip
python3 scripts/audit_batch.py submission/taskfoundry-seed-25.zip
```

Each audit checks the package layout, file hashes, the full Click baseline commit, exact test cases, recorded Harbor rewards, upstream regressions and mutation outcomes. It also calculates what the test suite would miss if each task kept only one of its feature tests.

## 2. See that the variation is behavioral

Open [variation evidence](evidence/variation.md). All 17 policy variants passed their NOP, Oracle and mutation gates. Each matrix row applies one variant's reference solution and runs every other variant's hidden tests against it. A nonzero count off the diagonal means the two tasks require different code. All 44 off-diagonal pairs are nonzero. To regenerate it (about 10 minutes, no Docker needed):

```bash
python3 -m taskfoundry variation --out review-variation
```

## 3. Replay the main batch in Docker

Run these from the extracted project folder with Python 3.12+, Docker and Docker Compose. The first build fetches pinned public dependencies. Each trial then runs with networking disabled.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-harbor.txt
unzip submission/taskfoundry-seed-42.zip -d review-seed-42
harbor run -p review-seed-42/tasks -a nop -k 1 -n 2 -o replay-42 --job-name nop -y
harbor run -p review-seed-42/tasks -a oracle -k 1 -n 2 -o replay-42 --job-name oracle -y
```

Expect five NOP rewards of 0.0 and five Oracle rewards of 1.0. NOP runs the unmodified Click checkout, so its failures show the requirements are genuinely missing. Oracle applies the reference patch. For a faster replay, replace `review-seed-42/tasks` with `review-seed-42/tasks/choice-prefix` in both commands.

To regenerate rather than replay, follow [the project README](../README.md). The same seed and baseline produce byte-identical task ZIPs.

## 4. See how real agents do

[Agent evaluation](evidence/agent-eval.md) reports Harbor's Terminus-2 agent with real models on the seed 42 tasks, classed solved, partial, failed, broke-regressions or broke-build. Gemini 3.5 Flash Lite solved 4 of 5 (mean reward 0.80) and Gemini 3.1 Flash Lite solved 1 of 5 (0.32). The 3.5 Flash Lite choice-prefix attempt passed all four feature tests but broke an upstream Click test, so it scored 0. To rerun it with your own keys in an env file:

```bash
python3 -m taskfoundry evaluate --tasks review-seed-42/tasks --model gemini/gemini-3.5-flash-lite --env-file .env.eval --out review-eval
```

The task containers keep networking disabled during the agent run, because Terminus-2 calls the model from the host.

## 5. Inspect the independent pilot solve

A fresh Codex agent received the Choice task instructions and the pinned checkout. Its first implementation passed all four withheld feature tests and the pinned upstream suite, and earned 1.0 in a Docker-backed Harbor run. The [report](evidence/blind-choice.json) and [source-only patch](evidence/blind-choice-source.zip) let you inspect it. This pilot used an earlier generation of the Choice task with the same requirements and a default minimum prefix length of 2. The current seed 42 task uses 4.
