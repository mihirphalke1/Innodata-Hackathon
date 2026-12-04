# QA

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
- Test counts apply to the tested release, default upstream suite and authored cases. No external coding-agent performance was measured.

## Submission hardening on Dec 4

- `npm test` passed six tests. The new portability cases verify reproducible patches under non-default Git settings, rejection of hidden untracked files, and a pristine upstream verifier even when the candidate changes its local tests and pytest configuration.
- `python3 -m taskfoundry build --harbor --seed 42 --out .agent-run/final-harbor-seed-42` and the matching seed 5 run both exited 0. Each seed ran five Harbor NOP and five Oracle trials. NOP rewards were all 0.0, Oracle rewards were all 1.0, and 18 feature checks flipped fail-to-pass for each seed. Each of the 20 container trials recorded 2,434 upstream passes and no failures.
- `python3 scripts/audit_batch.py` passed against both final published batch ZIPs. It checked all 100 task-file hashes, all published Harbor trial values and regression manifests, and mutation outcomes. In each batch the first case per task caught 4/10, the best one case per task selected with hindsight caught 7/10, and the full suites caught 10/10. Seven separately altered scratch archives were rejected by the auditor.
- Extracted seed 42's Choice package and replayed it directly in Harbor. It earned 1.0 and produced the same package checksum as its primary Oracle trial. The independent source-only candidate also earned 1.0 with all four withheld cases and 2,434 upstream passes in Docker.
- Both revised PowerPoints were rendered and validated. The updated slides report the alternate-seed reproduction, the post-hoc mutation comparison, and the one-task pilot.
- Reran the updated workbench with seed 5 in Chromium. The current server completed its local suite, displayed the checks and verifier logs, and provided working task and batch downloads at desktop and mobile sizes. The full native Harbor evidence remains in the two release archives.
