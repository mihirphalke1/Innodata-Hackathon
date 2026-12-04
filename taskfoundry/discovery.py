"""Find the work areas of a Python repository by reading its code.

An area is a public class large enough to carry a feature of its own, or the rest of a
module's public API taken together. Each area records the source file the model may edit,
the upstream test files that exercise it (found by counting references to its public
names), and a focus text built from its docstrings and public methods. Nothing here is
specific to Click: point it at another src-layout Python package and it finds that
package's areas. Optional hints, keyed by area id, add one line of maintainer context.
"""

import ast
import re
from pathlib import Path

GENERIC = {"output", "stdout", "stderr", "write", "get", "name", "value", "convert", "invoke", "main", "close",
           "open", "format", "parse", "run", "make", "add", "get_default", "to_info_dict", "callback"}
CLASS_LINES = 80      # a public class this long becomes an area of its own
MODULE_LINES = 40     # the rest of a module must be at least this much public code


def first_sentence(doc):
    if not doc:
        return ""
    text = " ".join(doc.split())
    match = re.match(r"(.+?[.!?])(\s|$)", text)
    return (match.group(1) if match else text)[:220]


def public_methods(node, limit=10):
    names = [item.name for item in node.body if isinstance(item, ast.FunctionDef)
             and (not item.name.startswith("_") or item.name == "__init__")]
    return names[:limit]


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def discover_areas(baseline, package, hints=None, limit=12):
    """Return up to `limit` areas, the most tested first, in the same shape the factory uses."""
    baseline = Path(baseline)
    source_root = baseline / "src" / package
    test_texts = {path.relative_to(baseline).as_posix(): path.read_text(errors="replace")
                  for path in sorted((baseline / "tests").rglob("test_*.py"))}
    hints = hints or {}
    found = []
    for path in sorted(source_root.glob("*.py")):
        if path.name.startswith("_"):
            continue
        rel = path.relative_to(baseline).as_posix()
        tree = ast.parse(path.read_text())
        rest_names, rest_lines, rest_docs = [], 0, []
        module = path.stem
        for node in tree.body:
            if not isinstance(node, (ast.ClassDef, ast.FunctionDef)) or node.name.startswith("_"):
                continue
            lines = (node.end_lineno or node.lineno) - node.lineno + 1
            if isinstance(node, ast.ClassDef) and lines >= CLASS_LINES:
                methods = public_methods(node)
                focus = (f"class {node.name} in {rel}: {first_sentence(ast.get_docstring(node))} "
                         f"Public methods: {', '.join(methods) or 'none'}.")
                found.append({"id": slug(f"{module}-{node.name}"), "title": f"{node.name} ({module})",
                              "files": (rel,), "primary": (node.name,),
                              "names": tuple(m for m in methods if not m.startswith("_") and m not in GENERIC),
                              "focus": focus, "lines": lines})
            elif node.name not in rest_names:
                rest_names.append(node.name)
                rest_lines += lines
                if len(rest_docs) < 6:
                    rest_docs.append(f"{node.name}: {first_sentence(ast.get_docstring(node))}".rstrip(": "))
        if rest_lines >= MODULE_LINES and rest_names:
            focus = f"The public API of {rel}: " + "; ".join(rest_docs) + "."
            if len(rest_names) > len(rest_docs):
                focus += f" Also: {', '.join(rest_names[len(rest_docs):len(rest_docs) + 10])}."
            found.append({"id": slug(module), "title": f"{module}.py", "files": (rel,),
                          "primary": tuple(n for n in rest_names if n not in GENERIC) or tuple(rest_names), "names": (),
                          "focus": focus, "lines": rest_lines})

    areas = []
    for area in found:
        def count(names, text):
            if not names:
                return 0
            return len(re.findall(r"\b(" + "|".join(map(re.escape, names[:12])) + r")\b", text))

        scores = sorted(((2 * count(area["primary"], text) + count(area["names"], text), name)
                         for name, text in test_texts.items()), reverse=True)
        tests = tuple(name for score, name in scores[:2] if score)
        if not tests:
            continue
        focus = area["focus"]
        if area["id"] in hints:
            focus += " Maintainer hint: " + hints[area["id"]]
        areas.append({"id": area["id"], "title": area["title"], "files": area["files"], "tests": tests,
                      "focus": focus + " Add a new keyword argument, method or rule with exact, testable behaviour.",
                      "score": sum(score for score, _ in scores[:2])})
    areas.sort(key=lambda a: (-a["score"], a["id"]))
    return tuple({k: v for k, v in area.items() if k != "score"} for area in areas[:limit])
