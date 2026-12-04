# TaskFoundry submission

Use the [portal-ready description](portal-copy.md) and the [submission checklist](checklist.md) to prepare the entry. The [judge quickstart](judge-quickstart.md) has the fastest audit and replay commands, and [requirements coverage](requirements-coverage.md) maps every requirement in the guide and the Track 1 briefing to its evidence.

| Deliverable | File |
|---|---|
| Runnable source | [Project README](../README.md), `taskfoundry/`, root `Dockerfile`, dependency files and scripts |
| AI factory sample | [15 AI-authored Harbor tasks from seed 42, with evidence](taskfoundry-ai-seed-42.zip) |
| AI factory record | [`ai-run/`](ai-run/): every model answer with its prompt hash, the run plan and archive hashes, for byte-identical replay; [summary with every rejection and its reason](evidence/ai-factory.json) |
| Recipe library samples | [Seed 42](taskfoundry-seed-42.zip) and [seed 25](taskfoundry-seed-25.zip): five hand-verified recipe tasks each |
| Variation proof | [All 17 recipe variants validated, plus the 44-pair cross-policy matrix](evidence/variation.md) ([JSON](evidence/variation.json)) |
| Agent evaluation | [Real models attempting the seed 42 recipe tasks in Harbor](evidence/agent-eval.md) |
| Measured results | [Validation summary](evidence/validation-summary.json), [independent Choice solve](evidence/blind-choice.json) and [QA log](../docs/build/QA.md) |
| Organizer template deck | [TaskFoundry.pptx](TaskFoundry.pptx) |
| Walkthrough | [Silent captioned video](walkthrough.mp4) and the [demo script](demo-script.md) it follows |
| Technical explanation | [AI factory, scope charter, gates, variation, evaluation](technical-explanation.md) and [references](references.md) |

Team Sunshine: Mihir Phalke (leader) and Aakanksha Singh, K. J. Somaiya College of Engineering, Mumbai. The portal controls the exact cutoff, upload fields and size limits.
