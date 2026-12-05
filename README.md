# TaskFoundry

Our entry for Track 1 (Coding Task Factory) of the Innodata AI Hackathon, by Team Sunshine.

TaskFoundry uses Gemini to write coding tasks for the [Click](https://github.com/pallets/click) library, then runs each task to check whether it actually works. Only the ones that pass every check are exported, as [Harbor](https://github.com/harbor-framework/harbor) packages.

![The TaskFoundry workbench](docs/images/workbench.png)

## Why we built it

AI labs grade coding agents with tasks like "add this feature to this codebase". Each task comes with hidden tests, and the tests are what decide the score. If they are weak, an agent can submit code that looks right but isn't, and still get full marks.

We saw this happen. During testing, an agent passed every new test on one of our tasks and still scored 0, because its change broke one of Click's existing tests. A weaker task would have rewarded it.

Writing good tasks by hand is slow. Models can write them quickly, but in our run most of what Gemini wrote was broken in some way. So TaskFoundry lets the model write the tasks, and plain code decides which ones are good enough.

## How it works

1. It reads Click's source and tests to find parts of the library worth extending.
2. Gemini proposes a new feature for one of those parts and writes the task: the request, a reference solution, hidden tests, and two solutions that are deliberately slightly wrong.
3. The hidden tests are run three ways. On Click as it is, they must all fail, otherwise the feature already exists. With the reference solution, they must all pass, and so must Click's own 2,434 tests. With each wrong solution, at least one test must fail, otherwise the tests are too weak.
4. A few safety checks run too. The solution can't add risky calls like `eval` or `subprocess`, the tests can't touch the network, they have to give the same result in three different orders, and they have to fail on the newest version of Click too.
5. If anything fails, the real pytest output goes back to Gemini, which gets three tries to fix the task. After that, the task is dropped and the reason is saved.
6. Tasks that pass are checked once more in Harbor, inside Docker with the network off, and packaged.

![Every proposal from the recorded run, accepted or rejected, with the reason](docs/images/factory-floor.png)

## What happened in our run

We ran it once with seed 42 and asked for 15 tasks, using the free tier of Gemini 3.5 Flash Lite.

| | |
|---|---|
| Tasks proposed | 38 |
| Tasks shipped | 15 |
| Tasks rejected | 23 |
| Automatic fixes | 84 |
| Model calls | 176 |
| Time | 48 minutes |

The most common problem was the model's own solution failing its own tests (11 times). All 30 deliberately wrong solutions in the shipped tasks were caught. The 15 tasks cover 13 parts of Click and six kinds of change, from a `forbidden` option on `click.Choice` to a lazily evaluated default for `click.prompt`.

We also had two small Gemini models attempt a batch of tasks with Harbor's own agent. One solved 4 of 5 and the other 1 of 5, so the tasks can be solved but they still separate a stronger model from a weaker one. Details are in [agent-eval.md](submission/evidence/agent-eval.md).

## Checking our results without an API key

We saved every answer Gemini gave during the run, along with a hash of the prompt it was answering. The replay feeds those answers back in instead of calling the model, and runs every check again for real:

```bash
docker build -t taskfoundry .
docker run --rm taskfoundry
```

It should report `"identical": 15`, meaning all 15 task archives came out byte for byte the same as ours. This takes about 15 to 25 minutes. The [judge quickstart](submission/judge-quickstart.md) explains the output.

## Running it yourself

You need Python 3.12 or newer, Git, and Docker if you want the Harbor checks.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-harbor.txt
git clone --depth 1 --branch 8.5.1 https://github.com/pallets/click.git .agent-run/baseline/click
python -m taskfoundry serve
```

Then open http://127.0.0.1:8765, choose **AI factory**, and press **Start the factory**. Without a `GEMINI_API_KEY` it replays our recorded run. To use your own key, put `GEMINI_API_KEY=...` in a file called `.env.eval` in the project folder. Git ignores that file, and the key is kept out of the logs.

There is also a command line:

```bash
python -m taskfoundry factory --seed 42 --target 15 --harbor --out runs/ai   # live run, needs a key
python -m taskfoundry replay --out runs/replay                               # offline replay
python -m taskfoundry build --seed 42 --harbor --out runs/42                 # recipe library, no model
python -m pytest tests -q                                                    # our tests
```

## What a task looks like

Each task follows Harbor's layout:

```
add-forbidden-choices-validation-rule-to-choice/
├── instruction.md          what the agent is asked to build
├── task.toml               base commit, seed, no-network setting
├── environment/Dockerfile  Click at the exact commit
├── solution/               reference patch
└── tests/                  hidden tests and the grader
```

All 15 are in [taskfoundry-ai-seed-42.zip](submission/taskfoundry-ai-seed-42.zip).

## The recipe library

Before the AI factory, we built 17 task variants by hand across five families (grouped option help, option rules, command aliases, choice abbreviations and environment variable delimiters). They need no model, so we kept them as a control set and used them to measure variation: each variant's tests reject every other variant's solution, in all 44 pairs we checked. See [variation.md](submission/evidence/variation.md).

## Where things are

- `taskfoundry/ai_factory.py`: the factory, the checks, repair and replay
- `taskfoundry/charter.py`: the safety checks
- `taskfoundry/discovery.py`: reads Click to find areas to extend
- `taskfoundry/llm.py`: the model client, with recording and replay
- `taskfoundry/server.py` and `taskfoundry/static/`: the workbench
- `submission/`: the task batches, evidence, slides and video ([index](submission/README.md))

The [technical explanation](submission/technical-explanation.md) goes into more detail, and [requirements coverage](submission/requirements-coverage.md) maps each hackathon requirement to where it's met.

## Limitations

- We only validated it end to end on Click. The factory should work on other Python projects that use pytest, but we haven't tried.
- About 2 in 5 proposals make it through. Rejections are part of the process, and they're all listed in [ai-factory.json](submission/evidence/ai-factory.json).
- The wrong solutions are written for each task, so 30 out of 30 says the tests catch those specific mistakes, not every possible one.

## Team

Mihir Phalke and Aakanksha Singh, K. J. Somaiya College of Engineering, Mumbai.

We used OpenAI Codex and Anthropic Claude Code (Claude Opus 5.5) while building this; the [technical explanation](submission/technical-explanation.md) says what each was used for. Click is © Pallets under the BSD-3-Clause license ([copy](licenses/Click-BSD-3-Clause.txt)).
