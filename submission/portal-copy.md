# Submission copy

## Entry title

TaskFoundry

## Track

Track 1 — Coding Task Factory

## Short description

TaskFoundry is an automated Coding Task Factory. It reads the Click repository, has a model propose and write new feature tasks, and ships only those that running code proves are new, solvable, fair, within scope and graded by tests that catch almost-right code. Every task is a Harbor package that scores 0.0 on unchanged Click and 1.0 with its reference solution, in Docker.

## Project overview

AI labs need coding tasks that are new, solvable, and graded by tests that reject almost-right code. Writing them by hand is slow, and weak tests silently reward wrong answers. TaskFoundry is a factory for them. Starting from Click 8.5.1 at a pinned commit, it discovers the library's work areas by parsing its code and tests. It then rotates through areas and six task categories (behaviour, output, developer experience, security hardening, performance, extensibility). For each, a model (Gemini 3.5 Flash Lite, free tier) proposes a feature and writes the instruction, reference solution, hidden tests and two plausible wrong implementations.

Nothing the model writes is trusted. Each candidate must pass:
- **NOP:** unchanged Click fails every new test while Click's own upstream suite stays green.
- **Oracle:** the reference solution passes everything.
- **Mutation:** both planted mistakes are rejected by the test named for them.
- **Scope charter:** no new risky calls in the solution; under a Python audit hook, the tests make no network connections, start no processes and write nowhere outside temp directories; results are identical across three orders and hash seeds; and every hidden test fails on newer upstream Click, so the feature does not already exist upstream.
- **Review:** the instruction states everything the tests check, and the task is neither a bug fix nor vulnerability work.
- **Harbor:** NOP 0.0 and Oracle 1.0 again in Docker with networking off.

Failures go back to the model as real pytest output, for up to three repairs. In the recorded seed 42 run, {{PROPOSED}} proposals produced **{{ACCEPTED}} accepted tasks**; {{REJECTED}} were rejected with their reasons kept. Every model answer is stored with its prompt hash, so `docker run` rebuilds the whole run offline, byte for byte, with no API key.

A second, model-free engine of 17 hand-verified recipe variants serves as a control. Its variation is measured: in all 44 cross-checks, one variant's tests reject another's solution. Real agents (Harbor Terminus-2) solved 4 of 5 recipe tasks with Gemini 3.5 Flash Lite and 1 of 5 with Gemini 3.1 Flash Lite. One agent that passed every feature test scored 0 for breaking an upstream Click test. OpenAI Codex and Anthropic Claude Code assisted development, as declared in the technical explanation.

## Files

Use the original registered team details and the upload fields shown in the official portal. See the [submission index](README.md) for the source, both samples, variation and agent evaluation evidence, technical explanation, deck and video.
