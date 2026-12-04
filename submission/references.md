# References and credits

## Competition and infrastructure

- Hack2skill and Innodata publish the event details, Track 1 scope and judging weights. [Innodata AI Hackathon](https://hack2skill.com/event/innodata)
- The participant guide specifies the permitted repositories, five distinct tasks, pinned commits, Harbor 0.25.x task structure, NOP and Oracle scoring, and required deliverables. [Participant guide and technical specifications](https://docs.google.com/document/d/1dk_C057AJFQsL5UzmNZ1YoQB7AWSml7go0NUrX-UrCM/edit)
- The organizer supplies the PowerPoint design used for both decks. [Submission template](https://docs.google.com/presentation/d/1fXZJ86GvJ-UnR4C7CkeWoTnzNqC7-gznV7efty8Su50/edit)
- Pallets supplies the Click code and upstream regressions under BSD-3-Clause. The generated tasks start from release 8.5.1 at `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`. [Pinned Click commit](https://github.com/pallets/click/commit/cf19179e8e2fd54c601378cec9e0d21bb12b6fb1) · [Click license](https://github.com/pallets/click/blob/cf19179e8e2fd54c601378cec9e0d21bb12b6fb1/LICENSE.txt)
- Harbor provides the local Docker trial runner and task schema. The project pins Harbor 0.25.0. [Harbor v0.25.0 source](https://github.com/harbor-framework/harbor/tree/v0.25.0) · [Harbor package](https://pypi.org/project/harbor/0.25.0/)
- pytest provides test execution and per-case reports. [pytest documentation](https://docs.pytest.org/en/stable/) · [pytest license](https://github.com/pytest-dev/pytest/blob/main/LICENSE)
- Harbor's Terminus-2 agent and LiteLLM drive the optional agent evaluation. The models are Google Gemini free-tier models, listed in the evaluation report. [Terminus-2 source](https://github.com/harbor-framework/harbor/tree/v0.25.0/src/harbor/agents/terminus_2) · [LiteLLM](https://github.com/BerriAI/litellm)
- Playwright renders the evidence images and runs the browser end-to-end check. [Playwright for Python](https://playwright.dev/python/)
- Docker runs independent trial environments. [Docker overview](https://docs.docker.com/get-started/docker-overview/)

## Related work

- FeatureBench describes fail-to-pass and pass-to-pass feature evaluation on existing codebases. TaskFoundry uses that distinction and adds an explicit, requirement-linked check against deliberately incorrect behavior. [FeatureBench](https://openreview.net/pdf?id=41xrZ3uGuI)
- Click documents command aliases as a custom group extension. Click Option Group offers option grouping as a separate package. TaskFoundry generates proposed changes to Click's own APIs for the evaluation tasks. [Click extension guide](https://click.palletsprojects.com/en/stable/extending-click/) · [Click Option Group](https://github.com/click-contrib/click-option-group)

## Development tools

- OpenAI Codex with native specialist agents: research, design, first implementation, testing and packaging.
- Anthropic Claude Code (Claude Opus 5.5): policy expansion, cross-policy variation matrix, agent evaluation harness, walkthrough and documentation.
