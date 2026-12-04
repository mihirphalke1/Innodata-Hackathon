# TaskFoundry live pitch

An outline for presenting the [organizer-format deck](TaskFoundry.pptx) live. Each slide also has speaker notes. Keep the workbench open in a browser, with the recorded seed 42 run loaded, for the live part.

## 1. A factory, not a folder of tasks (cover, brief)

TaskFoundry reads Click, has a model write new feature tasks, and ships only what running code proves. In the recorded run, {{PROPOSED}} proposals became {{ACCEPTED}} Harbor tasks. Say the number of tasks is a parameter, not a limit.

## 2. Every task is an exam question (analogy, key terms)

The instruction is the question, the reference patch is the answer key, the hidden tests are the marking scheme, Docker is the exam room, and Harbor is the exam board. NOP is a blank paper that must score 0; Oracle is the answer key that must score 1.

## 3. What is original (originality, scope charter)

The model is never trusted. It must plant its own almost-right answers, and the tests must catch them. Security, performance and extensibility tasks are allowed, but only after running checks: an audit-hook sandbox, an attack-surface diff, determinism runs, and a check that the feature does not already exist in newer upstream Click.

## 4. Live: the factory floor

Show the floor: proposals, rejections and their reasons. Open one accepted task, then its **How it was made** timeline: proposal, a failed gate with the real pytest output, the automatic repair, the charter, the review, acceptance. Then **Validation**: local and Harbor NOP 0.0 and Oracle 1.0, the scope charter, and the caught mutants.

## 5. Proof and replay (results, variation, agents, requirements)

Results: {{ACCEPTED}} tasks, all passing Harbor. Variation: the area × category rotation for the AI factory, and the 44/44 cross-policy matrix for the recipe library. Real agents: one passed every feature test and still scored 0 for breaking Click. Close with reproducibility: `docker run` replays the whole AI run offline and checks every archive is byte-identical.

[Technical explanation](technical-explanation.md) · [Requirements coverage](requirements-coverage.md) · [References](references.md)
