# Submission checklist

The official participant guide calls for five deliverables. Confirm the registered team name, leader and roster against the portal before replacing the review brackets on the organizer slide deck. The public event page lists December 6, 2026 as the submission deadline. Confirm the exact time, time zone, required fields and upload limits in the participant portal. [Innodata participant guide](https://docs.google.com/document/d/1dk_C057AJFQsL5UzmNZ1YoQB7AWSml7go0NUrX-UrCM/edit) · [Official event page](https://hack2skill.com/event/innodata)

| Deliverable | Local artifact | Review before upload |
| --- | --- | --- |
| Runnable source | [Project README](../README.md), the clean source in the submission bundle and [replay commands](judge-quickstart.md) | Confirm the exact Click checkout, Python setup and Harbor version. Run generation from the documented command. |
| Five sample task packages | [Seed 42 task archive](taskfoundry-seed-42.zip) and [seed 25 archive](taskfoundry-seed-25.zip) | Extract the archive. Each task should have its instruction, base commit and license metadata, Dockerfile, reference patch, verifier, and two test manifests. |
| Validation evidence | Reports and verifier logs in the [seed 42 archive](taskfoundry-seed-42.zip) and [seed 25 archive](taskfoundry-seed-25.zip), [variation evidence](evidence/variation.md), [agent evaluation](evidence/agent-eval.md), [QA log](../docs/build/QA.md), [desktop evidence](evidence/desktop-validation.png) and [mobile evidence](evidence/mobile-validation.png) | For each seed, confirm five Docker NOP trials scored zero with passing regressions and five Oracle trials scored one. Check that the local mutation checks report the designated feature failures. |
| Technical explanation | [Technical explanation](technical-explanation.md) and [references](references.md) | Include implementation and validation limitations, the pinned upstream license, and the AI-assistance disclosure (OpenAI Codex and Anthropic Claude Code for development, and the evaluation models). |
| Walkthrough | [Captioned walkthrough](walkthrough.mp4) and [demo script](demo-script.md) | Play the complete video and check that generation, task inspection, validation, the variation matrix and export are all visible. |

## Presentation and release

- [ ] Review the [organizer-format PowerPoint](TaskFoundry.pptx). Replace the cover review brackets with the registered team name and leader.
- [ ] Use the [five-slide PowerPoint](TaskFoundry-five-slide.pptx) and [pitch notes](pitch.md) for a short live presentation.
- [ ] Confirm the sharing permissions and local artifact integrity for whichever files the portal accepts.
- [ ] Obtain the user's approval before publishing the repository, uploading the package, or submitting the entry.
