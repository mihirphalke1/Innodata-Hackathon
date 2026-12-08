# TaskFoundry

Team Sunshine's entry for Track 1 (Coding Task Factory) of the Innodata AI Hackathon.

TaskFoundry has Gemini write coding tasks for the [Click](https://github.com/pallets/click) library, then runs every task through ten checks before it is allowed out. Gemini proposed 38 tasks in our run. 15 passed and were exported as [Harbor](https://github.com/harbor-framework/harbor) packages. The other 23 were thrown out, and each one has its reason recorded.

**Try it live: https://taskfoundry-56650958668.asia-south1.run.app**. It opens on our recorded run. Press Start the factory to replay it with every check running for real on the server. Harbor is off in the hosted version because it needs its own Docker; [run it locally](#run-it) to include it.

![The TaskFoundry workbench](docs/images/workbench.png)

A coding task is only as good as its hidden tests. If they are weak, an agent can hand in code that looks right and still get full marks. We saw this happen: an agent passed every new test on one of our tasks and still scored 0, because its change broke one of Click's own tests. So we don't trust what the model writes. Each task has to prove itself by running.

## How we know a task is good

For every task, Gemini writes the request, a reference solution, hidden tests, and two solutions that are deliberately a little wrong. Then these checks run, all against Click 8.5.1:

| # | Check | What we run | What it rules out |
|---|---|---|---|
| 1 | Feature is new | Hidden tests on unchanged Click. All must fail. | Tasks that are already solved |
| 2 | Reference works | Hidden tests with the reference solution. All must pass. | Tasks nobody can solve |
| 3 | Nothing else breaks | All 2,434 of Click's own tests, with the reference applied | Solutions that pass by breaking something else |
| 4 | Tests catch mistakes | Each wrong solution must fail a specific, named test | Tests too weak to tell right from nearly right |
| 5 | Not already upstream | Hidden tests on the newest Click (`08b803c`). All must fail. | Features Click has added since 8.5.1 |
| 6 | No risky code | The reference diff is scanned for new `eval`, `exec`, `subprocess`, `socket`, `pickle` or `shell=True` | Tasks that teach unsafe patterns |
| 7 | Tests stay in their box | Tests run under a Python audit hook that blocks the network, new processes, native code, and writes outside temp folders | Tests that reach outside the sandbox |
| 8 | Same result every time | Tests run forward, reversed and shuffled, with hash seeds 1, 2 and 3 | Flaky tests |
| 9 | It's really a feature | The request must state what is tested, and must be a feature, not a bug fix or a vulnerability | Vague or out-of-scope tasks |
| 10 | Harbor agrees | The whole task runs again in Harbor 0.25, in Docker with the network off. Reward must be 0.0 without the change and 1.0 with it. | Tasks that only work on our machine |

Some kinds of task get one more rule. A security task must include a wrong solution that fails open (lets bad input through), and the tests must catch it. A performance task must include one that does extra work, and the tests count that work instead of timing it, so they don't depend on how fast the machine is.

If any check fails, the real pytest output goes back to Gemini, which gets three tries to fix the task. After the third failure the task is dropped and the reason is saved.

Here is what that looks like for one shipped task, a `forbidden` option for `click.Choice`:

| Tests, Harbor and wrong solutions | Safety checks |
|---|---|
| ![Baseline fails, reference passes, both wrong solutions caught](docs/images/checks-tests.png) | ![All six scope checks passed](docs/images/checks-charter.png) |

## What happened in our run

One run, seed 42, on the free tier of Gemini 3.5 Flash Lite:

| Proposed | Shipped | Rejected | Automatic fixes | Model calls | Time |
|---|---|---|---|---|---|
| 38 | 15 | 23 | 84 | 176 | 48 min |

- All 30 wrong solutions in the shipped tasks were caught.
- The 15 tasks cover 13 parts of Click and six kinds of change.
- The most common reason for rejection was the model's own solution failing its own tests (11 times).
- We had two small Gemini models attempt the tasks with Harbor's agent. One solved 4 of 5, the other 1 of 5, so the tasks can be solved and still tell a stronger model from a weaker one ([details](submission/evidence/agent-eval.md)).

![Every proposal from the run, accepted or rejected, with the reason](docs/images/factory-floor.png)

## Check it yourself, no API key needed

We saved every answer Gemini gave. The replay feeds those answers back in and runs all ten checks again for real:

```bash
docker build -t taskfoundry .
docker run --rm taskfoundry
```

It should print `"identical": 15`: all 15 task archives come out byte for byte the same as ours. It takes 15 to 25 minutes. The [judge quickstart](submission/judge-quickstart.md) explains the output.

## Run it

Python 3.12+, Git, and Docker for the Harbor check.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-harbor.txt
git clone --depth 1 --branch 8.5.1 https://github.com/pallets/click.git .agent-run/baseline/click
python -m taskfoundry serve
```

Open http://127.0.0.1:8765, choose AI factory, and press Start the factory. Without a key it replays our run. To use your own, put `GEMINI_API_KEY=...` in `.env.eval` (git ignores it). The command line has `factory`, `replay` and `build`; run `python -m taskfoundry --help`.

## What's in the repo

- [taskfoundry-ai-seed-42.zip](submission/taskfoundry-ai-seed-42.zip): the 15 tasks, in Harbor's layout (`instruction.md`, `task.toml`, `environment/Dockerfile`, `solution/`, `tests/`)
- [ai-factory.json](submission/evidence/ai-factory.json): every proposal, every check result and every rejection reason
- `taskfoundry/ai_factory.py` (factory, checks, repair, replay), `charter.py` (checks 5 to 8 and the category rules), `discovery.py` (reads Click), `llm.py` (model client)
- [Technical explanation](submission/technical-explanation.md) and [requirements coverage](submission/requirements-coverage.md)

## Limitations

- Tested end to end on Click only. It should work on other pytest projects, but we haven't tried.
- About 2 in 5 proposals get through. The checks are meant to be strict.
- The wrong solutions are written per task, so 30 of 30 means the tests catch those mistakes, not every possible one.

## Team

Mihir Phalke and Aakanksha Singh, K. J. Somaiya College of Engineering, Mumbai.

We used OpenAI Codex and Anthropic Claude Code (Claude Opus 5.5) while building this; the [technical explanation](submission/technical-explanation.md) says how. Click is © Pallets, BSD-3-Clause ([license](licenses/Click-BSD-3-Clause.txt)).
