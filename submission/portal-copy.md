# Submission copy

## Entry title

TaskFoundry

## Track

Track 1 — Coding Task Factory

## Short description

TaskFoundry is a seeded factory that turns a pinned Click commit into validated Harbor coding tasks. Each task comes with requirements, a reference patch and hidden tests, plus proof that the tests reject both the unchanged code and plausible wrong solutions.

## Project overview

AI labs need coding tasks that are new, solvable, and graded by tests that reject almost-right code. Writing them by hand is slow, and weak tests silently reward wrong answers. TaskFoundry starts from a verified Click 8.5.1 commit. From an integer seed it generates five feature-development tasks covering help layout, option relationships, command aliases, unique abbreviations and environment input.

Every task must pass four gates before export:
- **NOP:** the unchanged checkout fails the new feature tests while Click's 2,434 upstream tests stay green.
- **Oracle:** the reference patch passes everything.
- **Mutation:** two plausible mistakes per task, such as accepting the first ambiguous abbreviation, must each fail the test for the rule they break.
- **Harbor:** NOP and Oracle are confirmed in Docker with networking disabled.

Variation is behavioral, and we measured it. The five families have 17 policy variants and 384 possible batches. All 17 variants pass every gate, and all 34 mutants are caught. In all 44 cross-checks, one variant's hidden tests reject another variant's reference solution, so no two variants can be solved with the same code.

Both submitted batches (seeds 42 and 25, which differ in all seven policy settings) pass the full Harbor matrix. Output is byte-identical per seed, and an offline audit script verifies every hash and result. An `evaluate` command runs Harbor's Terminus-2 agent with real models on the tasks while containers stay offline. On seed 42, Gemini 3.5 Flash Lite solved 4 of 5 tasks and Gemini 3.1 Flash Lite 1 of 5, and one agent that passed every feature test was scored 0 for breaking an upstream Click test. Generation and grading make no model calls. OpenAI Codex and Anthropic Claude Code assisted development, as declared in the technical explanation.

## Files

Use the original registered team details and the upload fields shown in the official portal. See the [submission index](README.md) for the source, both samples, variation and agent evaluation evidence, technical explanation, deck and video.
