# TaskFoundry live pitch

The five-slide pitch and the organizer-format submission deck use the official Innodata template. The longer deck keeps the template's process, architecture, technologies and cost sections. The pitch concentrates on evidence and the working prototype.

## 1. TaskFoundry: a factory, not a folder of tasks

A seed and a verified Click commit produce five validated Harbor feature tasks. There are 17 behavior variants across five families, giving 384 possible batches. Every task ships with proof that it is missing from the baseline, solvable, sensitive to realistic mistakes, and different from its siblings.

## 2. The problem: weak tests reward wrong code

A benchmark is only as good as its tests. A curator has to tell apart missing behavior, a correct solution and a plausible mistake. TaskFoundry checks all three automatically. NOP shows the feature is new, Oracle shows it can be built, and linked mutants show the tests catch the mistakes a real agent would make. On seed 42, the best single test per task would catch only 7 of 10 mistakes. The full suites catch all 10.

## 3. Live: follow one task through the workbench

Show the unique choice abbreviations task. The requirements cover exact-match priority, a minimum prefix length and ambiguity errors. Open the baseline and reference checks, then the mutant that picks the first ambiguous match and the test that rejects it. The package tab shows the Docker environment, the policy metadata and the test manifests.

## 4. Variation you can measure

Open the cross-policy matrix. Each variant's reference solution is graded by every other variant's hidden tests. All 44 pairs reject the other variant's solution, so no two variants can be solved with the same code. All 17 variants pass every gate, and all 34 mutants are caught. Seeds 42 and 25 differ in all seven settings and both pass the full Harbor matrix: 0.0 for NOP, 1.0 for Oracle, and 2,434 upstream passes with zero failures in every trial.

## 5. What the tasks measure, and how to replay them

Show the agent evaluation: real models attempting the tasks in Harbor with containers offline, scored solved, partial, failed or broke-regressions. On the seed 42 tasks, Gemini 3.5 Flash Lite solved 4 of 5 (mean reward 0.80) and Gemini 3.1 Flash Lite solved 1 of 5 (0.32), so the tasks are solvable and they separate models. One agent passed every feature test for choice abbreviations but broke an upstream Click test, so it scored 0: the regression gate catches almost-right code from real agents, not only from our planted mutants. Running agents also exposed a verifier gap, now fixed: an edit that breaks Click's import scores 0.0 instead of looking like an environment crash. Close with the replay path: one audit command per archive, one Harbor command per agent, and byte-identical regeneration from the seed. Generation and grading make no model calls. Adding a family means writing one recipe that the same gates validate.

[Organizer template](https://docs.google.com/presentation/d/1fXZJ86GvJ-UnR4C7CkeWoTnzNqC7-gznV7efty8Su50/edit) · [Technical explanation](technical-explanation.md) · [References](references.md)
