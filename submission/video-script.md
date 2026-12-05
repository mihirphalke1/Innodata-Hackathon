# Narrated walkthrough: script and screen plan

A script for recording the walkthrough yourselves, with voice. It runs about 5 minutes at a relaxed pace. The silent captioned video ([walkthrough.mp4](walkthrough.mp4), [demo-script.md](demo-script.md)) is separate and unchanged.

The lines under **Say** are a guide, not something to read word for word. Say them the way you'd explain the project to a friend.

## Before you record

1. **Start the app** in a terminal:
   ```bash
   python3 -m taskfoundry serve
   ```
2. **Load the recorded run** into the workbench (once is enough; it stays on disk):
   ```bash
   python3 scripts/load_run.py .agent-run/ai-42
   ```
   It prints `a1f0c7000042`. The finished run then opens at http://127.0.0.1:8765/?run=a1f0c7000042.
3. **Run the Docker replay ahead of time**, because it takes 15 to 25 minutes. Leave the terminal open on its final output:
   ```bash
   docker build -t taskfoundry . && docker run --rm taskfoundry
   ```
4. **Unzip one task** so you can show its files:
   ```bash
   mkdir -p ~/Desktop/demo-task && unzip -o submission/taskfoundry-ai-seed-42.zip "tasks/add-forbidden-choices-validation-rule-to-choice/*" -d ~/Desktop/demo-task
   ```
5. **Tidy the screen:** browser zoom at 110 to 125%, bookmarks bar hidden, notifications off (Do Not Disturb), other apps closed.
6. **Decide on the live start (scene 3).** It's a real run on the Gemini key in `.env.eval`. Set Tasks to 1, record about 30 seconds of it working, then stop recording. It uses roughly 10 to 20 of the 500 free daily calls. To skip it, don't start a run and say that the finished run is what you're about to show.

## Tabs and windows to have open, in order

| # | What | Where |
|---|---|---|
| 1 | Slides (optional, for the opening) | `submission/TaskFoundry.pptx`, slide 2 "The problem" |
| 2 | Workbench, fresh | http://127.0.0.1:8765 |
| 3 | Workbench, finished run | http://127.0.0.1:8765/?run=a1f0c7000042 |
| 4 | The unzipped task folder | `~/Desktop/demo-task/tasks/add-forbidden-choices-validation-rule-to-choice/` in Finder or VS Code |
| 5 | Terminal with the Docker replay output | from step 3 above |
| 6 | The README | the GitHub repo page (once it's public), or `README.md` in VS Code |

Inside tab 3 you'll use these parts of the page, top to bottom: the **8 factory stages**, the **Factory floor** (every proposal with Accepted or Rejected), the **Tasks** list, and the task panel with its four tabs: **Requirements**, **Validation**, **How it was made**, **Package**.

## The script

### 1. Who we are and the problem (0:00 to 0:40)

**Screen:** slide 2 of the deck, or the README's first screen.

**Say:**
> Hi, we're Team Sunshine, Mihir and Aakanksha from K. J. Somaiya College of Engineering, and this is TaskFoundry, our entry for Track 1, the Coding Task Factory.
>
> AI labs test coding agents with tasks: add this feature to a real codebase, and hidden tests decide whether you did it right. The catch is that the tests have to be good. If they're weak, an agent can submit code that only looks right and still get full marks.
>
> We actually saw this. An agent passed every new test on one of our tasks and still scored zero, because its change broke one of Click's existing tests. A weaker task would have rewarded it.

### 2. The idea (0:40 to 1:05)

**Screen:** tab 2, the fresh workbench, scrolled to the top.

**Say:**
> So the idea is simple. Let a model write the tasks, because that's fast, but don't trust anything it writes. Every task has to prove itself by running code before it's allowed out.
>
> We use Click, the Python command-line library, at a fixed version, and Gemini 3.5 Flash Lite on the free tier to write the tasks.

### 3. Starting the factory (1:05 to 1:35)

**Screen:** tab 2. Click **AI factory**, set **Tasks**, choose **Local pytest + Harbor**, press **Start the factory**. Let the stages and the first proposal appear.

**Say:**
> All we choose is how many tasks we want. The factory reads Click's code to find parts worth extending, then asks Gemini to propose a feature and write the whole task: the request, a reference solution, hidden tests, and two solutions that are deliberately slightly wrong.
>
> That takes a few minutes per task, so let's look at a run we already finished.

### 4. The finished run (1:35 to 2:15)

**Screen:** tab 3. Show "Factory complete", then scroll slowly through the **Factory floor**. Hover on one Accepted and one Rejected card.

**Say:**
> This is our recorded run. Gemini proposed 38 tasks, and 15 made it through. 23 were rejected, and each one keeps the reason, like this one, where the tests didn't pass reliably, or this one, which was too similar to an earlier task.
>
> Along the way the factory sent failures back to the model 84 times to fix them. The whole run took 48 minutes and 176 model calls.

### 5. What a task has to pass (2:15 to 3:05)

**Screen:** tab 3. Open **Add forbidden choices validation rule to Choice type** with **Inspect task**. Show **Requirements**, then **Validation**.

**Say:**
> Let's open one. This is the request the AI agent gets: add a forbidden option to click.Choice, with an exact error message.
>
> And here's how it was checked. The hidden tests run three ways. On Click as it is, they all fail, which proves the feature is new. With the reference solution, they all pass, and so do all 2,434 of Click's own tests. And with each of the two deliberately wrong solutions, a test fails. Here, one solution ignores case sensitivity and the other prints the wrong message, and both get caught.
>
> Then everything runs again in Harbor, the organizers' harness, inside Docker with the network off: score 0 without the feature, 1 with it.

### 6. How it was made (3:05 to 3:35)

**Screen:** tab 3, same task, **How it was made** tab. Scroll to the red **Gate failed** step and then **Auto-repair**.

**Say:**
> This tab is the part we like most. Gemini's first version of this task had a test that expected the wrong error message, so it failed. The factory sent the real pytest output back, Gemini rewrote the task, and the second version passed everything, including the safety checks: no risky code, no network, the same result in any order, and not already in the newest Click.

### 7. The package (3:35 to 4:00)

**Screen:** tab 3, **Package** tab, then window 4 (the unzipped folder). Open `instruction.md` and `tests/`.

**Say:**
> Each task is a standard Harbor package: the instruction, the reference patch, the hidden tests and a Dockerfile pinned to the exact Click commit. You can download one task or the whole batch from here.

### 8. Checking it without our key (4:00 to 4:30)

**Screen:** window 5, the terminal with the Docker replay output. Point at `"identical": 15`.

**Say:**
> You can't ask a model for the same answer twice, so we saved every answer Gemini gave. This Docker command replays the whole run without an API key and runs every check again for real. All 15 tasks came out byte for byte identical on a different machine.

### 9. Real agents and wrap-up (4:30 to 5:00)

**Screen:** tab 6, the README. Scroll past the results to the agent numbers.

**Say:**
> We also had Harbor's own agent attempt our tasks with two small Gemini models. One solved 4 of 5, the other 1 of 5, so the tasks are solvable and they still separate a stronger model from a weaker one.
>
> Everything is in the repo: the code, the 15 tasks, the evidence for every check, and the replay. Thanks for watching.

## Numbers to keep straight

38 proposed · 15 shipped · 23 rejected · 84 fixes · 176 model calls · 48 minutes · 30/30 wrong solutions caught · Click's 2,434 tests · replay identical 15/15 · agents 4/5 and 1/5.
