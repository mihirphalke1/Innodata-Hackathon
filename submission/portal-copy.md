# Submission copy

## Entry title

TaskFoundry

## Track

Track 1 — Coding Task Factory

## Short description

TaskFoundry builds coding challenges from Click and checks that each challenge can reject a plausible wrong solution. It produces requirements, a reference patch, tests, and a runnable Harbor package for every challenge.

## Project overview

Benchmarks for coding agents need clear tasks and tests that recognize correct behavior. TaskFoundry starts from a verified Click 8.5.1 commit and generates five independent tasks covering help text, option rules, command aliases, unique abbreviations and environment input.

Each challenge is checked with Harbor in Docker. The unchanged checkout fails the new feature checks while its upstream tests stay green. A reference implementation passes both. Local mutation checks then verify that specific plausible mistakes, such as choosing the first ambiguous abbreviation, fail the right test.

The two submitted batches use different policies in all five task families. Each batch is accompanied by native Harbor trial evidence, task hashes and an offline audit script. The browser workbench demonstrates generation, validation and export. The generator uses deterministic Python recipes. OpenAI Codex assisted with development and provided a separate pilot solve of one challenge.

## Files

Use the original registered team details and the upload fields shown in the official portal. See the [submission index](README.md) for the source, primary sample, alternate sample, validation evidence, technical explanation, deck and video.
