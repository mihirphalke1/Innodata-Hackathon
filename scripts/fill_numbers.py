#!/usr/bin/env python3
"""Fill {{NAME}} placeholders in the docs from the published AI run summary."""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILES = ["README.md", "submission/README.md", "submission/portal-copy.md", "submission/pitch.md",
         "submission/requirements-coverage.md", "submission/technical-explanation.md"]


def main():
    summary = json.loads((ROOT / "submission/evidence/ai-factory.json").read_text())
    stats = summary["stats"]
    values = {
        "SEED": summary["seed"], "PROPOSED": stats["proposed"], "ACCEPTED": stats["accepted"],
        "REJECTED": stats["rejected"], "REPAIRS": stats["repairs"], "CALLS": stats["model_calls"],
        "MINUTES": round(stats["elapsed_seconds"] / 60), "CATEGORIES": len({t["category"] for t in summary["tasks"]}),
        "AREAS": len({t["area"] for t in summary["tasks"]}), "UPSTREAM": sys.argv[1] if len(sys.argv) > 1 else "2,433",
        "RATE": f"{round(100 * stats['accepted'] / max(1, stats['proposed']))}%",
        "CHARTER_BLOCKS": stats.get("charter_blocks", 0),
    }
    for name in FILES:
        path = ROOT / name
        text = path.read_text()
        filled = re.sub(r"\{\{([A-Z_]+)\}\}", lambda m: str(values[m.group(1)]), text)
        if filled != text:
            path.write_text(filled)
            print("filled", name)
    left = [name for name in FILES if "{{" in (ROOT / name).read_text()]
    if left:
        raise SystemExit(f"Placeholders left in {left}")


if __name__ == "__main__":
    main()
