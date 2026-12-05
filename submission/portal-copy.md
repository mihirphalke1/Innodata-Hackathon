# Submission copy

## Portal fields (copy and paste)

### Challenges

Coding Task Factory

### Prototype Brief

TaskFoundry is an automated Coding Task Factory for the Click repository. It discovers Click's work areas by reading the code, then has a model (Gemini 3.5 Flash Lite) propose and write new feature tasks: an instruction, a reference solution, hidden tests and two almost-right wrong solutions. Nothing the model writes is trusted. A task ships only if:
- unchanged Click scores 0.0;
- the reference solution scores 1.0 with Click's 2,434 upstream tests still passing;
- both wrong solutions are caught;
- a runtime scope charter passes: no new risky calls, no network or processes under an audit hook, identical results across test orders, and the feature is absent from newer upstream Click;
- Harbor confirms NOP 0.0 and Oracle 1.0 in Docker.

Failures go back to the model as real pytest output for automatic repair. In the recorded run, 38 proposals produced 15 Harbor-ready tasks across six categories, with every rejection and its reason kept. Every model answer is recorded, so `docker run` replays the whole run offline, with no API key, and rebuilds all 15 task packages byte-identical. A browser workbench shows the factory floor, each task's history, and its evidence.

### Technology Stack being used

Python 3.12 (standard library: ast, sys.addaudithook, urllib, threading), pytest 9, Git, Docker, Harbor 0.25 (NOP and Oracle validation; Terminus-2 for agent evaluation), Gemini 3.5 Flash Lite via the Gemini REST API (free tier), Click 8.5.1 as the target repository, and HTML, CSS and vanilla JavaScript for the workbench. Playwright and Chromium for screenshots and the demo recording, and ffmpeg for video. Development was assisted by OpenAI Codex and Anthropic Claude Code, as declared in the technical explanation.

### GitHub Public Repository Link

https://github.com/mihirphalke1/Innodata-Hackathon

(The repository must be made public and the latest local commits pushed before submitting.)

### Demo Video Link

Upload `submission/walkthrough.mp4` to YouTube as Unlisted, or to Google Drive with "Anyone with the link can view", and paste that link here.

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

Failures go back to the model as real pytest output, for up to three repairs. In the recorded seed 42 run, 38 proposals produced **15 accepted tasks**; 23 were rejected with their reasons kept. Every model answer is stored with its prompt hash, so `docker run` rebuilds the whole run offline, byte for byte, with no API key.

A second, model-free engine of 17 hand-verified recipe variants serves as a control. Its variation is measured: in all 44 cross-checks, one variant's tests reject another's solution. Real agents (Harbor Terminus-2) solved 4 of 5 recipe tasks with Gemini 3.5 Flash Lite and 1 of 5 with Gemini 3.1 Flash Lite. One agent that passed every feature test scored 0 for breaking an upstream Click test. OpenAI Codex and Anthropic Claude Code assisted development, as declared in the technical explanation.

## Files

Use the original registered team details and the upload fields shown in the official portal. See the [submission index](README.md) for the source, both samples, variation and agent evaluation evidence, technical explanation, deck and video.
