# Build state

- Status: Submission ready locally (Dec 4). Code, both Harbor batches, variation evidence, agent evaluation, decks, walkthrough and bundle are complete and committed locally. Not pushed.
- Mode: Full lifecycle, second hardening pass for judging impact
- Selected idea: TaskFoundry, Innodata Coding Task Factory for Click
- Baseline: Click 8.5.1 at cf19179e8e2fd54c601378cec9e0d21bb12b6fb1
- Variation: 5 families, 17 policy variants, 384 possible batches. `python -m taskfoundry variation`: 17/17 variants pass local NOP, Oracle and mutation gates, 34/34 mutants caught, 44/44 cross-policy pairs distinguished, and seeds 0–4095 cover all 384 batches.
- Release samples: Seed 42 is the primary batch. Seed 25 differs from it in all seven policy settings and replaces seed 5.
- Evidence: Seeds 42 and 25 in Harbor 0.25.0, each: five NOP 0.0, five Oracle 1.0, 2,434 upstream passes and zero failures per trial, 10/10 mutants. The audit script verifies both archives. Regenerated task ZIPs are byte-identical.
- Agent evaluation: `python -m taskfoundry evaluate` runs Harbor Terminus-2 with LiteLLM models while task containers stay offline. Needs `.env.eval` in the project root (gitignored). Result on seed 42: Gemini 3.5 Flash Lite 4/5 solved (mean 0.80), Gemini 3.1 Flash Lite 1/5 (mean 0.32).
- Remaining external handoff: registered team and leader fields on the deck cover, portal upload and submission (requires user).
