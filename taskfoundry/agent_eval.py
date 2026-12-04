"""Run real coding agents on generated tasks through Harbor and summarize difficulty.

Harbor's Terminus-2 agent calls the model from the host through LiteLLM and
drives a tmux session inside the task container. The task container keeps
``network_mode = "no-network"``, so the candidate cannot fetch a solution and
the verifier stays offline. API keys come from the host environment or an
env file and are never written into packages, logs or reports.
"""

import json
import os
import re
import subprocess
import time
from pathlib import Path

from .engine import ROOT
from .harbor import preflight, public_job_log
from .package import write_json

DEFAULT_MAX_TURNS = 40
KEY_PATTERN = re.compile(r"^\s*(?:export\s+)?([A-Z][A-Z0-9_]*)\s*=\s*(.*?)\s*$")


def load_env_file(path):
    values = {}
    if path is None:
        return values
    for line in Path(path).read_text().splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        match = KEY_PATTERN.match(line)
        if match and match.group(2):
            values[match.group(1)] = match.group(2).strip("'\"")
    return values


def model_slug(model):
    return re.sub(r"[^a-z0-9]+", "-", model.lower()).strip("-")


def redact(text, secrets):
    for secret in secrets:
        if len(secret) >= 8:
            text = text.replace(secret, "[redacted]")
    return text


def read_agent_trial(trial):
    result = json.loads((trial / "result.json").read_text())
    evidence_file = trial / "verifier" / "taskfoundry.json"
    evidence = json.loads(evidence_file.read_text()) if evidence_file.is_file() else {}
    agent = result.get("agent_result") or {}
    failure = result.get("exception_info") or {}
    reward = ((result.get("verifier_result") or {}).get("rewards") or {}).get("reward")
    timing = result.get("agent_execution") or {}
    stdout = trial / "verifier" / "test-stdout.txt"
    broken = sorted({
        line.removeprefix("FAILED ").split(" - ", 1)[0].strip()
        for line in (stdout.read_text(errors="replace").splitlines() if stdout.is_file() else [])
        if line.startswith("FAILED tests/")
    })
    candidate_error = evidence.get("candidate_error")
    regraded = False
    text = stdout.read_text(errors="replace") if stdout.is_file() else ""
    if reward is None and candidate_error is None and re.search(
        r'File "/app/src/click/[^"]+", line \d+.*?\n(?:.*\n){0,4}?E?\s*(SyntaxError|IndentationError|TabError)', text
    ):
        # Trials graded before the verifier's import pre-check: the candidate left Click unimportable.
        error = re.findall(r"(SyntaxError|IndentationError|TabError)[^\n]*", text)[-1]
        candidate_error, reward, regraded = f"Candidate source does not import: {error}", 0.0, True
    return {
        "task": result.get("task_name"),
        "candidate_error": candidate_error,
        "regraded": regraded,
        "trial": result.get("trial_name"),
        "reward": reward,
        "feature_cases": evidence.get("feature_cases"),
        "feature": evidence.get("feature"),
        "regression_failed": (evidence.get("regression") or {}).get("failed"),
        "regressions_broken": broken,
        "verifier_errors": evidence.get("errors"),
        "exception": failure.get("exception_type"),
        "input_tokens": agent.get("n_input_tokens"),
        "output_tokens": agent.get("n_output_tokens"),
        "cost_usd": agent.get("cost_usd"),
        "agent_started_at": timing.get("started_at"),
        "agent_finished_at": timing.get("finished_at"),
    }


def outcome(trial):
    if trial.get("candidate_error"):
        return "broke-build"
    if trial["reward"] is None:
        return "error"
    if trial["reward"] == 1.0:
        return "solved"
    if trial["regression_failed"]:
        return "broke-regressions"
    return "partial" if trial["reward"] > 0 else "failed"


def summarize(models, trials, tasks):
    by_model = {}
    for model in models:
        rows = [trial for trial in trials if trial["model"] == model]
        scored = [row for row in rows if row["reward"] is not None]
        by_model[model] = {
            "trials": len(rows),
            "scored": len(scored),
            "solved": sum(row["outcome"] == "solved" for row in rows),
            "mean_reward": round(sum(row["reward"] for row in scored) / len(scored), 3) if scored else None,
            "outcomes": {name: sum(row["outcome"] == name for row in rows) for name in (
                "solved", "partial", "failed", "broke-regressions", "broke-build", "error",
            )},
        }
    by_task = {}
    for task in tasks:
        rows = [trial for trial in trials if trial["task"] == task and trial["reward"] is not None]
        by_task[task] = {
            "scored": len(rows),
            "solve_rate": round(sum(row["outcome"] == "solved" for row in rows) / len(rows), 3) if rows else None,
            "mean_reward": round(sum(row["reward"] for row in rows) / len(rows), 3) if rows else None,
            "rewards": {row["model"]: row["reward"] for row in rows},
        }
    return by_model, by_task


def run_evaluation(tasks_dir, out, models, env_file=None, attempts=1, max_turns=DEFAULT_MAX_TURNS,
                   concurrency=1, llm_retries=8, log=print):
    tasks_dir, out = tasks_dir.resolve(), out.resolve()
    task_names = sorted(path.name for path in tasks_dir.iterdir() if (path / "task.toml").is_file())
    if not task_names:
        raise ValueError(f"No Harbor task packages found in {tasks_dir}")
    binary, detail = preflight()
    if binary is None:
        raise ValueError(detail)
    secrets = load_env_file(env_file)
    out.mkdir(parents=True, exist_ok=False)
    raw = out / ".harbor"
    raw.mkdir()
    env = os.environ.copy()
    env.update(secrets, NO_COLOR="1", COLUMNS="180")

    trials = []
    started = time.monotonic()
    for model in models:
        job = model_slug(model)
        log(f"Running Terminus-2 with {model} on {len(task_names)} tasks")
        args = [
            binary, "run", "-p", str(tasks_dir), "-a", "terminus-2", "-m", model,
            "-k", str(attempts), "-n", str(concurrency), "-o", str(raw), "--job-name", job,
            "--ak", f"max_turns={max_turns}", "--ak", "record_terminal_session=false",
            "--ak", 'llm_call_kwargs={"num_retries": %d}' % llm_retries, "-y",
        ]
        raw_log = raw / f"{job}-host.log"
        with raw_log.open("w") as stream:
            try:
                completed = subprocess.run(
                    args, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT,
                    timeout=7200, check=False,
                )
                stream.write(f"\nHarbor process exit: {completed.returncode}\n")
            except (OSError, subprocess.TimeoutExpired) as exc:
                stream.write(f"\nHarbor run stopped: {type(exc).__name__}\n")
        text = redact(public_job_log(raw_log.read_text(errors="replace")), secrets.values())
        (out / f"harbor-{job}.log").write_text(text)
        for result_path in sorted((raw / job).glob("*/result.json")):
            trial = read_agent_trial(result_path.parent)
            trial["model"] = model
            trial["outcome"] = outcome(trial)
            trials.append(trial)

    by_model, by_task = summarize(models, trials, task_names)
    report = {
        "agent": "terminus-2",
        "harbor": detail,
        "models": models,
        "attempts_per_task": attempts,
        "max_turns": max_turns,
        "tasks": task_names,
        "by_model": by_model,
        "by_task": by_task,
        "trials": sorted(trials, key=lambda item: (item["model"], item["task"], item["trial"] or "")),
        "elapsed_seconds": round(time.monotonic() - started, 1),
    }
    write_json(out / "evaluation.json", report)
    (out / "evaluation.md").write_text(render(report))
    return report


def render(report):
    models = report["models"]
    lines = [
        "# Agent evaluation", "",
        f"Agent: Harbor {report['agent']} · attempts per task: {report['attempts_per_task']} · "
        f"turn limit: {report['max_turns']} · task containers have no network.",
        *([f"Trials interrupted by a provider error and rerun: {report['error_trials_replaced_by_rerun']}. "
           "Each model and task keeps exactly one scored attempt; a scored attempt is never retried."]
          if report.get("error_trials_replaced_by_rerun") else []), "",
        "| Model | Solved | Mean reward | Partial | Failed | Broke regressions | Broke build | Errors |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for model in models:
        row = report["by_model"][model]
        counts = row["outcomes"]
        lines.append(
            f"| {model} | {row['solved']}/{row['trials']} | {row['mean_reward']} | {counts['partial']} | "
            f"{counts['failed']} | {counts['broke-regressions']} | {counts['broke-build']} | {counts['error']} |"
        )
    lines += ["", "| Task | " + " | ".join(models) + " | Solve rate |",
              "|---|" + "---:|" * (len(models) + 1)]
    for task, row in report["by_task"].items():
        cells = [str(row["rewards"].get(model, "error")) for model in models]
        lines.append(f"| {task} | " + " | ".join(cells) + f" | {row['solve_rate']} |")
    notes = []
    for trial in report["trials"]:
        cases = trial.get("feature_cases") or {}
        passed = sum(value == "passed" for value in cases.values())
        detail = (
            f"{passed}/{len(cases)} feature tests passed" if cases
            else "tests could not run" if trial.get("candidate_error") else "no verifier result"
        )
        if trial.get("regressions_broken"):
            detail += "; broke upstream " + ", ".join(f"`{name}`" for name in trial["regressions_broken"])
        if trial.get("candidate_error"):
            detail += "; " + trial["candidate_error"] + (" (regraded 0.0)" if trial.get("regraded") else "")
        if trial.get("exception") and trial["exception"] != "RewardFileNotFoundError":
            detail += f"; agent stopped with {trial['exception']}"
        notes.append(f"- {trial['model']} · {trial['task']}: **{trial['outcome']}** ({detail})")
    if notes:
        lines += ["", "## Trial details", "", *notes]
    return "\n".join(lines) + "\n"


def merge_reports(sources, out):
    """Combine evaluation runs, such as one per model or a rerun of quota-interrupted trials.

    For each model and task the merged report keeps the last scored trial. A trial that ended in an
    infrastructure error (for example a provider rate limit) is replaced by a later scored rerun of
    the same model and task. The number of replaced error trials is reported.
    """
    reports = [json.loads((Path(source) / "evaluation.json").read_text()) for source in sources]
    models = list(dict.fromkeys(model for report in reports for model in report["models"]))
    tasks = sorted({task for report in reports for task in report["tasks"]})
    chosen, replaced = {}, 0
    for source, report in zip(sources, reports, strict=True):
        for model in report["models"]:
            raw = Path(source) / ".harbor" / model_slug(model)
            rows = [read_agent_trial(path.parent) for path in sorted(raw.glob("*/result.json"))]
            if not rows:
                rows = [trial for trial in report["trials"] if trial["model"] == model]
            for row in rows:
                row["model"] = model
                row["outcome"] = outcome(row)
                key = (model, row["task"])
                previous = chosen.get(key)
                if previous is not None and previous["outcome"] != "error" and row["outcome"] == "error":
                    continue
                if previous is not None:
                    if previous["outcome"] != "error":
                        raise ValueError(f"Two scored trials for {model} on {row['task']}")
                    replaced += 1
                chosen[key] = row
    trials = list(chosen.values())
    by_model, by_task = summarize(models, trials, tasks)
    merged = {
        "agent": reports[0]["agent"],
        "harbor": reports[0]["harbor"],
        "models": models,
        "attempts_per_task": reports[0]["attempts_per_task"],
        "max_turns": reports[0]["max_turns"],
        "tasks": tasks,
        "error_trials_replaced_by_rerun": replaced,
        "by_model": by_model,
        "by_task": by_task,
        "trials": sorted(trials, key=lambda item: (item["model"], item["task"], item["trial"] or "")),
    }
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    write_json(out / "agent-eval.json", merged)
    (out / "agent-eval.md").write_text(render(merged))
    return merged
