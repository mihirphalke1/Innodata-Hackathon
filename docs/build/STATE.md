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

## Resume point (2026-12-04 17:00 IST)
- The seed 42 run (PID 53300) was stopped at 16:45. The Gemini free tier allows 500 requests per day for each model (`GenerateRequestsPerDayPerProjectPerModel-FreeTier`), and today's runs used up the quota for gemini-3.5-flash-lite. The quota resets at about 13:30 IST on 5 Dec. Its partial output in `.agent-run/ai-42` is not usable: candidates were rejected because of HTTP 429.
- Fixed: a daily-quota 429 now raises `QuotaExhausted`. The factory stops cleanly, keeps accepted tasks, marks unfinished candidates "interrupted" (not rejected) and proposes nothing new. Test: `test_a_spent_daily_quota_stops_the_run_without_rejecting_candidates`. `pytest tests`: 22 passed.
- Docker image pinned to python:3.12.2-slim, with pytest 9.0.3 in `requirements.txt` to match the recording host.
- Team: Sunshine (leader Mihir Phalke, with Aakanksha Singh), K. J. Somaiya College. The deck and docs are updated.
- Do not use gemini-3.5-flash-lite before the run, so the quota stays free for it.
- Next, after 13:30 IST on 5 Dec:
  1. `rm -rf .agent-run/ai-42 && python3 -m taskfoundry factory --seed 42 --target 15 --max-candidates 70 --workers 4 --harbor --out .agent-run/ai-42`. Expect about 250–350 calls and 1–1.5 h.
  2. `python3 scripts/publish_ai_run.py .agent-run/ai-42`
  3. `docker build -t taskfoundry . && docker run --rm taskfoundry`, and `python -m taskfoundry replay --out .agent-run/replay-42`, saving the result to `submission/evidence/ai-replay.json`
  4. `python3 scripts/fill_numbers.py`, then the screenshots, the silent walkthrough and the deck (`cd .agent-run/slides && node deck.mjs final ../ai-42/report.json`)
  5. pytest, ruff, a secrets scan, a local commit, then the bundle
