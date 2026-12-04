# Build state

- Status (Dec 5, 00:05 IST): The final AI run is published and its Docker replay is byte-identical. Docs, screenshots and the 20-slide deck are final. The walkthrough is recording. Then: tests, commit, bundle. Not pushed.
- Mode: Full lifecycle, second hardening pass for judging impact
- Selected idea: TaskFoundry, Innodata Coding Task Factory for Click
- Baseline: Click 8.5.1 at cf19179e8e2fd54c601378cec9e0d21bb12b6fb1
- Variation: 5 families, 17 policy variants, 384 possible batches. `python -m taskfoundry variation`: 17/17 variants pass local NOP, Oracle and mutation gates, 34/34 mutants caught, 44/44 cross-policy pairs distinguished, and seeds 0–4095 cover all 384 batches.
- Release samples: Seed 42 is the primary batch. Seed 25 differs from it in all seven policy settings and replaces seed 5.
- Evidence: Seeds 42 and 25 in Harbor 0.25.0, each: five NOP 0.0, five Oracle 1.0, 2,434 upstream passes and zero failures per trial, 10/10 mutants. The audit script verifies both archives. Regenerated task ZIPs are byte-identical.
- Agent evaluation: `python -m taskfoundry evaluate` runs Harbor Terminus-2 with LiteLLM models while task containers stay offline. Needs `.env.eval` in the project root (gitignored). Result on seed 42: Gemini 3.5 Flash Lite 4/5 solved (mean 0.80), Gemini 3.1 Flash Lite 1/5 (mean 0.32).
- Remaining external handoff: portal upload and submission (requires the user). Team Sunshine: Mihir Phalke (leader) and Aakanksha Singh.

## Resume point (2026-12-05 00:05 IST)
- Final run: `.agent-run/ai-42`, published to `submission/ai-run/`, `submission/taskfoundry-ai-seed-42.zip` and `submission/evidence/ai-factory.json`. Replay evidence: `submission/evidence/ai-replay.json`.
- Fallback: run 1 in `.agent-run/ai-42-run1`.
- Left to do: the walkthrough (`scripts/record_walkthrough.py`, check it has no audio), pytest, ruff, a secrets scan, a local commit (no co-author trailer), then `python3 .agent-run/build-submission-bundle.py`.
