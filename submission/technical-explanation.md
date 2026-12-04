# TaskFoundry technical explanation

## User and design

A benchmark curator needs to know whether a test accepts a correct feature and rejects a reasonable but incomplete implementation. TaskFoundry puts the requirements, package provenance and observed test behavior in one local workflow. Click is the source application and each package starts from Click 8.5.1 commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`.

## Factory

The generator accepts a verified clean Git clone and integer seed. Each recipe probes the supplied Click source for uniquely identifiable anchors. It selects one documented behavior policy and renders instructions, public entry-point tests, a reference source patch, and two controlled wrong implementations. This fixture strategy can create repeated batches without manually fixing generated task outputs. All five features start from the same baseline independently. The pipeline does not apply one task on top of another.

The five feature families vary help layout, parameter relationships, command dispatch, type conversion and environment parsing. Seeded policies change behavior within a family, such as heading order, exclusivity versus all-or-none selection, alias discoverability, prefix length, and empty field handling. A generation sweep over seeds 0 through 127 produced 32 distinct policy combinations. Seed 5 changes one policy in every family relative to seed 42. Both batches passed local validation and the full Harbor NOP and Oracle matrix. Coverage is limited to these five source seams and their authored policies.

## Validation and grading

The verifier extracts Click’s upstream tests and pytest configuration from the pinned Git commit into a temporary directory. It runs them against the candidate source, so candidate changes to the working test tree or pytest configuration cannot change which baseline regression suite runs. It identifies generated feature cases from the collected file, captures test phases and checks exact manifest identifiers. Upstream suite skips and expected failures are reported. Missing outcomes, unexpected skips of required tests, collection and setup failures, and test-runner errors leave the result invalid. A regression failure gives a reward of zero. With clean regressions the reward is the fraction of feature cases passed.

Local verification uses isolated checkouts. NOP runs Click unchanged. Oracle runs the generated reference patch. Each mutant starts from Oracle source with one plausible behavioral error overlaid. A mutant counts as caught only if the linked feature assertion fails and upstream regressions still pass.

Harbor 0.25.0 independently stages the package in Docker. For each agent the pipeline compares the reported Harbor reward against the pytest evidence extracted from that trial. The base image is pinned by digest. Build-time fetching uses public sources. Runtime verifier networking is disabled. The evaluation assumes ordinary feature implementations in Harbor’s shared task environment. Raw job data stays in private local run directories and the export includes trial identifiers, hashes, rewards, structured pytest verdicts and diagnostic logs.

## Experiment

Compare the full feature suite with a minimal verifier that keeps only the first declared feature test per task. In each seed, the first test per task caught 4 of 10 deliberate mutations. Even choosing the best one existing test per task after seeing the results would catch at most 7 of 10. The full suites caught all 10 through linked behavior checks. All three counts use the same observed cases from that seed.

A fresh Codex agent was given the seed 42 Choice task instructions and a separate clean checkout. Its first submitted code passed the four withheld feature tests and the pinned upstream regression suite. A separate Harbor run using that candidate source earned 1.0 in Docker. This pilot tests one generated task with an implementation independent of its reference patch. [Candidate evidence](evidence/blind-choice.json)

## Scope, tools and disclosure

This is a deterministic, repository-specific factory, with versioned human-readable recipes and no model calls at runtime. It does not infer feature requirements for arbitrary repositories. The catalog contains purpose-built negative controls, so their measured detection rate demonstrates those cases specifically. It is not a population-wide mutation score. Development used OpenAI Codex and native specialist agents, Chromium and Playwright for the browser, and Harbor, Docker, Git, Python and pytest for the pipeline. See the root README and references for version pins, commands and upstream licenses.
