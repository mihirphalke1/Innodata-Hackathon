# Judge quickstart

TaskFoundry generates five coding challenges and checks whether their tests catch incomplete solutions. Start with seed 42. Seed 5 changes a behavior policy in each of the five task families.

## Check the evidence in seconds

From the project directory, run these commands with Python 3.12 or later. The archive auditor uses the standard library.

```bash
python3 scripts/audit_batch.py submission/taskfoundry-seed-42.zip
python3 scripts/audit_batch.py submission/taskfoundry-seed-5.zip
```

Each audit checks the package layout, file hashes, full Click baseline commit, exact test cases, recorded Harbor rewards, upstream regressions and mutation outcomes. It also calculates what the test suite would have missed if each task kept only one of its feature tests.

## Replay the main batch in Docker

Run the following from the extracted project folder with Python 3.12+, Docker and Docker Compose. The package contains its environment definition and fetches pinned public dependencies during the first build. Each trial runs offline. The replay uses the exported tasks directly.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-harbor.txt
unzip submission/taskfoundry-seed-42.zip -d review-seed-42
harbor run -p review-seed-42/tasks -a nop -k 1 -n 2 -o replay-42 --job-name nop -y
harbor run -p review-seed-42/tasks -a oracle -k 1 -n 2 -o replay-42 --job-name oracle -y
```

Expect five NOP rewards of 0.0 and five Oracle rewards of 1.0. NOP runs the unmodified Click checkout. Its expected failures show that the new requirements are genuinely missing from the baseline. Oracle applies a reference patch. For a faster replay, replace `review-seed-42/tasks` with `review-seed-42/tasks/choice-prefix` in both commands.

To regenerate rather than replay, follow [the project README](../README.md). Select seed 5 to see the opposite policies for heading order, option relationships, alias visibility, minimum prefix length and empty environment fields.

## Inspect the independent solve

A fresh Codex agent received the Choice task instructions and the pinned checkout. Its first submitted implementation passed all four withheld feature tests and 2,433 pinned upstream tests on macOS. The [report](evidence/blind-choice.json) and [source-only patch](evidence/blind-choice-source.zip) let you inspect the candidate. The candidate also wrote its own tests separately. The scored run used the pinned upstream checks and TaskFoundry’s withheld feature cases. The source-only patch also earned 1.0 in a Docker-backed Harbor run with all four feature tests and 2,434 upstream tests passing. This is one solve of one task.
