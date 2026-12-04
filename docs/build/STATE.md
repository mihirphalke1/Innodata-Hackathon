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

## Resume point (2026-12-04 22:40 IST)
- The Gemini free tier allows 500 requests per day per project, and failed or retried requests count too. Both keys are spent; they reset at about 13:30 IST on 5 Dec. Do not use gemini-3.5-flash-lite before the final run.
- Runs:
  - Run 1, `.agent-run/ai-42-run1`, code accd934: 15 of 42 accepted, all Harbor-validated. It has a duplicate (c05 and c33 both add `disallow_traversal`) and no performance task. This is the fallback.
  - `.agent-run/ai-42-run2-false-stop` and `.agent-run/ai-42-run2b-quota`: stopped by the quota, not usable.
- The Docker replay of run 1 (taskfoundry:run1 image) rebuilt 13 of 15 archives identical. The causes are fixed in 56e8120: pytest counts, cutting text before normalizing it, failed calls now recorded, and a slot fallback reported as `prompt_drift`.
- Other commits tonight:
  - 4816fa8: duplicate check by API name, user paths kept out of prompts, the performance counting pattern, and the Docker image now installs Click and less.
  - 19877e1: a 429 counts as a spent daily quota only when the provider's retryDelay is at least an hour.
  - 170b6c0: the category shown as the variation label, summaries trimmed at a word, repeated repair text shortened.
  - `pytest tests`: 27 passed.
- Rehearsed on run 1: `scripts/capture_factory.py` and the deck build (`node deck.mjs rehearsal …`, 20 slides) both work.
- Next, after 13:30 IST on 5 Dec:
  1. Run `python3 -m taskfoundry factory --seed 42 --target 15 --max-candidates 70 --workers 4 --harbor --out .agent-run/ai-42`.
  2. Run `python3 scripts/publish_ai_run.py .agent-run/ai-42`.
  3. Run `docker build -t taskfoundry .`, then `docker run --rm -v "$PWD/.agent-run/docker-out:/app/out" taskfoundry replay --workers 4 --out out/replay-42`. Copy the JSON to `submission/evidence/ai-replay.json`.
  4. Run `python3 scripts/fill_numbers.py 2,434`.
  5. Run `python3 scripts/capture_factory.py`, then `python3 scripts/record_walkthrough.py`, and check the video has no audio track.
  6. Build the deck: `cd .agent-run/slides && node deck.mjs final ../ai-42/report.json`. Review it, then copy it to `submission/TaskFoundry.pptx`.
  7. Run pytest, ruff and a secrets scan; commit (no co-author trailer); then run `python3 .agent-run/build-submission-bundle.py`.
