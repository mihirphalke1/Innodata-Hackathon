# Rubric

The [official event page](https://hack2skill.com/event/innodata/) lists these indicative weights.

| Criterion | Weight | Submission evidence |
|---|---:|---|
| Implementation and repeatability | 25% | One pinned Click baseline. Clean documented setup, stable patches under non-default Git configuration, two complete Harbor runs, and a successful replay from the extracted archive. |
| Validity and validation evidence | 25% | 20 Docker trials, all expected rewards, 36 feature cases fail-to-pass across the batches, and zero upstream regressions. The original Git commit provides the regression suite. |
| Meaningful variation | 20% | Five independent task families and 32 observed policy combinations. Both submitted batches passed Harbor and differ in all five families. |
| Original approach and engineering judgment | 15% | Source-aware recipes, exact manifests, offline archive checks, and a comparison on authored mistakes of 7/10 for the best single test per task selected in hindsight and 10/10 for the full suites. |
| Practical impact and communication | 15% | A separate candidate solved one task with withheld tests. The submission has inspectable archives, a short replay path, a browser demo, two decks and technical notes. |
