# QA

## Current release (Dec 4, final)

All Harbor results below use the final verifier, which scores an unimportable candidate 0.0.

| Check | Result |
|---|---|
| `python3 -m pytest -q tests` | Exit 0. 14 tests. The new tests cover every variant building distinct requirements, tests and code, seed coverage of all 384 batches, relationship rules disagreeing, env-file redaction, agent outcome classes, merged evaluation reports, and an unimportable candidate scoring 0.0 instead of an invalid result. |
| `ruff check taskfoundry tests scripts/audit_batch.py scripts/verify_browser.py scripts/render_evidence.py scripts/record_walkthrough.py` and `node --check taskfoundry/static/app.js` | Exit 0. |
| `python3 -m taskfoundry variation --out .agent-run/variation-v3` | Exit 0. 17/17 variants pass local NOP and Oracle, 34/34 mutants caught, 44/44 cross-policy pairs distinguished, every diagonal passes, and seeds 0–4095 cover all 384 batches. See [variation evidence](../../submission/evidence/variation.md). |
| `python3 -m taskfoundry build --seed 42 --harbor --out .agent-run/v3-seed-42` | Exit 0. Five Harbor NOP 0.0 and five Oracle 1.0. 18 feature cases fail then pass. 2,434 upstream passes and zero failures per trial. 10/10 mutants. |
| `python3 -m taskfoundry build --seed 25 --harbor --out .agent-run/v3-seed-25` | Exit 0. Same result. Seed 25 differs from seed 42 in all seven policy settings. |
| `python3 scripts/audit_batch.py` on both published archives | Verified. 10 Harbor trials and 0 upstream failures each. Mutants: first case 4/10, best single case 7/10, full suite 10/10. |
| Regenerate seed 42 with `generate` and compare | All five task ZIPs byte-identical. |
| `python3 -m taskfoundry evaluate` with Gemini 3.5 Flash Lite and Gemini 3.1 Flash Lite on seed 42, merged with `merge-evaluations` | 10 scored trials. 3.5 Flash Lite solved 4/5 (mean 0.80; choice prefix passed 4/4 feature tests but broke one upstream test, reward 0). 3.1 Flash Lite solved 1/5 (mean 0.32; two partial, two broke the build). Three trials stopped by provider rate limits before running were rerun. No key values in evidence. See [agent evaluation](../../submission/evidence/agent-eval.md). |

The task image now installs `tmux` so Harbor's Terminus-2 agent can drive the container. All Harbor results above were produced with that image.

## Previous release (Dec 3–4)

The shipped browser-triggered Harbor run is seed 42, run `eab4b208680f`. See the [measured summary](../../submission/evidence/validation-summary.json), [browser checks](../../submission/evidence/browser-checks.json), and [task archive](../../submission/taskfoundry-seed-42.zip).

| Check | Result |
|---|---|
| `PYTHONPATH=src python3 -m pytest -q`, from clean Click checkout | Exit 0. 2,433 passed, 25 skipped, one expected failure, and 31,000 stress cases deselected on macOS. |
| `npm test` | Exit 0. Five factory tests validate seed bounds, package determinism, exact file layout, and scorer behavior for staged tests and invalid setup. |
| `ruff check taskfoundry tests scripts/verify_browser.py` | Exit 0. |
| `node --check taskfoundry/static/app.js` | Exit 0. |
| Browser-triggered Harbor 0.25.0 via `python3 scripts/verify_browser.py --url http://127.0.0.1:8767 --mode harbor --seed 42 --out .agent-run/browser-final` | Exit 0. Five genuine NOP rewards 0.0 and five Oracle rewards 1.0. No runner exceptions. All 18 feature cases fail on NOP and pass on Oracle. Each Linux trial records 2,434 upstream passes, 24 skips, one expected failure, and zero regressions. |
| Local mutation matrix, seed 42 | Ten linked feature checks catch ten deliberate behavioral errors. Each preserves the full upstream suite. The first declared feature test per task would catch four of the ten, using the same executions. |
| `python3 -m taskfoundry build --seed 5 --out .agent-run/alternate-seed-5` | Exit 0. All five policies differ from seed 42. Five local NOP and five local Oracle checks pass as intended, and all ten local mutations are caught. |
| Recipe generation sweep, seeds 0–127 | 32 distinct semantic policy combinations observed. This sweeps generation only. |
| Browser desktop and mobile | Chromium 145.0.7632.6. Build submission and refresh recovery, invalid seed, cross-origin denial, concurrent request denial, requirement inspection, keyboard tabs, verifier logs, two real downloads and a 390px mobile viewport. No uncaught browser errors. |
| Archive and manifest audit | All ten native trial rewards and task checksums match exported per-task evidence. Each task has ten canonical files. Every exported task-file SHA-256 matches its manifest. No Python bytecode or private home-directory paths are present. |
| Organizer template, finished decks and walkthrough | PowerPoint ZIP integrity checks pass. All 11 organizer-template slides and all 5 pitch slides were rendered and visually reviewed. The 100-second H.264 walkthrough was generated from actual browser captures and checked for decoding and readability. |

## Corrections and rechecks

- Initial Harbor preparation exposed a pytest issue with feature tests staged outside its collection root. The verifier now uses collected file paths, explicitly loads Click’s upstream pytest configuration, and regression-tests real feature failure and setup failure separately.
- Early Linux trials caught 24 upstream pager failures in the slim image. Installing Debian’s `less` resolved them. All ten release trials passed the upstream suite.
- The first successful workbench run showed a mismatch between task status codes and display labels, and its download included pytest bytecode. The workbench now labels verified results correctly. Validation disables bytecode and checks package file digests before export. The full browser and Docker journey was rerun.
- Test counts apply to the tested release, default upstream suite and authored cases. Agent results are one attempt per task with two free-tier models; they show solvability and separation, not a leaderboard.

## Submission hardening on Dec 4

- `npm test` passed six tests. The new portability cases verify reproducible patches under non-default Git settings, rejection of hidden untracked files, and a pristine upstream verifier even when the candidate changes its local tests and pytest configuration.
- `python3 -m taskfoundry build --harbor --seed 42 --out .agent-run/final-harbor-seed-42` and the matching seed 5 run both exited 0. Each seed ran five Harbor NOP and five Oracle trials. NOP rewards were all 0.0, Oracle rewards were all 1.0, and 18 feature checks flipped fail-to-pass for each seed. Each of the 20 container trials recorded 2,434 upstream passes and no failures.
- `python3 scripts/audit_batch.py` passed against both final published batch ZIPs. It checked all 100 task-file hashes, all published Harbor trial values and regression manifests, and mutation outcomes. In each batch the first case per task caught 4/10, the best one case per task selected with hindsight caught 7/10, and the full suites caught 10/10. Seven separately altered scratch archives were rejected by the auditor.
- Extracted seed 42's Choice package and replayed it directly in Harbor. It earned 1.0 and produced the same package checksum as its primary Oracle trial. The independent source-only candidate also earned 1.0 with all four withheld cases and 2,434 upstream passes in Docker.
- Both revised PowerPoints were rendered and validated. The updated slides report the alternate-seed reproduction, the post-hoc mutation comparison, and the one-task pilot.
- Reran the updated workbench with seed 5 in Chromium. The current server completed its local suite, displayed the checks and verifier logs, and provided working task and batch downloads at desktop and mobile sizes. The full native Harbor evidence remains in the two release archives.

## AI factory final run, Dec 4–5

- `python3 -m taskfoundry factory --seed 42 --target 15 --max-candidates 70 --workers 4 --harbor` ran to completion: 38 proposed, 15 accepted, 23 rejected with recorded reasons, 84 repairs, 176 model calls in 48 minutes. All 15 tasks: local and Harbor NOP 0.0, Oracle 1.0, 2,434 upstream passes in Harbor, 2/2 mutants caught, charter passed.
- Docker replay (`docker run --rm taskfoundry`, python:3.12.2-slim): status identical, 15/15 archives byte-identical, 176 calls, prompt_drift 13 (no drifted candidate was accepted). Mac replay: 15/15 identical, drift 4. Causes are recorded in `submission/evidence/ai-replay.json`.
- The Docker image runs Click's suite at 2,434 passed, the same as the recording machine. This needed `less` and the installed baseline package.
- `pytest tests`: 27 passed. ruff: clean. Screenshots were checked visually. The deck was rebuilt as 14 slides (Arial, content below the template header), then reworked to read less templated: plain titles, fewer boxes and labels, real screenshots, sources moved to speaker notes. Every slide was rendered and checked.
