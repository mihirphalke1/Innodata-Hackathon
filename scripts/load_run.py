#!/usr/bin/env python3
"""Open a finished factory output folder in the workbench.

Copies the folder into .agent-run/runs/<id> and adds the download links the
workbench uses, then prints the id. Open the workbench and run
sessionStorage.setItem('taskfoundry.run', '<id>') to view it.
"""

import argparse
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load(source, run_id):
    if len(run_id) != 12 or any(c not in "0123456789abcdef" for c in run_id):
        raise SystemExit("The run id must be 12 lowercase hex characters.")
    target = ROOT / ".agent-run" / "runs" / run_id
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(source, target)
    report = json.loads((target / "report.json").read_text())
    report["id"] = run_id
    report["download_url"] = f"/api/runs/{run_id}/download"
    for task in report.get("tasks", []):
        task["download_url"] = f"/api/runs/{run_id}/tasks/{task['id']}/download"
    (target / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--id", default="a1f0c7000042")
    args = parser.parse_args()
    load(args.source, args.id)
    print(args.id)


if __name__ == "__main__":
    main()
