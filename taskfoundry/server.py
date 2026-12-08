"""HTTP API for the TaskFoundry workbench.

Loopback-only by default. TASKFOUNDRY_PUBLIC=1 (used by the hosted demo) listens on all
interfaces and accepts any Host, but still only takes POSTs from the page's own origin.
TASKFOUNDRY_FEATURED_RUN names a finished run the page opens when nothing else is selected.
"""

import copy
import json
import mimetypes
import os
import re
import threading
import uuid
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .engine import DEFAULT_SEED, ROOT, check_baseline, check_seed, recipe_batch, run_batch
from .harbor import preflight
from .models import CLICK_COMMIT, CLICK_REPO, CLICK_TAG, HARBOR_VERSION

AI_MODEL = "gemini/gemini-3.5-flash-lite"
ENV_FILE = ROOT / ".env.eval"
RECORDED = ROOT / "submission" / "ai-run"


def model_keys():
    from .agent_eval import load_env_file

    return load_env_file(ENV_FILE) if ENV_FILE.is_file() else {}

STATIC = Path(__file__).with_name("static")
RUNS = ROOT / ".agent-run" / "runs"
PUBLIC = os.environ.get("TASKFOUNDRY_PUBLIC") == "1"
FEATURED_RUN = os.environ.get("TASKFOUNDRY_FEATURED_RUN")
STATIC_ROUTES = {"/": "index.html", "/styles.css": "styles.css", "/app.js": "app.js"}
RUN_ROUTE = re.compile(
    r"/api/runs/([0-9a-f]{12})(?:(/download)|/tasks/([a-z0-9-]+)/(log|download))?$"
)


class Workbench:
    def __init__(self, baseline):
        self.baseline = baseline
        self.lock = threading.Lock()
        self.active = None
        self.runs = {}

    def config(self):
        baseline_error = None
        families = []
        try:
            check_baseline(self.baseline)
            families = [
                {"id": recipe.id, "title": recipe.title, "summary": recipe.summary}
                for recipe in recipe_batch(self.baseline, DEFAULT_SEED)
            ]
        except (ImportError, OSError, ValueError) as error:
            baseline_error = str(error)
        harbor, detail = preflight()
        keys = model_keys()
        live = bool(keys.get("GEMINI_API_KEY") or os.environ.get("GEMINI_API_KEY"))
        recorded = recorded_run()
        ai_available = live or recorded is not None
        return {
            "ai_available": ai_available, "ai_model": AI_MODEL,
            "ai_replay": None if live or recorded is None else recorded,
            "ai_error": None if ai_available else "Add GEMINI_API_KEY to .env.eval to use the AI factory.",
            "repo": CLICK_REPO, "commit": CLICK_COMMIT, "tag": CLICK_TAG,
            "harbor_version": HARBOR_VERSION, "default_seed": DEFAULT_SEED,
            "baseline_available": baseline_error is None, "baseline_error": baseline_error,
            "harbor_available": harbor is not None, "harbor_error": None if harbor else detail,
            "families": families,
            "active_run": self.active,
            "featured_run": FEATURED_RUN if FEATURED_RUN and (RUNS / FEATURED_RUN / "report.json").is_file() else None,
        }

    def start(self, seed, use_harbor, engine="recipes", target=5):
        check_seed(seed)
        if type(use_harbor) is not bool:
            raise ValueError("Choose local pytest or Harbor validation.")
        if engine not in ("recipes", "ai"):
            raise ValueError("Choose the AI factory or the recipe library.")
        if engine == "ai" and (type(target) is not int or not 1 <= target <= 30):
            raise ValueError("Choose between 1 and 30 tasks.")
        check_baseline(self.baseline)
        if use_harbor and preflight()[0] is None:
            raise ValueError("Harbor or Docker is unavailable here, so choose local pytest validation.")
        with self.lock:
            if self.active:
                raise Busy(self.active)
            run_id = uuid.uuid4().hex[:12]
            self.active = run_id
            self.runs[run_id] = {
                "id": run_id, "status": "queued", "phase": "queued", "seed": seed,
                "harbor": use_harbor, "message": "Preparing the Click baseline.", "tasks": [],
                "mode": engine, "target": target if engine == "ai" else 5,
            }
        threading.Thread(
            target=self.perform, args=(run_id, seed, use_harbor, engine, target), daemon=True,
        ).start()
        return run_id

    def perform(self, run_id, seed, use_harbor, engine="recipes", target=5):
        def remember(report):
            with self.lock:
                self.runs[run_id] = copy.deepcopy(report)

        try:
            if engine == "ai":
                from .ai_factory import run_factory

                keys = model_keys()
                live = bool(keys.get("GEMINI_API_KEY") or os.environ.get("GEMINI_API_KEY"))
                recorded = None if live else recorded_run()
                if recorded:
                    seed, target = recorded["seed"], recorded["target"]
                run_factory(
                    self.baseline, RUNS / run_id, seed, target=target, model=AI_MODEL, keys=keys,
                    workers=3, with_harbor=use_harbor, on_update=remember, run_id=run_id,
                    replay=RECORDED / "provenance" if recorded else None,
                    max_candidates=recorded["max_candidates"] if recorded else None,
                    areas=(recorded.get("areas") or "curated") if recorded else "discovered",
                )
            else:
                run_batch(self.baseline, RUNS / run_id, seed, use_harbor, remember, run_id)
        except Exception as error:
            with self.lock:
                self.runs[run_id].update(
                    status="failed", phase="complete",
                    message="The run stopped before validation finished.", error=str(error),
                )
        finally:
            with self.lock:
                self.active = None

    def get(self, run_id):
        with self.lock:
            if run_id in self.runs:
                return copy.deepcopy(self.runs[run_id])
        report = RUNS / run_id / "report.json"
        if not report.is_file():
            return None
        state = json.loads(report.read_text())
        if state["status"] in ("queued", "running"):
            state.update(status="failed", phase="complete",
                         message="The workbench stopped before this run completed.")
        return state


def recorded_run():
    """The committed AI run that replays without a model key, if present."""
    manifest = RECORDED / "run.json"
    if not manifest.is_file() or not (RECORDED / "provenance").is_dir():
        return None
    data = json.loads(manifest.read_text())
    return {key: data.get(key) for key in ("seed", "target", "max_candidates", "model", "areas")}


class Busy(Exception):
    """Another batch is running; carries its id so the browser can follow it."""

    def __init__(self, run_id):
        super().__init__("A batch is already running.")
        self.run_id = run_id


def serve_browser(baseline, port):
    RUNS.mkdir(parents=True, exist_ok=True)
    workbench = Workbench(baseline)
    origins = {f"http://127.0.0.1:{port}", f"http://localhost:{port}"}
    hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    class Handler(BaseHTTPRequestHandler):
        def send_bytes(self, content, media, status=HTTPStatus.OK, filename=None):
            self.send_response(status)
            self.send_header("Content-Type", media)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy",
                             "default-src 'self'; script-src 'self'; style-src 'self'; "
                             "img-src 'self' data:; object-src 'none'; "
                             + ("frame-ancestors https://huggingface.co" if PUBLIC else "frame-ancestors 'none'"))
            if filename:
                self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
            self.end_headers()
            try:
                self.wfile.write(content)
            except (BrokenPipeError, ConnectionResetError):
                return

        def send_json(self, content, status=HTTPStatus.OK):
            self.send_bytes(json.dumps(content).encode(), "application/json", status)

        def accepted_host(self):
            if PUBLIC:
                return True
            if self.headers.get("Host") not in hosts:
                self.send_json({"error": "Use the local TaskFoundry address."}, HTTPStatus.FORBIDDEN)
                return False
            return True

        def do_GET(self):
            if not self.accepted_host():
                return
            page = self.path.split("?", 1)[0]  # "/?run=<id>" still serves the workbench page
            if page in STATIC_ROUTES:
                path = STATIC / STATIC_ROUTES[page]
                media = mimetypes.guess_type(path)[0] or "text/plain"
                self.send_bytes(path.read_bytes(), media)
                return
            if self.path == "/api/config":
                self.send_json(workbench.config())
                return

            route = RUN_ROUTE.fullmatch(self.path)
            if not route:
                self.send_json({"error": "Unknown route."}, HTTPStatus.NOT_FOUND)
                return
            run_id, batch_download, task_id, task_action = route.groups()
            state = workbench.get(run_id)
            if state is None:
                self.send_json({"error": "This run is no longer available."}, HTTPStatus.NOT_FOUND)
                return
            directory = RUNS / run_id
            if task_id and all(task["id"] != task_id for task in state["tasks"]):
                self.send_json({"error": "Unknown task."}, HTTPStatus.NOT_FOUND)
                return
            if task_action == "log":
                log_dir = directory / "evidence" / task_id
                logs = [
                    f"=== {path.relative_to(log_dir)} ===\n{path.read_text(errors='replace')}"
                    for path in sorted(log_dir.glob("*/*"))
                    if path.suffix == ".log" or "stdout" in path.name or "stderr" in path.name
                ]
                text = "\n\n".join(logs) if logs else "No test log is available for this task yet."
                self.send_bytes(text.encode(), "text/plain; charset=utf-8")
            elif batch_download or task_action == "download":
                filename = f"{task_id}.zip" if task_id else "taskfoundry-batch.zip"
                path = directory / "exports" / filename
                if not path.is_file():
                    self.send_json({"error": "The archive is still being prepared."}, HTTPStatus.NOT_FOUND)
                    return
                self.send_bytes(path.read_bytes(), "application/zip", filename=filename)
            else:
                self.send_json(state)

        def do_POST(self):
            if not self.accepted_host():
                return
            if self.path != "/api/runs":
                self.send_json({"error": "Unknown route."}, HTTPStatus.NOT_FOUND)
                return
            host = self.headers.get("Host", "")
            allowed = {f"https://{host}", f"http://{host}"} if PUBLIC else origins
            if self.headers.get("Origin") not in allowed | {None}:
                self.send_json({"error": "This origin cannot start a local run."}, HTTPStatus.FORBIDDEN)
                return
            if self.headers.get_content_type() != "application/json":
                self.send_json({"error": "Send a JSON request."}, HTTPStatus.UNSUPPORTED_MEDIA_TYPE)
                return
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 1 <= size <= 4096:
                    raise ValueError("Request body must be between 1 and 4096 bytes.")
                data = json.loads(self.rfile.read(size))
                if not isinstance(data, dict):
                    raise ValueError("Send a JSON object with seed and harbor fields.")
                run_id = workbench.start(
                    data.get("seed"), data.get("harbor"), data.get("engine", "recipes"), data.get("target", 5),
                )
            except Busy as error:
                self.send_json({"error": str(error), "id": error.run_id}, HTTPStatus.CONFLICT)
            except (ValueError, UnicodeError) as error:
                self.send_json({"error": str(error)}, HTTPStatus.BAD_REQUEST)
            else:
                self.send_json({"id": run_id}, HTTPStatus.ACCEPTED)

    address = "0.0.0.0" if PUBLIC else "127.0.0.1"
    with ThreadingHTTPServer((address, port), Handler) as server:
        print(f"TaskFoundry is listening on http://{address}:{port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            return
