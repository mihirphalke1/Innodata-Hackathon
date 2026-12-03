"""Loopback-only HTTP API for the TaskFoundry workbench."""

import copy
import json
import mimetypes
import re
import threading
import uuid
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .engine import DEFAULT_SEED, ROOT, check_baseline, check_seed, recipe_batch, run_batch
from .harbor import preflight
from .models import CLICK_COMMIT, CLICK_REPO, CLICK_TAG, HARBOR_VERSION

STATIC = Path(__file__).with_name("static")
RUNS = ROOT / ".agent-run" / "runs"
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
        return {
            "repo": CLICK_REPO, "commit": CLICK_COMMIT, "tag": CLICK_TAG,
            "harbor_version": HARBOR_VERSION, "default_seed": DEFAULT_SEED,
            "baseline_available": baseline_error is None, "baseline_error": baseline_error,
            "harbor_available": harbor is not None, "harbor_error": None if harbor else detail,
            "families": families,
        }

    def start(self, seed, use_harbor):
        check_seed(seed)
        if type(use_harbor) is not bool:
            raise ValueError("Choose local pytest or Harbor validation.")
        check_baseline(self.baseline)
        with self.lock:
            if self.active:
                raise Busy("A batch is already running.")
            run_id = uuid.uuid4().hex[:12]
            self.active = run_id
            self.runs[run_id] = {
                "id": run_id, "status": "queued", "phase": "queued", "seed": seed,
                "harbor": use_harbor, "message": "Preparing the Click baseline.", "tasks": [],
            }
        threading.Thread(
            target=self.perform, args=(run_id, seed, use_harbor), daemon=True,
        ).start()
        return run_id

    def perform(self, run_id, seed, use_harbor):
        def remember(report):
            with self.lock:
                self.runs[run_id] = copy.deepcopy(report)

        try:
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


class Busy(Exception):
    pass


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
                             "img-src 'self' data:; object-src 'none'; frame-ancestors 'none'")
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
            if self.headers.get("Host") not in hosts:
                self.send_json({"error": "Use the local TaskFoundry address."}, HTTPStatus.FORBIDDEN)
                return False
            return True

        def do_GET(self):
            if not self.accepted_host():
                return
            if self.path in STATIC_ROUTES:
                path = STATIC / STATIC_ROUTES[self.path]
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
            if self.headers.get("Origin") not in origins | {None}:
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
                run_id = workbench.start(data.get("seed"), data.get("harbor"))
            except Busy as error:
                self.send_json({"error": str(error)}, HTTPStatus.CONFLICT)
            except (ValueError, UnicodeError) as error:
                self.send_json({"error": str(error)}, HTTPStatus.BAD_REQUEST)
            else:
                self.send_json({"id": run_id}, HTTPStatus.ACCEPTED)

    with ThreadingHTTPServer(("127.0.0.1", port), Handler) as server:
        print(f"TaskFoundry is listening on http://127.0.0.1:{port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            return
