"""Execute and corroborate local Harbor 0.25.0 Docker trials."""

import json
import os
import shutil
import subprocess
from pathlib import Path

from .engine import ROOT
from .models import HARBOR_VERSION
from .package import write_json


def harbor_executable():
    configured = os.environ.get("TASKFOUNDRY_HARBOR")
    if configured:
        return shutil.which(configured)
    local = ROOT / ".agent-run" / "harbor" / "bin" / "harbor"
    return shutil.which("harbor") or (str(local) if local.is_file() else None)


def preflight():
    binary = harbor_executable()
    if binary is None:
        return None, f"Install Harbor {HARBOR_VERSION} using the README setup commands."
    try:
        version = subprocess.run(
            [binary, "--version"], capture_output=True, text=True, timeout=15, check=False,
        )
        if version.returncode or version.stdout.strip() != HARBOR_VERSION:
            return None, f"TaskFoundry requires Harbor {HARBOR_VERSION}."
        docker = subprocess.run(
            ["docker", "info", "--format", "{{.ServerVersion}}"],
            capture_output=True, text=True, timeout=15, check=False,
        )
        if docker.returncode or not docker.stdout.strip():
            return None, "The local Docker engine is unreachable."
    except (OSError, subprocess.TimeoutExpired):
        return None, "Harbor or Docker could not be started."
    return binary, docker.stdout.strip()


def _read_trial(trial, check):
    result = json.loads((trial / "result.json").read_text())
    evidence_file = trial / "verifier" / "taskfoundry.json"
    evidence = json.loads(evidence_file.read_text()) if evidence_file.is_file() else {}
    raw_reward = ((result.get("verifier_result") or {}).get("rewards") or {}).get("reward")
    failure = result.get("exception_info")
    info = result.get("agent_info") or {}
    if not evidence or failure or raw_reward is None or raw_reward != evidence.get("reward"):
        evidence["reward"] = None
        evidence.setdefault("errors", []).append(
            f"Harbor trial failed: {failure.get('exception_type', 'trial error')}."
            if failure else "Harbor did not confirm the verifier result."
        )
    evidence["trial"] = {
        "name": result.get("trial_name"),
        "task_checksum": result.get("task_checksum"),
        "agent": info.get("name") or check,
        "harbor_reward": raw_reward,
        "exception_type": failure.get("exception_type") if failure else None,
        "started_at": result.get("started_at"),
        "finished_at": result.get("finished_at"),
    }
    return result["task_name"], evidence


def public_job_log(raw_text):
    """Keep the observed CLI results and omit its private path and upload hints."""
    summary, footer, details = raw_text.partition("\nJob Info\n")
    if footer:
        recorded = [line for line in details.splitlines() if line.startswith((
            "Total runtime:", "Harbor process exit:", "Harbor run stopped:",
        ))]
        raw_text = "\n".join([summary.rstrip(), "", *recorded]) + "\n"
    return raw_text.replace(str(ROOT), "[workspace]").replace(str(Path.home()), "[home]")


def validate_harbor(out, update):
    binary, detail = preflight()
    task_names = {path.name for path in (out / "tasks").iterdir() if path.is_dir()}
    if not binary:
        for task in sorted(task_names):
            for check in ("nop", "oracle"):
                update(task, check, {"reward": None, "errors": [detail]})
        return

    raw = out / ".harbor"
    raw.mkdir()
    evidence_root = out / "evidence"
    write_json(evidence_root / "harbor-runtime.json", {
        "harbor": HARBOR_VERSION, "docker": detail, "environment": "docker",
    })
    env = os.environ.copy()
    env["NO_COLOR"] = "1"
    env["COLUMNS"] = "180"
    for check in ("nop", "oracle"):
        log = evidence_root / f"harbor-{check}.log"
        raw_log = raw / f"{check}-host.log"
        args = [
            binary, "run", "-p", str(out / "tasks"), "-a", check, "-k", "1",
            "-n", "2", "-o", str(raw), "--job-name", check, "-y",
        ]
        with raw_log.open("w") as stream:
            try:
                completed = subprocess.run(
                    args, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT,
                    timeout=1800, check=False,
                )
                stream.write(f"\nHarbor process exit: {completed.returncode}\n")
            except (OSError, subprocess.TimeoutExpired) as exc:
                stream.write(f"\nHarbor run stopped: {type(exc).__name__}\n")
        log.write_text(public_job_log(raw_log.read_text(errors="replace")))

        seen = set()
        for result_path in sorted((raw / check).glob("*/result.json")):
            trial = result_path.parent
            task_name, report = _read_trial(trial, check)
            if task_name not in task_names or task_name in seen:
                continue
            seen.add(task_name)
            folder = evidence_root / task_name / "harbor"
            folder.mkdir(parents=True, exist_ok=True)
            write_json(folder / f"{check}.json", report)
            for name in ("test-stdout.txt", "test-stderr.txt", "reward.txt"):
                source = trial / "verifier" / name
                if source.is_file():
                    shutil.copyfile(source, folder / f"{check}-{name}")
            update(task_name, check, report)
        for task_name in sorted(task_names - seen):
            update(task_name, check, {
                "reward": None, "errors": [f"No Harbor trial result was found. See {log.name}."],
            })
