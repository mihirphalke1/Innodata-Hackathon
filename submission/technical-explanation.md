# TaskFoundry technical explanation

## User and problem

A benchmark curator at a data provider such as Innodata needs coding tasks that are new for the repository, solvable, and graded by tests that reject almost-right code. Writing each task by hand is slow, and a weak test silently rewards wrong solutions. TaskFoundry generates feature-development tasks from Click and attaches machine-checked evidence for each of those properties. Every package starts from Click 8.5.1 commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`.

## Factory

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

- TaskFoundry is a deterministic, repository-specific factory with versioned, human-readable recipes. It does not infer feature requirements for arbitrary repositories. Adding a family means writing one recipe, and the same gates then validate it automatically. Adding another starter repository requires its own source adapter and recipes.
- Mutants are purpose-built negative controls. Their detection rate covers those cases specifically and is not a population-wide mutation score.
- The verifier assumes ordinary feature implementations in Harbor's shared task environment. It does not defend against a candidate that actively tampers with the verifier process.
- Upstream test counts are for the default Click suite on Linux in Docker: 2,434 passes, 24 platform skips and one expected failure.

## Tools, models and disclosure

Pipeline: Python 3.12 standard library, Git, pytest 9.0.2, Harbor 0.25.0 and Docker. Browser workbench: HTML, CSS and native JavaScript, checked with Chromium and Playwright. Task generation, validation and scoring make no model calls. The optional agent evaluation uses Harbor's Terminus-2 agent with the free-tier models named in its report.

Development assistance: OpenAI Codex with native specialist agents for research, design, the first implementation, testing and packaging. Anthropic Claude Code (Claude Opus 5.5) for the policy expansion, the cross-policy variation matrix, the agent evaluation harness and the documentation update. See the root README and [references](references.md) for version pins, commands and upstream licenses.
