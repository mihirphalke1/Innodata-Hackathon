"""Run the factory from a terminal or a local browser."""

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

from .engine import DEFAULT_BASELINE, DEFAULT_SEED, ROOT, check_seed, run_batch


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
    variation = commands.add_parser("variation", help="Validate every policy variant and the cross-policy matrix.")
    variation.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE)
    variation.add_argument("--out", type=Path, required=True)
    variation.add_argument("--matrix-only", action="store_true", help="Skip per-variant gate validation.")
    evaluate = commands.add_parser("evaluate", help="Run Harbor's Terminus-2 agent with real models on task packages.")
    evaluate.add_argument("--tasks", type=Path, required=True, help="Directory containing task packages.")
    evaluate.add_argument("--model", action="append", required=True, help="LiteLLM model name; repeat for several.")
    evaluate.add_argument("--out", type=Path, required=True)
    evaluate.add_argument("--env-file", type=Path, help="File with provider API keys, such as .env.eval.")
    evaluate.add_argument("--attempts", type=int, default=1)
    evaluate.add_argument("--max-turns", type=int, default=40)
    evaluate.add_argument("--concurrency", type=int, default=1)
    evaluate.add_argument("--llm-retries", type=int, default=8, help="LiteLLM retries with backoff for rate limits.")
    merge = commands.add_parser("merge-evaluations", help="Combine evaluation runs into one report.")
    merge.add_argument("runs", type=Path, nargs="+")
    merge.add_argument("--out", type=Path, required=True)
    factory = commands.add_parser("factory", help="Let a model propose and author tasks; keep only those that pass every gate.")
    factory.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE)
    factory.add_argument("--seed", type=int, default=DEFAULT_SEED)
    factory.add_argument("--target", type=int, default=5, help="Number of accepted tasks to produce.")
    factory.add_argument("--max-candidates", type=int, help="Stop after this many proposals (default 3x target).")
    factory.add_argument("--model", default="gemini/gemini-3.5-flash-lite")
    factory.add_argument("--env-file", type=Path, default=Path(".env.eval"), help="File with the provider API key.")
    factory.add_argument("--workers", type=int, default=3)
    factory.add_argument("--harbor", action="store_true", help="Also run Harbor NOP and Oracle on accepted tasks.")
    factory.add_argument("--replay", type=Path, help="Rebuild from a previous run's provenance folder without model calls.")
    factory.add_argument("--areas", choices=("discovered", "curated"), default="discovered",
                         help="Find work areas by reading the repository (default) or use the hand-written Click list.")
    factory.add_argument("--out", type=Path, required=True)
    replay = commands.add_parser(
        "replay", help="Rebuild the recorded AI run offline and check the archives match byte for byte.")
    replay.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE)
    replay.add_argument("--run", type=Path, default=ROOT / "submission" / "ai-run",
                        help="Folder with run.json, provenance/ and sha256.json.")
    replay.add_argument("--workers", type=int, default=3)
    replay.add_argument("--out", type=Path, required=True)
    serve = commands.add_parser("serve")
    serve.add_argument("--port", type=int, default=8765)
    serve.add_argument("--baseline", type=Path, default=DEFAULT_BASELINE)
    args = parser.parse_args()

    if args.command == "serve":
        from .server import serve_browser

        serve_browser(args.baseline.resolve(), args.port)
        return 0

    if args.command == "factory":
        from .agent_eval import load_env_file
        from .ai_factory import run_factory

        keys = load_env_file(args.env_file) if args.env_file and args.env_file.is_file() and not args.replay else {}
        try:
            report = run_factory(
                args.baseline, args.out, check_seed(args.seed), target=args.target,
                max_candidates=args.max_candidates, model=args.model, keys=keys, workers=args.workers,
                with_harbor=args.harbor, replay=args.replay, areas=args.areas,
            )
        except (ValueError, OSError, subprocess.CalledProcessError) as error:
            print(f"TaskFoundry: {error}", file=sys.stderr)
            return 1
        print(json.dumps({
            "status": report["status"], "message": report["message"], "stats": report["stats"],
            "tasks": [task["id"] for task in report["tasks"]], "report": str(args.out / "report.json"),
        }, indent=2))
        return int(report["status"] != "completed")

    if args.command == "replay":
        from .ai_factory import run_factory

        manifest = json.loads((args.run / "run.json").read_text())
        expected = json.loads((args.run / "sha256.json").read_text())
        report = run_factory(
            args.baseline, args.out, manifest["seed"], target=manifest["target"],
            max_candidates=manifest["max_candidates"], model=manifest["model"], workers=args.workers,
            replay=args.run / "provenance", areas=manifest.get("areas", "curated"),
        )
        rebuilt = {
            path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted((args.out / "exports").glob("*.zip")) if path.name != "taskfoundry-batch.zip"
        }
        identical = sum(rebuilt.get(name) == digest for name, digest in expected.items())
        result = {
            "status": "identical" if identical == len(expected) == len(rebuilt) else "different",
            "seed": manifest["seed"], "target": manifest["target"], "model": manifest["model"],
            "model_calls": report["stats"]["model_calls"], "tasks": len(rebuilt), "expected": len(expected),
            "identical": identical, "gates": report["status"],
            # Calls served by candidate and step because the prompt text differed on this machine.
            "prompt_drift": report["stats"].get("replay_drift", 0),
        }
        print(json.dumps(result, indent=2))
        return int(result["status"] != "identical")

    if args.command == "merge-evaluations":
        from .agent_eval import merge_reports

        merged = merge_reports(args.runs, args.out)
        print(json.dumps(merged["by_model"], indent=2))
        return 0

    if args.command == "evaluate":
        from .agent_eval import run_evaluation

        try:
            report = run_evaluation(
                args.tasks, args.out, args.model, env_file=args.env_file, attempts=args.attempts,
                max_turns=args.max_turns, concurrency=args.concurrency, llm_retries=args.llm_retries,
            )
        except (ValueError, OSError) as error:
            print(f"TaskFoundry: {error}", file=sys.stderr)
            return 1
        print(json.dumps({"by_model": report["by_model"], "report": str(args.out / "evaluation.md")}, indent=2))
        return 0

    if args.command == "variation":
        from .variation import run_variation

        try:
            report = run_variation(args.baseline, args.out, validate=not args.matrix_only)
        except (ValueError, OSError, subprocess.CalledProcessError) as error:
            print(f"TaskFoundry: {error}", file=sys.stderr)
            return 1
        summary = report["summary"]
        print(json.dumps(summary | {"report": str(args.out / "variation.md")}, indent=2))
        ok = (
            summary["all_diagonals_pass"]
            and summary["ordered_pairs_distinguished"] == summary["ordered_pairs"]
            and summary["variants_validated"] in (None, summary["variants"])
            and summary["mutants_caught"] in (None, summary["mutants_total"])
        )
        return int(not ok)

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
