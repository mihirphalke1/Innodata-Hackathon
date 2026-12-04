#!/usr/bin/env python3
"""Publish a finished AI factory run into submission/.

Writes submission/ai-run/ (run.json, upstream-passed.json, provenance/ and sha256.json of each
task archive), copies the batch archive to submission/taskfoundry-ai-seed-<seed>.zip and writes
a summary to submission/evidence/ai-factory.json. Replays read submission/ai-run/.
"""

import argparse
import hashlib
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("run", type=Path)
    parser.add_argument("--dest", type=Path, default=ROOT / "submission")
    args = parser.parse_args()
    report = json.loads((args.run / "report.json").read_text())
    manifest = json.loads((args.run / "run.json").read_text())
    if report["status"] != "completed":
        raise SystemExit(f"The run did not complete: {report['message']}")

    target = args.dest / "ai-run"
    if target.exists():
        shutil.rmtree(target)
    (target / "provenance").mkdir(parents=True)
    for name in ("run.json", "upstream-passed.json"):
        shutil.copy2(args.run / name, target / name)
    for path in sorted((args.run / "provenance").glob("*.json")):
        shutil.copy2(path, target / "provenance" / path.name)
    hashes = {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
              for path in sorted((args.run / "exports").glob("*.zip")) if path.name != "taskfoundry-batch.zip"}
    (target / "sha256.json").write_text(json.dumps(hashes, indent=2, sort_keys=True) + "\n")
    shutil.copy2(args.run / "exports" / "taskfoundry-batch.zip",
                 args.dest / f"taskfoundry-ai-seed-{report['seed']}.zip")

    by_id = {c["id"]: c for c in report["candidates"]}
    tasks = []
    for task in report["tasks"]:
        checks = {c["id"]: c for c in task["checks"]}
        candidate = by_id.get(task["candidate"], {})
        tasks.append({
            "id": task["id"], "title": task["title"], "area": task.get("area"), "category": task.get("category"),
            "candidate": task["candidate"], "attempts": candidate.get("attempts"),
            "rewards": {key: checks.get(key, {}).get("reward") for key in
                        ("local-nop", "local-oracle", "harbor-nop", "harbor-oracle")},
            "mutants_caught": sum(m["status"] == "passed" for m in task["mutants"]), "mutants": len(task["mutants"]),
            "charter": task.get("charter"),
        })
    rejected = [{"id": c["id"], "category": c.get("category"), "area": c["area"], "title": c["title"],
                 "reason": c.get("reason", "")} for c in report["candidates"] if c["status"] == "rejected"]
    summary = {
        "seed": report["seed"], "model": manifest["model"], "prompt_version": manifest.get("prompt_version"),
        "areas": manifest.get("areas"), "upstream_commit": report.get("upstream_commit"),
        "base_commit": report["commit"], "stats": report["stats"], "tasks": tasks, "rejected": rejected,
        "areas_discovered": report.get("areas", []),
    }
    (args.dest / "evidence").mkdir(exist_ok=True)
    (args.dest / "evidence" / "ai-factory.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({"tasks": len(tasks), "rejected": len(rejected), "archive": f"taskfoundry-ai-seed-{report['seed']}.zip"}))


if __name__ == "__main__":
    main()
