# Submission checklist

The official participant guide calls for five deliverables. Team Sunshine: Mihir Phalke (leader) and Aakanksha Singh, K. J. Somaiya College of Engineering, Mumbai; the deck cover carries these names. The public event page lists December 6, 2026 as the submission deadline. Confirm the exact time, time zone, required fields and upload limits in the participant portal. [Innodata participant guide](https://docs.google.com/document/d/1dk_C057AJFQsL5UzmNZ1YoQB7AWSml7go0NUrX-UrCM/edit) · [Official event page](https://hack2skill.com/event/innodata)

| Deliverable | Local artifact | Review before upload |
| --- | --- | --- |
| Runnable source | [Project README](../README.md), the clean source in the submission bundle, the root `Dockerfile` and [replay commands](judge-quickstart.md) | `docker build -t taskfoundry . && docker run --rm taskfoundry` should end with `"status": "identical"`. |
| Sample task packages | [AI factory archive](taskfoundry-ai-seed-42.zip), plus the recipe library's [seed 42](taskfoundry-seed-42.zip) and [seed 25](taskfoundry-seed-25.zip) archives | Extract an archive. Each task should have its instruction, base commit and license metadata, Dockerfile, reference patch, verifier, and two test manifests. |
| Validation evidence | Reports and verifier logs in the [seed 42 archive](taskfoundry-seed-42.zip) and [seed 25 archive](taskfoundry-seed-25.zip), [variation evidence](evidence/variation.md), [agent evaluation](evidence/agent-eval.md), [QA log](../docs/build/QA.md), [desktop evidence](evidence/desktop-validation.png) and [mobile evidence](evidence/mobile-validation.png) | For each seed, confirm five Docker NOP trials scored zero with passing regressions and five Oracle trials scored one. Check that the local mutation checks report the designated feature failures. |
| Technical explanation | [Technical explanation](technical-explanation.md) and [references](references.md) | Include implementation and validation limitations, the pinned upstream license, and the AI-assistance disclosure (OpenAI Codex and Anthropic Claude Code for development, and the evaluation models). |
| Walkthrough | [Silent captioned walkthrough](walkthrough.mp4) and the [demo script](demo-script.md) it follows | Play the complete video: it has no audio track. Check that the live factory, rejections, task history, gates, scope charter, package and replay are all visible. |

## Presentation and release

- [ ] Review the [organizer-format PowerPoint](TaskFoundry.pptx); the cover shows team Sunshine and its leader.
- [ ] Rehearse with the speaker notes in the deck and the [pitch outline](pitch.md).
- [ ] Confirm the sharing permissions and local artifact integrity for whichever files the portal accepts.
- [ ] Obtain the user's approval before publishing the repository, uploading the package, or submitting the entry.
