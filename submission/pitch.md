# TaskFoundry live pitch

The five-slide pitch and the organizer-format submission deck use the official Innodata template. The longer version retains the template's process, architecture, technologies and cost sections. The pitch concentrates on the test evidence and prototype.

## 1. TaskFoundry

A Coding Task Factory for the Click repository in the Innodata AI Hackathon. A seed and a verified baseline produce five tasks with reproducible packages.

## 2. A new feature needs a test that can reject a weak patch

A benchmark curator needs to distinguish missing behavior, a correct solution and a plausible mistake. An unchanged checkout checks whether the tests exercise something new. A reference implementation shows the feature is achievable. Behavior mutations show which requirements the verifier can detect.

## 3. Follow one generated feature through the workbench

Show the unique choice abbreviations task. The requirements cover exact-match priority and ambiguity. Inspect the baseline and reference checks, then open the failure tied to an implementation that picks the first ambiguous match. The package tab shows its Docker environment and test manifests.

## 4. Harbor trials make the result auditable

On seed 42, all five NOP trials scored 0.0 and all five Oracle trials scored 1.0. All 18 feature cases failed on NOP and passed on Oracle. Each Docker trial passed 2,434 upstream tests. The full local feature suite caught all 10 deliberate mistakes. The first declared feature test per task caught 4 of the same 10.

## 5. Rerun one package from the archive

Point judges to the source, sample archive, structured reports and walkthrough. The factory targets five curated Click feature families and uses no model API at runtime. Seed 5 changed all five policies and passed local validation. Additional repositories require additional recipes and validation.

[Organizer template](https://docs.google.com/presentation/d/1fXZJ86GvJ-UnR4C7CkeWoTnzNqC7-gznV7efty8Su50/edit) · [Technical explanation](technical-explanation.md) · [References](references.md)
