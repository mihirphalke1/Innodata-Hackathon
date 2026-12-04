# TaskFoundry architecture

The factory reads a clean `pallets/click` clone, inspects source seams at the pinned commit, and generates tasks across five distinct Click behaviors. A benchmark curator runs the same Python pipeline from the CLI or a local browser. The browser displays the generated files and measured evidence. Container grading belongs to Harbor 0.25.0.

## Dependencies

| Layer | Dependency | Use |
| --- | --- | --- |
| Factory and local workbench | Python 3.12 standard library | Recipe execution, subprocess control, manifests, ZIP export, and loopback HTTP |
| Browser | HTML, CSS, native JavaScript | Generate, inspect, validate, and download a batch |
| Repository under evaluation | Click 8.5.1, `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`, BSD-3-Clause | First supported upstream commit |
| Verifier | pytest in an isolated Python environment | Capture and classify behavior cases and upstream regressions |
| Official runner | Harbor 0.25.0 and Docker | Independent NOP and Oracle trials |

Click declares Python 3.10+ and pytest as its test dependency. Harbor 0.25.0 requires Python 3.12+. Pin verifier and build-backend versions, keep the upstream license with redistributed Click files, and record tool versions in the evidence. [Click project metadata](https://github.com/pallets/click/blob/cf19179e8e2fd54c601378cec9e0d21bb12b6fb1/pyproject.toml) · [Harbor 0.25.0 metadata](https://pypi.org/project/harbor/0.25.0/) · [Participant guide](https://docs.google.com/document/d/1dk_C057AJFQsL5UzmNZ1YoQB7AWSml7go0NUrX-UrCM/edit)

## Generation contract

1. Resolve the local clone and verify the full commit identity and clean worktree. Check each recipe's exact source anchors and test target paths. Ambiguous or absent matches fail generation with the failing anchor in the diagnostic.
2. Run the complete upstream test suite at the base commit. Record passed and platform-skipped cases and the imported Click path. Use the scratch checkout's `src` directory in an isolated Python environment to prevent an installed Click wheel from satisfying the tests.
3. Each first-party recipe provides one feature contract, reference edits to tracked source paths, pytest feature cases, upstream regression targets, and a plausible mutation with designated behavior cases. The factory projects this recipe into instructions, a patch, a verifier, a base environment, and a manifest. Expected behavior comes from requirements. Record a novelty check against upstream and cite existing extension points.
4. Materialize reference and mutant states in fresh scratch clones. Check and apply patches against tracked source. An archive nested inside the outer project Git directory needs an isolated inner repository when using `git apply`. Subprocesses receive explicit arguments and timeouts. The configured baseline clone is never a patch target.
5. Assemble each package under a unique run directory and verify its expected layout. Gate evidence and exports on a complete state transition. Use stable file order and content digests over deterministic files, excluding timings and absolute paths. A retry receives a new run ID and leaves earlier evidence intact.

The factory bounds generation to source-backed feature families it can validate. Reproducibility means generating the same package content for the same commit, recipe revision, and generation inputs. New repositories require an adapter and coverage. Runtime generation and validation use no model endpoint. Document coding assistants used in development separately.

## Variation and agent evaluation

`taskfoundry/families.py` registers each family's policy variants, and the seed picks one per family. `taskfoundry/variation.py` validates every variant with the same local gates. It then builds a cross-policy matrix: each variant's reference patch runs in a fresh checkout against every sibling's feature tests, and each off-diagonal cell must record at least one failure. `taskfoundry/agent_eval.py` runs `harbor run -a terminus-2 -m <model>` on packages. Terminus-2 calls the model from the host through LiteLLM and drives tmux inside the offline container. Keys come from an ignored env file and are redacted from logs.

## Harbor package

| File | Contract |
| --- | --- |
| `instruction.md` | Developer-facing requirements, public names, edge cases, compatibility constraints, and available tooling. Reference code and verification assets stay out of this file. |
| `task.toml` | Single-step schema `1.4`, `[metadata]` with upstream repository, full `base_commit`, and license. Bound agent/verifier/environment resources. Set runtime network policy to `no-network`. |
| `environment/Dockerfile` | Build dependencies and an exact detached Click checkout under `/app`. Verify `git rev-parse HEAD` and install pinned test/build dependencies at build time. Only the baseline and tooling enter the image. |
| `solution/solve.sh` and reference patch | Executable entry point resolves its patch beside the script and applies it to `/app`. Harbor stages these assets for Oracle. |
| `tests/test.sh` and verifier assets | Executable entry point runs pytest against the candidate under `/app` using verifier assets staged by Harbor under `/tests`. The verifier runs and reports both test groups without stopping at the first failure. |
| `tests/fail_to_pass.json` and `tests/pass_to_pass.json` | Nonempty arrays of exact, unique pytest node IDs relative to documented test roots. Preserve a separate full upstream suite report that can include platform skips. |

Harbor 0.25.0 declares `1.4` as its default schema and preserves arbitrary keys under `[metadata]`. The verifier reads `/logs/verifier/reward.json` with precedence over `/logs/verifier/reward.txt`. A valid score writes a finite numeric reward. Infrastructure failures write a diagnostic and leave the reward absent. A JSON `null` is invalid as a Harbor reward file. [Tagged configuration](https://github.com/harbor-framework/harbor/blob/v0.25.0/src/harbor/models/task/config.py) · [Tagged verifier](https://github.com/harbor-framework/harbor/blob/v0.25.0/src/harbor/verifier/verifier.py) · [Tagged Oracle](https://github.com/harbor-framework/harbor/blob/v0.25.0/src/harbor/agents/oracle.py)

## Evidence and acceptance

Capture exact node IDs and test phases with a pytest plugin or equivalent structured report. Score completed test bodies. Missing, skipped, uncollected, setup-failed, teardown-failed, and timed-out expected cases make a run invalid. A feature test must observe absence in its test body. The verifier reads the upstream tests and pytest configuration from the pinned Git commit into a separate directory and imports candidate source from its checkout. Importing a new API at module scope can turn NOP into a collection failure. The pytest process exit code alone cannot identify which contract was exercised. [Pytest exit codes](https://docs.pytest.org/en/stable/reference/exit-codes.html)

| State | Feature cases | Regression cases | Expected evidence |
| --- | --- | --- | --- |
| Local pristine baseline | Declared F2P cases fail on missing behaviors | P2P and upstream suite pass, with upstream platform skips recorded | Reward 0 and complete case counts |
| Local patched reference | All F2P pass | P2P and upstream suite pass | Reward 1 and complete case counts |
| Local semantic mutant | Designated cases fail after the deliberately wrong implementation loads | P2P passes | Linked behavior checks detect the named error |
| Harbor NOP | F2P fails on the untouched checkout | P2P passes | Trial result and verifier report confirm reward 0 |
| Harbor Oracle | F2P passes after successful patch application | P2P passes | Trial result and verifier report confirm reward 1 |

For a complete run, any P2P failure earns `0`. When P2P passes, score the fraction of passing F2P cases. Retain expected and actual status, per-case evidence, runner identity, elapsed time, exit code, and diagnostic categories. Keep blocked and unrun phases distinct from observed failures.

Run Harbor at the pinned version with one attempt per agent per package. The guide's `-o` is the parent jobs directory. TaskFoundry uses one named job per agent across the five tasks. Harbor removes trial containers by default and retains their logs. `--no-delete` keeps the Docker environment for manual inspection. Check `verifier_result` and `exception_info` in the trial's `result.json` alongside its downloaded verifier report. The CLI exit status and job mean are insufficient evidence. Identify the runner as local pytest or Harbor Docker wherever results appear. [Tagged CLI flags](https://github.com/harbor-framework/harbor/blob/v0.25.0/src/harbor/cli/jobs.py) · [Tagged trial result model](https://github.com/harbor-framework/harbor/blob/v0.25.0/src/harbor/models/trial/result.py)

## Local browser integration

The CLI owns orchestration and grading. Serve static UI and JSON from one loopback origin. A start endpoint validates small structured inputs, creates a run ID, and returns immediately. A status endpoint returns lifecycle, validation phases, task outcomes, and safe diagnostics. Poll during active runs and offer retries with a fresh ID. Inspection endpoints serve an allowlisted set of files by task ID. Download serves an archive with a manifest identifying the displayed baseline and package digests. Label recorded sample evidence and newly executed trials distinctly.

The server accepts no uploaded scripts, arbitrary paths, provider keys, or caller-selected commands. Resolve artifacts below the run root, escape source and logs, and bound requests and execution. Local execution is limited to the known upstream suite and trusted task recipes. Run coding-agent submissions through Harbor's container boundary. The shared functional verifier offers no assurance against actively tampering contestant code.

## Release checks

- Confirm two runs with the same generation inputs produce identical package digests and leave the upstream clone clean.
- Inspect five different instructions, actual patches, declared F2P/P2P cases, and targeted mutants.
- Run five NOP and five Oracle Docker trials and compare each reward with its case report.
- Verify the exported archive checksums and launch a Harbor trial directly from an extracted task.
- Exercise live browser generation, per-task evidence, archive download, run failure, and unavailable Harbor preflight.
