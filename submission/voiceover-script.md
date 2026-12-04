# TaskFoundry walkthrough: voiceover script

This script matches [walkthrough.mp4](walkthrough.mp4), about 2½ minutes. Each scene stays on screen for as long as its narration takes. To record your own voice, play [walkthrough-no-voice.mp4](walkthrough-no-voice.mp4) and read the quoted lines, or edit the quotes and rerun `python3 scripts/record_walkthrough.py`: it reads this file, re-times the video and re-records the real workbench. Speak at a relaxed pace, about 170 words a minute. Numbers are written out the way they should be spoken.

## 1. TaskFoundry

Caption: A Coding Task Factory that turns a pinned Click commit into validated tasks for evaluating AI coding agents.

> This is TaskFoundry, our Coding Task Factory for the Innodata AI Hackathon. It turns a pinned commit of the Click library into validated coding tasks for evaluating AI agents.

## 2. Build a batch

Caption: Seed 42 · Local pytest + Harbor · five tasks with requirements, reference patch, hidden tests and Docker environment.

> We choose a seed and press Build and validate. The factory reads Click's source and generates five feature tasks, each with requirements, a reference patch, hidden tests, and a Docker environment. A full run with Docker takes about fifteen minutes, so we skip ahead.

## 3. Generated requirements

Caption: The seed chose a minimum prefix length of 4. instruction.md is the only file the AI under test sees.

> Here is one generated task: unique choice abbreviations. The seed picked a minimum prefix length of four. These instructions are the only thing the AI under test will see.

## 4. Four validation gates

Caption: Unchanged Click → reward 0.0 · reference patch → 1.0 · repeated in Harbor Docker with no network · 2,434 upstream tests green.

> Every task must pass four gates. On unchanged Click, all the new feature tests fail, so the reward is zero. With the reference patch everything passes, reward one. Harbor repeats both inside Docker with the network switched off, and all two thousand four hundred and thirty four upstream Click tests stay green.

## 5. Catching almost-right code

Caption: Planted mistakes must fail the test for the rule they break: 10/10 caught. The best single test per task would catch 7.

> Next is the mutation gate. We plant plausible mistakes, like accepting the first match when a prefix is ambiguous. Each one must be rejected by the exact test for the rule it breaks. On seed forty two, ten out of ten are caught, while the best single test per task would catch only seven.

## 6. Harbor package

Caption: instruction.md · task.toml with the 40-character base commit · Dockerfile · reference patch · test manifests.

> The package tab lists the Harbor files: the instruction, task dot toml with the base commit, the Dockerfile, the reference patch, and the test manifests. You can download one task, or the whole batch with its evidence.

## 7. Variation, measured

Caption: 17 variants · each variant's reference solution fails every sibling's hidden tests: 44/44 pairs · 34/34 mutants caught.

> Variation is measured, not just claimed. Five families have seventeen behavior variants. We run each variant's reference solution against every other variant's hidden tests. All forty four pairs fail, so no two variants can be solved with the same code. All seventeen variants pass every gate.

## 8. Real agents attempt the tasks

Caption: Real agents, network off: Gemini 3.5 Flash Lite solved 4/5, Gemini 3.1 Flash Lite 1/5. One passed every feature test but broke upstream Click: reward 0.

> Then we let real AI agents attempt the tasks, with the container network switched off. Gemini three point five Flash Lite solved four of five. Gemini three point one Flash Lite solved one. On one task, an agent passed every new feature test but broke an existing Click test, so it scored zero. That is exactly the almost-right code these tasks are built to catch.

## 9. Audit in one command

Caption: Offline audit of hashes, base commit, Harbor rewards and mutations. The same seed regenerates byte-identical packages.

> Judges can check everything offline. One command audits a batch archive: file hashes, the base commit, Harbor rewards, and mutation results. The same seed regenerates byte-identical packages.

## 10. Thank you

Caption: TaskFoundry: new, solvable tasks graded by tests that catch almost-right code.

> TaskFoundry produces tasks that are new, solvable, and graded by tests that catch almost-right code. Thank you.
