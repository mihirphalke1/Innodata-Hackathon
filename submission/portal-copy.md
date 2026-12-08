# Submission copy

## Portal fields (copy and paste)

### Challenges

Coding Task Factory

### Prototype Brief (1,002 of 1,024 characters)

TaskFoundry is a Coding Task Factory that lets AI write coding tasks but trusts none of them until they prove themselves. It reads the Click library, then Gemini 3.5 Flash Lite proposes a new feature and writes the task: instruction, reference solution, hidden tests and two almost-right wrong solutions. Every task must pass ten checks: the tests fail on unchanged Click, the reference passes them with all 2,434 Click tests still green, both wrong solutions are caught, the feature is not in newer Click, no risky code, no network or file access outside temp, the same result in three test orders, a clear feature scope, and Harbor scores 0.0 and 1.0 in Docker with the network off. Failures go back to the model as real pytest output for up to three repairs. In our run, 38 proposals produced 15 Harbor-ready tasks across six categories, 30/30 wrong solutions were caught, and every rejection kept its reason. One docker run replays it all offline, no API key, rebuilding all 15 tasks byte for byte.

### Technology Stack being used (604 of 1,024 characters)

Python 3.12 (standard library: ast for code analysis, sys.addaudithook for the test sandbox, urllib, threading), pytest, Git, Docker, Harbor 0.25 (NOP and Oracle validation, Terminus-2 for agent evaluation), Gemini 3.5 Flash Lite via the Gemini REST API (free tier) with recorded responses for offline replay, Click 8.5.1 at a pinned commit as the target repository, and HTML, CSS and vanilla JavaScript for the web workbench. Playwright and Chromium for screenshots, ffmpeg for the demo video. Development was assisted by OpenAI Codex and Anthropic Claude Code, as declared in the technical explanation.

### GitHub Public Repository Link

https://github.com/mihirphalke1/Innodata-Hackathon

(The repository must be made public and the latest local commits pushed before submitting.)

### Deployed Prototype Link

https://taskfoundry-56650958668.asia-south1.run.app

Opens on the recorded run; Start the factory replays it with every check running on the server (Harbor is off there because it needs its own Docker).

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
