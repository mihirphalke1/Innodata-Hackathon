# TaskFoundry technical explanation

## User and problem

A benchmark curator at a data provider such as Innodata needs coding tasks that are new for the repository, solvable, and graded by tests that reject almost-right code. Writing each task by hand is slow, and a weak test silently rewards wrong solutions. TaskFoundry is a factory: it reads the repository, keeps producing feature-development tasks, and ships only the ones it can prove. Every package starts from Click 8.5.1 commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`.

TaskFoundry has two engines that share one packager, one verifier and one set of gates:

- **The AI factory** (`taskfoundry/ai_factory.py`): a model proposes and writes new tasks, and the gates decide which ones ship. This is the automated pipeline the brief asks for.
- **The recipe library** (`taskfoundry/recipes_*.py`): 17 hand-verified variants in five families. It is a fully deterministic control set that needs no model, and it is used to measure variation exactly.

## The AI factory

The core idea: **the model writes everything and is trusted with nothing.** Every claim a candidate makes is checked by running code, and failures go back to the model as real pytest output.

| Stage | What happens | Code |
|---|---|---|
| 1. Read the repository | `discover_areas` parses the package with `ast`. Each public class over 80 lines, or the rest of a module's public API, becomes a work area. It gets its source file, a focus text built from its docstrings and public methods, and the two upstream test files that reference it most. The upstream suite is run once to list the tests that pass at the base commit. | `discovery.py`, `upstream_outcomes` |
| 2. Propose | For candidate *i*, the seed rotates through areas and, on a different cycle, through six categories: behaviour, output, developer experience, security hardening, performance and extensibility. So consecutive candidates never share an area and category pair. The model proposes one feature with at least three exact rules. A proposal that repeats an earlier one is sent back once and then dropped. "Repeats" means either heavy keyword overlap in the title (ignoring words that only name the area) or adding an API name, such as `disallow_traversal`, that an earlier proposal already added. The second rule exists because a first showcase run shipped two differently worded tasks that both added `disallow_traversal` to `Argument`. | `ideate`, `repeats`, `duplicate_of`, `new_names` |
| 3. Author | The model writes `instruction.md`, the reference solution as search-and-replace edits, 4 to 6 hidden pytest tests using only the public API, and two plausible wrong implementations (mutants), each naming the test that must catch it. | `authoring_prompt` |
| 4. Static checks | Edits must match the source exactly once (whitespace-tolerant), stay within the area's file, and change Click. The tests must parse, be plain functions, use no private API, no parametrize and no network modules. | `apply_edits`, `test_ids` |
| 5. Gates | The same gates as the recipe library: NOP 0.0, Oracle 1.0 with the full upstream suite green, and each mutant rejected by its linked test while the upstream suite still passes. | `run_gates` |
| 6. Scope charter | An attack-surface diff, a capability fence, three determinism runs, upstream novelty, and category evidence. See below. | `charter.py` |
| 7. Repair | Any failure is sent back with the exact pytest excerpt and guidance ("test output is ground truth; delete a test that passes on unmodified Click"). A failure that repeats is flagged so the model changes approach. Up to 3 repairs. | `repair_prompt` |
| 8. Review | A second model call checks fairness (every asserted value is stated in the instruction) and scope. It is shown the docstrings of the code being changed: if they already promise the tested behaviour, the task is a bug fix and is dropped. Vulnerability work is dropped too. | `review_prompt`, `touched_docs` |
| 9. Harbor | Every accepted task is run by Harbor 0.25 with the NOP and Oracle agents, in Docker with the network off. | `harbor.py` |
| 10. Package and record | Task ZIPs, a batch ZIP and per-task evidence are written. Every model response is stored with the SHA-256 of the exact prompt that produced it. | `write_provenance` |

The pipeline is continuous. Four workers keep candidates in flight. Proposals are made one at a time in index order, so the sequence of proposals is the same however fast each candidate is checked. The factory stops when the target number of tasks has passed every gate, or when it reaches the candidate limit.

### Scope charter: allowing risky categories safely

The guide allows security features but forbids vulnerability work, network access and real credentials in tests. Banning security, performance and architecture tasks outright would throw away realistic work. Filtering them by keywords would be easy for a model to talk past. Instead the factory asks for these categories on purpose and checks what each candidate actually does:

- **Attack-surface diff.** The risky calls and imports in each changed file (`eval`, `exec`, `compile`, `subprocess`, `os.system`, sockets, `pickle`, `marshal`, `ctypes`, `shell=True`, HTTP clients, …) are counted with `ast` before and after the reference patch. Any increase blocks the task.
- **Capability fence.** The hidden tests run with the reference solution under a Python audit hook (`sys.addaudithook`). During each test call, the hook reports any network event, process start, native library load, or file write outside the temporary directories. Any report blocks the task. The same hook would catch an agent's solution reaching outside the sandbox.
- **Determinism.** The hidden tests run three more times, alone, in forward, reversed and seeded-shuffled order, with hash seeds 1, 2 and 3. All runs must pass. Tests may not read the clock, sleep, use unseeded randomness, or contain anything shaped like a real API key.
- **Upstream novelty.** The hidden tests run against Click main at `08b803c`, 28 commits newer than the base. If any test passes there, the feature already exists upstream, so the task is dropped at once. The guide says generated features must not exist upstream; this gate proves it per task.
- **Category evidence.** A security-hardening task must make Click stricter and must ship a *fail-open* mutant, where the safeguard is skipped, that its tests catch. A performance task must measure work by counting calls, never by timing, and must ship a *redundant-work* mutant, with the right answer but repeated or eager work, that its tests catch. Pure refactors cannot pass the NOP gate, so architecture work only ships as an extension point with observable behaviour.

The evidence for each accepted task is in `evidence/<task>/local/charter.json` and in the workbench's Validation tab.

### Reproducibility without model access

A model's output cannot be reproduced on demand, but a recorded run can. Each response is stored in `provenance/cNN.json` next to the hash of its prompt. `run.json` records which candidates were proposed and accepted, and `upstream-passed.json` records the upstream test list. `python -m taskfoundry replay` serves the recorded responses by prompt hash. Every gate runs again for real, which is the costly part. The command then checks that each rebuilt task archive is byte-identical to the recorded hash. If any code or prompt changed, a prompt hash no longer matches and the replay says so.

Replays must also match on a different machine, such as the judges' Docker image (Linux) when the run was recorded on macOS. The first cross-machine replay rebuilt 13 of 15 archives identically; the other two diverged because machine-specific text reached hashed prompts. The fixes: prompts are normalized before hashing (temporary paths, the pytest user folder, home directories, object addresses, timings, and pytest's pass and skip totals, which differ by platform); failure excerpts are normalized before they are cut, so the cut falls in the same place; and failed model calls (for example HTTP 503) are recorded and replayed as the same failure. If a prompt still differs, the replay serves the answer recorded for the same candidate and step and reports the count as `prompt_drift`. The archive hashes are still compared byte for byte, so drift cannot hide a different result.

Result for the showcase run ([evidence](evidence/ai-replay.json)): in the judges' Docker image, **all 15 task archives are byte-identical**, with the same 176 model calls; 13 calls drifted. On the recording machine, 15 of 15 are identical with 4 drifted calls. The drift has two known causes. Candidates still in flight when the target was reached are stopped at a slightly different moment in a replay. And on Linux, Python's own file paths and one platform-skipped Click test change a failure excerpt's cut point and a broken-test count. None of the drifted candidates was accepted. Normalizing these too would change the recorded prompt hashes, so that fix is left for the next run.

### Model choice

The factory uses `gemini/gemini-3.5-flash-lite` through the Gemini REST API, called by a small client using only the standard library (`llm.py`). It returns JSON, retries with backoff on 429 and 5xx, keeps an interval between calls, and counts tokens. The free tier was enough for development and for the showcase run. It allows 500 requests a day per project, and failed or retried requests count. When a 429 says the daily quota is spent (a reset hours away), the factory stops cleanly: accepted tasks are kept and unfinished candidates are marked interrupted, not rejected. Shorter 429 waits are ordinary rate limits and are retried after the delay the provider asks for. The point of the design is that a small, cheap model is enough when the gates do the trusting: the acceptance rate measures the model, not the quality of what ships. Groq and OpenRouter (OpenAI-compatible) are supported with a one-word change to the model name.

## Recipe library engine

The generator accepts a verified clean Git clone and an integer seed. It runs five task-family recipes. Each recipe:

1. Reads the supplied Click source and locates exact, unique source anchors. A missing or ambiguous anchor stops generation with the failing anchor named, so upstream drift cannot produce a silently broken task.
2. Takes a behavior policy chosen by the seed and renders four matching artifacts from it: the developer-facing `instruction.md`, the reference source edit, pytest feature tests that use only Click's public API, and two plausible wrong implementations (mutants), each linked to the test that should reject it.
3. Emits a canonical Git diff as `solution/reference.patch`, the pinned `environment/Dockerfile`, `task.toml` with the full `base_commit`, license and policy metadata, and SWE-bench-style `fail_to_pass.json` and `pass_to_pass.json` manifests.

Each task starts from the clean baseline on its own. The pipeline never stacks one task on top of another.

## Variation strategy

Variation comes from two levels.

- **Five feature families.** Each touches a different area of Click: help layout, parameter relationships, command dispatch, type conversion and environment parsing.
- **Semantic policies within each family.** These change what a correct implementation must do, not how the instructions are worded.

| Family | Policy axes | Variants |
|---|---|---:|
| Grouped option help | Heading order (alphabetical or declaration) × default Options section first or last | 4 |
| Option relationships | `at_most_one`, `all_or_none`, `exactly_one` or `at_least_one` | 4 |
| Command aliases | Aliases discoverable in help and completion, or invocation-only | 2 |
| Choice abbreviations | Default minimum prefix length 2, 3 or 4 | 3 |
| Environment value splitting | Keep or discard empty fields × keep or strip field whitespace | 4 |

That gives 17 variants and 4 × 4 × 2 × 3 × 4 = 384 possible five-task batches. A sweep of seeds 0–4095 produced all 384.

The relationship family generates its tests from a table of input scenarios: command-line values, environment values, empty values and default-map values. The expected accept or reject outcome for each scenario is computed from the chosen rule, so the tests follow the requirement exactly.

**Measured proof of meaningful variation.** `python -m taskfoundry variation` builds every variant and applies each variant's reference solution to a fresh checkout. It then runs the hidden feature tests of every other variant in the same family against it. In all 44 ordered pairs, the other variant's tests rejected the solution, and every variant's own reference passed its own tests. Two tasks from the same family therefore cannot be solved by the same code. The full matrix is in [variation evidence](evidence/variation.md).

## Validation and grading

The verifier extracts Click's upstream tests and pytest configuration from the pinned Git commit into a temporary directory and runs them against the candidate source. Candidate edits to the working test tree or pytest configuration therefore cannot change which regression suite runs. The verifier identifies generated feature cases from the collected file, records each test phase and checks the exact manifest identifiers. Upstream skips and expected failures are reported. A result is invalid if any of these happen: a missing outcome, a skipped required test, a collection or setup failure, or a test-runner error. A regression failure gives a reward of zero. With clean regressions, the reward is the fraction of feature cases passed, as the organizer's scoring rule specifies. Before running pytest, the verifier checks that the candidate's Click still imports. If it does not, for example because of a syntax error, the attempt scores 0.0 with the reason recorded, instead of producing no reward, which Harbor would read as an environment crash. The unchanged baseline and every reference patch import, so this check never changes NOP or Oracle. Running real agents exposed this gap, and we fixed it.

The factory applies four gates to every task, each in an isolated checkout:

| Gate | Requirement |
|---|---|
| NOP | Every feature test fails on unchanged Click and the upstream suite passes. Reward 0.0. |
| Oracle | The reference patch passes all feature and upstream tests. Reward 1.0. |
| Mutation | Each mutant starts from the Oracle source with one plausible behavioral error. It counts as caught only if its linked feature test fails while the upstream suite still passes. |
| Harbor | Harbor 0.25.0 stages the package in Docker with runtime networking disabled. The pipeline cross-checks Harbor's reward against the pytest evidence from the same trial. |

The base image is pinned by digest. Build-time fetching uses public sources only. Raw job data stays in private local run directories. The export includes trial identifiers, task checksums, rewards, structured pytest verdicts and diagnostic logs.

## Results

| Measure | Result |
|---|---|
| Seed 42 (primary sample) in Harbor Docker | 5/5 NOP rewards 0.0, 5/5 Oracle rewards 1.0, 18 feature cases fail then pass, 2,434 upstream passes and 0 failures per trial |
| Seed 25 (differs from seed 42 in all seven policy settings) in Harbor Docker | 5/5 NOP rewards 0.0, 5/5 Oracle rewards 1.0, 0 upstream failures |
| All 17 variants, local gates | 17/17 pass NOP and Oracle; 34/34 mutants caught |
| Cross-policy matrix | 44/44 ordered variant pairs distinguished |
| Reproducibility | Regenerating seed 42 gives byte-identical task ZIPs; the offline auditor verifies every file hash and Harbor result |

**Test adequacy experiment.** Compare the full feature suite with a minimal verifier that keeps only one feature test per task. On seed 42, the first declared test per task catches 4 of 10 mutants. The best single test per task, chosen after seeing the results, catches 7 of 10. The full suites catch 10 of 10. Single happy-path tests leave realistic mistakes undetected.

## Agent evaluation

`python -m taskfoundry evaluate` runs Harbor's Terminus-2 agent with one or more models on generated packages. Terminus-2 calls the model from the host through LiteLLM and drives a tmux session inside the task container. The container therefore keeps `network_mode = "no-network"`: the agent cannot download a solution and the verifier stays offline. Each trial is classified as solved, partial, failed, broke-regressions or error. API keys stay in an ignored env file and are redacted from logs.

**Results on the seed 42 tasks** (free-tier models, one attempt per task, up to 50 turns):

| Task | Gemini 3.5 Flash Lite | Gemini 3.1 Flash Lite |
|---|---|---|
| Choice abbreviations | 0.0, broke regressions: 4/4 feature tests passed, but upstream `tests/test_info_dict.py::test_parameter[Choice ParamType]` failed | 0.0, broke build (SyntaxError) |
| Command aliases | 1.0, solved | 0.33, partial |
| Environment value splitting | 1.0, solved | 0.25, partial |
| Grouped option help | 1.0, solved | 1.0, solved |
| Option relationships | 1.0, solved | 0.0, broke build (IndentationError) |
| **Total** | **4/5 solved, mean 0.80** | **1/5 solved, mean 0.32** |

The tasks are solvable by a small model, they separate a stronger model from a weaker one, and the regression gate rejected a real agent's almost-right solution. The two broke-build trials originally returned no reward, because the verifier ran pytest against code that could not import. That is the gap the import pre-check above now closes; those two trials were regraded to 0.0 from their recorded test output, and the report marks them as regraded. Three trials were interrupted by provider rate limits before they ran and were rerun; each model and task keeps exactly one scored attempt. Gemini 3.5 Flash and Gemini 3 Flash preview were tried but their free tier allows 20 requests per day, too few for a full run, so they are not scored. [Agent evaluation evidence](evidence/agent-eval.md)

Earlier, a fresh Codex agent received the Choice task instructions and a clean checkout. Its first submission passed all four withheld feature tests and the pinned upstream suite, and earned 1.0 in Harbor. [Candidate evidence](evidence/blind-choice.json)

## Scope, assumptions and limitations

- Area discovery, proposal, authoring, gates and the charter are repository-agnostic for src-layout Python packages with pytest. Click is the one repository validated end to end. Supporting zod or jsoncpp would also need a runner adapter (the environment Dockerfile template and a vitest or ctest result parser), because every task must run with its repository's own toolchain.
- The recipe library is repository-specific by design: it is the hand-verified control set.
- Model judgements (fairness and scope review) are an extra filter. Every acceptance decision that matters is made by running code.
- No accepted task was edited by hand. Every fix came from the factory's own repair loop and is recorded in the provenance.
- Mutants are purpose-built negative controls. Their detection rate covers those cases specifically and is not a population-wide mutation score.
- The verifier assumes ordinary feature implementations in Harbor's shared task environment. It does not defend against a candidate that actively tampers with the verifier process.
- Upstream test counts are for the default Click suite on Linux in Docker: 2,434 passes, 24 platform skips and one expected failure.

## Tools, models and disclosure

Pipeline: Python 3.12 standard library, Git, pytest 9.0.2, Harbor 0.25.0 and Docker. Browser workbench: HTML, CSS and native JavaScript, checked with Chromium and Playwright. The AI factory calls Gemini 3.5 Flash Lite (Google, free tier) for proposal, authoring, repair and review. The recipe library, validation and scoring make no model calls. The optional agent evaluation uses Harbor's Terminus-2 agent with the free-tier models named in its report.

Development assistance: OpenAI Codex with native specialist agents for research, design, the first implementation, testing and packaging. Anthropic Claude Code (Claude Opus 5.5) for the policy expansion, the cross-policy variation matrix, the agent evaluation harness, the AI factory, the scope charter, area discovery, replay, the workbench redesign, the demo recording and the documentation. See the root README and [references](references.md) for version pins, commands and upstream licenses.
