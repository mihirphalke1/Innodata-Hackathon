# Product

TaskFoundry serves a benchmark curator preparing coding-agent tasks and a judge inspecting their evidence. The curator needs feature tasks tied to a real starting repository and a way to tell whether their tests reject superficially plausible implementations.

## Workflow

Run a batch from a clean, pinned Click checkout. Review the generated requirements and per-task verification for the unchanged baseline, the reference patch, and deliberately incomplete implementations. Inspect the particular requirement each wrong implementation violates. Export a batch containing five Harbor packages and their provenance and validation evidence.

## Product contract

- Generate five independent feature packages from one repository, for command help, option relationships, command dispatch, input conversion, and environment input parsing. Seeded semantic settings (17 variants, 384 batches) change requirements, reference code and tests reproducibly, and a cross-policy matrix proves sibling variants require different code.
- Verify the existing upstream test suite on the baseline and each reference solution. Track expected red feature outcomes on unchanged code. Require at least one plausibly wrong implementation to fail a matching behavior test on every task.
- Emit authentic Harbor 0.25.x packages with baseline SHA, local tests and Harbor NOP / Oracle evidence. Expose execution errors and partial checks with distinct statuses.
- Bundle runnable source, inspectable tasks, validation evidence, technical explanation, and a recorded demo. Use the organizer deck layout.
- Offer an optional agent evaluation that runs real models through Harbor's Terminus-2 agent on generated packages, with containers offline.
- Operate on a local Git checkout and localhost. No model is needed for generation or grading. Task discovery is bounded to vetted recipe families.

Acceptance is a complete five-task run with baseline and Oracle regressions passing, all feature tests failing on the baseline and passing with the solution, linked mutant failures, verified Harbor scores, stable repeated output, and a complete browser journey.
