# TaskFoundry walkthrough

[walkthrough.mp4](walkthrough.mp4) is a real screen recording of the workbench running seed 42 with Harbor, followed by the variation, agent evaluation and audit evidence. It has burned-in captions and a synthesized narration. [walkthrough-no-voice.mp4](walkthrough-no-voice.mp4) is the same video without audio, for recording your own voice.

- **Narration:** [voiceover-script.md](voiceover-script.md) has the spoken lines and captions for all ten scenes.
- **Re-record:** stop any running workbench, then run `python3 scripts/record_walkthrough.py`. It starts a real seed 42 Harbor batch, records the start, waits for the batch to finish (about 15 minutes) without recording, then records the finished batch and the evidence pages. Each scene is timed to its narration. It needs Docker, Harbor, Playwright Chromium, ffmpeg and macOS `say`.

| Scene | On screen |
|---|---|
| 1 | Title |
| 2 | Seed 42, **Local pytest + Harbor**, **Build and validate** |
| 3 | **Unique choice abbreviations** → **Requirements** |
| 4 | **Validation**: local and Harbor NOP and Oracle rows, upstream counts |
| 5 | Behavior mutations and verifier log |
| 6 | **Package** files and downloads |
| 7 | Cross-policy variation matrix |
| 8 | Agent evaluation results |
| 9 | Offline audit output |
| 10 | Summary |

For live Q&A, the commands are in the [project README](../README.md). The [seed 42 archive](taskfoundry-seed-42.zip) is the fallback if the live environment cannot start.
