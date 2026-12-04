# Research

Public page and organizer documents accessed Dec 3, 2026.

- [Innodata India event](https://hack2skill.com/event/innodata/) lists two tracks, one entry track per team, 18+ eligibility, registration and submission due Dec 6, and in-person finalist presentation Dec 20 in New Delhi. The current participant guide permits solo and teams up to four. The public FAQ still shows a three-person minimum.
- [Participant guide and technical specifications](https://docs.google.com/document/d/1dk_C057AJFQsL5UzmNZ1YoQB7AWSml7go0NUrX-UrCM/edit?tab=t.0) is the controlling supplied track specification. Track 1 uses one clean, recent real commit from Click, Zod or JsonCpp. Five substantively different new feature or behavior-change tasks, repository-native test stack, Harbor 0.25.x, full commit in task TOML, feature and regression manifests, and containerized NOP and Oracle validation. External credentials or networking cannot be necessary for task tests. Declare reused components and any models or tools. Submit code, samples, validation, technical explanation, and walkthrough video.
- [Official deck template](https://docs.google.com/presentation/d/1fXZJ86GvJ-UnR4C7CkeWoTnzNqC7-gznV7efty8Su50/edit) saved locally as an organizer input. Exact portal cutoff hour, limits and submission controls remain unverified.
- [Click 8.5.1](https://github.com/pallets/click/releases/tag/8.5.1), [pinned commit](https://github.com/pallets/click/commit/cf19179e8e2fd54c601378cec9e0d21bb12b6fb1) and [extension guide](https://click.palletsprojects.com/en/stable/extending-click/#command-aliases) document the baseline and extension points.
- [Harbor 0.25.0](https://github.com/harbor-framework/harbor/tree/v0.25.0) is the pinned runner. Its Oracle applies the package solution, and NOP runs the verifier on unchanged source.
- [FeatureBench](https://openreview.net/pdf?id=41xrZ3uGuI) is prior art for feature-development benchmarks with fail-to-pass and pass-to-pass tests. The engineering hypothesis here is that narrow plausible mutants expose gaps hidden by happy-path tests, while clean upstream regressions establish compatibility.

## Concept comparison

Scores are internal estimates on the public rubric, ordered implementation / validity / variation / originality / impact. Weights are 25 / 25 / 20 / 15 / 15. Each contribution is weight × rating ÷ 5.

| Option | Ratings out of 5 | Weighted |
|---|---|---:|
| Click with per-task semantic mutation gates | 4.8 / 4.8 / 4.7 / 4.4 / 4.5 | 93.5 |
| Zod schema and error-policy factory | 4.0 / 4.5 / 4.6 / 4.2 / 4.4 | 86.7 |
| JsonCpp serialization-policy factory | 3.3 / 4.5 / 4.1 / 4.0 / 4.2 | 80.0 |
| Click with model-written requirements and round-trip tests | 4.2 / 3.0 / 4.6 / 4.0 / 4.2 | 79.0 |
| Visual parcel-routing counterfactual benchmark | 4.5 / 4.8 / 4.6 / 4.4 / 4.4 | 91.3 |

The visual option would require frontier multimodal evaluation. The user’s compulsory-repository update directs this build to Track 1. Click uses Python and pytest, with distinct command semantics and a fast full upstream regression suite.

## Agent evaluation constraints (Dec 4)

- Harbor Terminus-2 calls the model from the host through LiteLLM. Task containers can therefore stay `no-network`, and the image only needs `tmux`.
- Free tiers checked with the user's keys. Groq's on-demand tier allows 8,000 tokens per minute, which is below one Terminus-2 request, so it cannot run multi-turn agents. Gemini 2.5 Flash is closed to new users. Gemini 3.8 Flash returned 503 (high demand). Gemini 3.5 Flash, 3 Flash preview and 3.5 Flash Lite all responded and were used. OpenRouter rejected the supplied key format.
