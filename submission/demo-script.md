# TaskFoundry demo script

[walkthrough.mp4](walkthrough.mp4) follows this script scene by scene. The video has **no voiceover and no audio track**. Every scene has an on-screen caption, so it can be watched with the sound off or played behind a live presenter.

`python3 scripts/record_walkthrough.py` records it from the real workbench. It reads this file, shows each scene for its **Duration**, and fills the `{…}` values from the run being shown, so the captions always match the evidence. It needs Playwright Chromium and ffmpeg. Scene 4 starts a live AI factory run and therefore needs `GEMINI_API_KEY` in `.env.eval`; without a key, the workbench replays the recorded run instead.

To present live, follow the **On screen** column. The lines under **Say (optional)** are for a presenter and are not in the video.

## 1. TaskFoundry

Duration: 7
Caption: An automated Coding Task Factory. It reads a real repository and keeps producing feature tasks that are proven fair before they ship.
On screen: Title card.
Say (optional): TaskFoundry is our Coding Task Factory for Track 1.

## 2. The problem

Duration: 10
Caption: Labs need a steady supply of new coding tasks to test AI agents. Each one needs requirements, a reference solution, hidden tests and a sealed environment. Writing them by hand is slow and error-prone.
On screen: Problem card.
Say (optional): Every task needs four parts, and a wrong test silently ruins an evaluation.

## 3. Start the factory

Duration: 9
Caption: Choose the AI factory, the number of tasks and Harbor validation. The factory runs until that many tasks pass every gate.
On screen: Workbench. **AI factory**, Tasks 5, **Local pytest + Harbor**, **Start the factory**.
Say (optional): We only choose how many tasks we want. Nothing is hand-written.

## 4. The factory floor, live

Duration: 24
Caption: Live: the factory has read Click's code and found its work areas. The model proposes a feature for one area and category, then writes the instruction, solution, tests and two almost-right mutants. The gates run immediately.
On screen: Pipeline stages light up and candidate cards appear on the factory floor.
Say (optional): The model proposes, but nothing it writes is trusted until the gates pass.

## 5. A finished run

Duration: 12
Caption: Recorded seed {seed} run: {proposed} proposals, {accepted} accepted, {rejected} rejected, {repairs} automatic repairs, {calls} model calls in {minutes} minutes.
On screen: The finished run: stats bar and candidate cards.
Say (optional): Rejections are expected. They show the gates working.

## 6. Why candidates were rejected

Duration: 11
Caption: Rejected work never ships. Typical reasons: a test that already passes on unchanged Click, a solution its own tests reject, a mutant the tests miss, or a feature that already exists upstream.
On screen: Scroll through rejected candidate cards and their reasons.

## 7. One accepted task

Duration: 11
Caption: “{task_title}”. instruction.md is the only thing the AI under test sees.
On screen: **Inspect task** on an accepted candidate, then **Requirements**.

## 8. How it was made

Duration: 13
Caption: Every step is recorded: proposal, authoring, failed gates with the exact error, the automatic repair, the fairness review and acceptance.
On screen: **How it was made** timeline.
Say (optional): When a gate fails, the real pytest output goes back to the model, which fixes its own work.

## 9. The four gates

Duration: 13
Caption: Unchanged Click scores 0.0. The reference solution scores 1.0 with all {upstream} upstream Click tests green. Both are repeated in Harbor inside Docker with no network.
On screen: **Validation**: local and Harbor NOP and Oracle rows.

## 10. The scope charter

Duration: 13
Caption: The scope charter, checked by running the task: no new risky calls, no network, processes or stray writes under an audit hook, identical results in three orders and hash seeds, and every hidden test fails on newer upstream Click.
On screen: **Validation** → Scope charter section.
Say (optional): Security and performance tasks are allowed, but only if they pass these checks.

## 11. Catching almost-right code

Duration: 10
Caption: Each planted mutant must fail the specific test for the rule it breaks. A task whose tests miss a mutant is rejected.
On screen: Behavior mutations list.

## 12. The Harbor package

Duration: 9
Caption: instruction.md · task.toml pinned to the base commit · Dockerfile · reference patch · hidden tests. Download one task or the whole batch.
On screen: **Package** tab.

## 13. Verified recipe library

Duration: 11
Caption: A second engine: 17 hand-verified variants in 5 families. Every variant's solution fails every sibling's tests (44/44 pairs), so no two can be solved with the same code.
On screen: Variation matrix card.

## 14. Real agents attempt the tasks

Duration: 11
Caption: Real AI agents in the same sealed container. One passed every new test but broke an existing Click test, so it scored 0, exactly the almost-right code these tasks catch.
On screen: Agent evaluation card.

## 15. Rebuild without a model key

Duration: 12
Caption: Every model answer is stored with a hash of its prompt. In Docker, with no model key, a replay re-runs every gate and rebuilds all 15 task packages byte-identical.
On screen: Terminal card with the replay and audit commands and their output.

## 16. Thank you

Duration: 8
Caption: TaskFoundry: automated, verified, reproducible coding tasks. Mihir Phalke and Aakanksha Singh, K. J. Somaiya College of Engineering, Mumbai.
On screen: Closing card.
