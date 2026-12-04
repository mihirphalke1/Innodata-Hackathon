# Rubric

The [official event page](https://hack2skill.com/event/innodata/) lists these weights.

| Criterion | Weight | Submission evidence |
|---|---:|---|
| Working implementation | 25% | One pinned Click baseline. Documented CLI and browser workflow, byte-identical regeneration per seed, two complete Harbor batches and replay from the extracted archive. |
| Accuracy and validation | 25% | NOP 0.0 and Oracle 1.0 in Docker for both batches, zero upstream regressions, a verifier import pre-check so broken candidates score 0.0 rather than a null reward, 34/34 mutants caught across all 17 variants, upstream tests read from the pinned commit, and an offline audit script. |
| Meaningful variation | 20% | Five families and 17 behavior variants (384 batches). The cross-policy matrix shows 44/44 variant pairs require different code. The two submitted seeds differ in all seven settings. |
| Originality and engineering | 15% | Source-anchored recipes that fail loudly on drift, linked mutation gates, the cross-policy matrix as a variation metric, the test-adequacy experiment (7/10 best single test vs 10/10 full suite), and an offline agent evaluation through Harbor Terminus-2. |
| Practical impact and clarity | 15% | Agent evaluation of real models on the seed 42 tasks (Gemini 3.5 Flash Lite 4/5 solved, Gemini 3.1 Flash Lite 1/5, one feature-complete solution rejected for an upstream regression), the pilot solve, the judge quickstart, the workbench, two decks, the technical explanation and the walkthrough. |
