"""Run the factory from a terminal or a local browser."""

import argparse
import json
import subprocess
import sys
from pathlib import Path

from .engine import DEFAULT_BASELINE, DEFAULT_SEED, check_seed, run_batch


def main():
    parser = argparse.ArgumentParser(prog="python -m taskfoundry")
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("generate", "build"):
        action = commands.add_parser(command)
        action.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE)
        action.add_argument("--seed", type=int, default=DEFAULT_SEED)
        action.add_argument("--out", type=Path, required=True)
        if command == "build":
            action.add_argument("--harbor", action="store_true", help="Also run Harbor NOP and Oracle in Docker.")
    serve = commands.add_parser("serve")
    serve.add_argument("--port", type=int, default=8765)
    serve.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE)
    args = parser.parse_args()

    if args.command == "serve":
        from .server import serve_browser

        serve_browser(args.baseline.resolve(), args.port)
        return 0

    try:
        checked_seed = check_seed(args.seed)
        report = run_batch(
            args.baseline, args.out, checked_seed, with_harbor=getattr(args, "harbor", False),
            generate_only=args.command == "generate",
        )
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        print(f"TaskFoundry: {error}", file=sys.stderr)
        return 1
    print(json.dumps({
        "status": report["status"], "message": report["message"],
        "report": str(args.out / "report.json"),
    }, indent=2))
    return int(report["status"] != "completed")


if __name__ == "__main__":
    raise SystemExit(main())
