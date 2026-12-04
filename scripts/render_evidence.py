#!/usr/bin/env python3
"""Render the variation matrix and agent evaluation JSON as PNG cards for docs and video."""

import argparse
import html
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

STYLE = """
* { box-sizing: border-box; }
body { margin: 0; background: #f4f1ea; font-family: -apple-system, "Helvetica Neue", Arial, sans-serif; color: #15352d; }
.card { width: 1440px; padding: 56px 64px 48px; }
h1 { font: 700 44px/1.1 Georgia, serif; margin: 0 0 10px; }
.lede { font-size: 21px; color: #3d5a50; margin: 0 0 30px; max-width: 1200px; }
.grid { display: grid; grid-template-columns: repeat(5, 1fr); gap: 18px; }
.fam { background: #fffdf8; border: 1px solid #d9d3c4; border-radius: 6px; padding: 16px; }
.fam h2 { font-size: 16px; margin: 0 0 10px; }
table { border-collapse: collapse; width: 100%; font-variant-numeric: tabular-nums; }
td, th { text-align: center; padding: 6px 4px; font-size: 15px; }
th { color: #61786f; font-weight: 600; }
td.diag { background: #e3efe8; color: #1d5b3f; font-weight: 700; }
td.off { background: #f7e3dc; color: #8a2d16; font-weight: 700; }
.legend { font-size: 13px; color: #61786f; margin-top: 10px; line-height: 1.45; }
.stats { display: flex; gap: 18px; margin-top: 26px; }
.stat { flex: 1; background: #15352d; color: #fff; border-radius: 6px; padding: 18px 20px; }
.stat b { display: block; font-size: 34px; }
.stat span { font-size: 15px; color: #cbded2; }
.wide td, .wide th { font-size: 18px; padding: 12px 14px; text-align: left; border-bottom: 1px solid #e3ddd0; }
.wide td.num { text-align: right; }
.pill { display: inline-block; padding: 3px 10px; border-radius: 12px; font-weight: 700; font-size: 15px; }
.solved { background: #e3efe8; color: #1d5b3f; } .partial { background: #fbefd2; color: #7a5200; }
.failed { background: #f7e3dc; color: #8a2d16; } .error { background: #e6e6e6; color: #444; }
"""


def page(body):
    return f"<!doctype html><html><head><meta charset='utf-8'><style>{STYLE}</style></head><body>{body}</body></html>"


def variation_card(report):
    summary = report["summary"]
    blocks = []
    for family in report["families"]:
        size = len(family["variants"])
        rows = ["<tr><th></th>" + "".join(f"<th>T{j + 1}</th>" for j in range(size)) + "</tr>"]
        for i, row in enumerate(family["matrix"]):
            cells = "".join(
                f"<td class='{'diag' if i == j else 'off'}'>{len(cell['failed'])}/{cell['total']}</td>"
                for j, cell in enumerate(row)
            )
            rows.append(f"<tr><th>S{i + 1}</th>{cells}</tr>")
        legend = "<br>".join(
            f"{index + 1} = {html.escape(entry['label'])}" for index, entry in enumerate(family["variants"])
        )
        blocks.append(
            f"<div class='fam'><h2>{html.escape(family['family'])}</h2><table>{''.join(rows)}</table>"
            f"<div class='legend'>{legend}</div></div>"
        )
    stats = [
        (f"{summary['variants']}", "policy variants across 5 families"),
        (f"{summary['possible_batches']}", "possible five-task batches"),
        (f"{summary['variants_validated']}/{summary['variants']}", "variants pass NOP, Oracle, mutation gates"),
        (f"{summary['mutants_caught']}/{summary['mutants_total']}", "deliberate wrong implementations caught"),
        (f"{summary['ordered_pairs_distinguished']}/{summary['ordered_pairs']}", "variant pairs that need different code"),
    ]
    stat_html = "".join(f"<div class='stat'><b>{value}</b><span>{label}</span></div>" for value, label in stats)
    return page(
        "<div class='card'><h1>Variation is behavioral, and measured</h1>"
        "<p class='lede'>Row S<i>i</i> applies variant <i>i</i>'s reference solution; column T<i>j</i> runs variant "
        "<i>j</i>'s hidden feature tests against it. Green diagonal: each reference passes its own tests. "
        "Red off-diagonal: failing tests, so no two variants can be solved by the same code.</p>"
        f"<div class='grid'>{''.join(blocks)}</div><div class='stats'>{stat_html}</div></div>"
    )


def evaluation_card(report):
    models = report["models"]
    head = "<tr><th>Task</th>" + "".join(f"<th>{html.escape(m.split('/', 1)[-1])}</th>" for m in models) + "</tr>"
    rows = []
    for task, row in report["by_task"].items():
        cells = []
        for model in models:
            trial = next((t for t in report["trials"] if t["task"] == task and t["model"] == model), None)
            if trial is None:
                cells.append("<td><span class='pill error'>not run</span></td>")
                continue
            kind = {"solved": "solved", "partial": "partial", "error": "error"}.get(trial["outcome"], "failed")
            label = trial["outcome"] if trial["reward"] is None else f"{trial['outcome']} · {trial['reward']:.2f}"
            cells.append(f"<td><span class='pill {kind}'>{html.escape(label)}</span></td>")
        rows.append(f"<tr><td>{html.escape(task)}</td>{''.join(cells)}</tr>")
    totals = "".join(
        f"<div class='stat'><b>{report['by_model'][m]['solved']}/{report['by_model'][m]['trials']}</b>"
        f"<span>solved by {html.escape(m.split('/', 1)[-1])}</span></div>" for m in models
    )
    return page(
        "<div class='card'><h1>Real agents attempt the generated tasks</h1>"
        f"<p class='lede'>Harbor {html.escape(report['agent'])} agent, {report['attempts_per_task']} attempt per task, "
        f"up to {report['max_turns']} turns. Task containers have no network; the verifier is the same hidden test suite "
        "used for NOP and Oracle.</p>"
        f"<table class='wide'>{head}{''.join(rows)}</table><div class='stats'>{totals}</div></div>"
    )


def shoot(browser, markup, out):
    tab = browser.new_page(viewport={"width": 1440, "height": 900}, device_scale_factor=1)
    tab.set_content(markup)
    tab.locator(".card").screenshot(path=str(out))
    tab.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--variation", type=Path, default=Path("submission/evidence/variation.json"))
    parser.add_argument("--evaluation", type=Path, default=Path("submission/evidence/agent-eval.json"))
    parser.add_argument("--out", type=Path, default=Path("docs/images"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        shoot(browser, variation_card(json.loads(args.variation.read_text())), args.out / "variation-matrix.png")
        if args.evaluation.is_file():
            shoot(browser, evaluation_card(json.loads(args.evaluation.read_text())), args.out / "agent-eval.png")
        browser.close()


if __name__ == "__main__":
    main()
