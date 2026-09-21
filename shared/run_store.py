"""File-backed run lifecycle using the existing project's JSON persistence approach."""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import threading
import time
import uuid

from shared.artifacts import utc_now

ROOT = Path(__file__).resolve().parents[1]
TERMINAL = {"completed", "partial", "failed", "cancelled"}


def atomic_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    os.replace(temporary, path)


def read_json(path, fallback=None):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return fallback


class RunStore:
    def __init__(self, directory=None, *, start_workers=True):
        self.root = Path(directory or os.environ.get("BRANDLENS_DATA_DIR") or ROOT / "var/runs").resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.worker_slot = threading.Semaphore(1)
        self.start_workers = start_workers
        self.processes = {}
        # A server restart must not present an old running flag as real progress.
        for path in self.root.glob("*/run.json"):
            run = read_json(path)
            if run and run.get("status") not in TERMINAL:
                report = read_json(path.parent / "report.json")
                run.update(status="partial" if report else "failed", finished_at=utc_now(),
                    error="Server restarted before this run completed; retained captures can be exported.")
                if report:
                    report["audit_status"] = "partial"
                    report["limitations"].append(run["error"])
                    atomic_json(path.parent / "report.json", report)
                atomic_json(path, run)

    def directory(self, run_id):
        if not re.fullmatch(r"[a-f0-9]{32}", run_id):
            raise ValueError("Invalid audit ID")
        return self.root / run_id

    def get(self, run_id, include_report=True):
        directory = self.directory(run_id)
        run = read_json(directory / "run.json")
        if not run:
            raise KeyError("Audit was not found")
        run["progress"] = read_json(directory / "progress.json", run.get("progress", {}))
        if include_report and run["status"] in TERMINAL:
            run["report"] = read_json(directory / "report.json")
        return run

    def list(self):
        records = []
        for path in self.root.glob("*/run.json"):
            run = read_json(path)
            if run:
                records.append(run)
        return sorted(records, key=lambda r: r["created_at"], reverse=True)[:40]

    def create(self, config, *, fixture=None):
        if fixture is not None and fixture not in {"brandlens_demo", "site_good", "site_weak"}:
            raise ValueError("Unknown bundled fixture")
        with self.lock:
            if sum(r["status"] not in TERMINAL for r in self.list()) >= 5:
                raise ValueError("Five audits are already queued or running. Wait or cancel one.")
            run_id = uuid.uuid4().hex
            run = dict(id=run_id, status="queued", created_at=utc_now(), configuration=config,
                progress=dict(phase="queued", pages_captured=0, checks_completed=0, message="Waiting for audit worker"))
            if fixture:
                run["fixture"] = fixture
            atomic_json(self.directory(run_id) / "run.json", run)
        if self.start_workers:
            threading.Thread(target=self._work, args=(run_id,), daemon=True, name="brandlens-run-" + run_id[:6]).start()
        return run

    def cancel(self, run_id):
        with self.lock:
            run = self.get(run_id, False)
            if run["status"] in TERMINAL:
                return run
            (self.directory(run_id) / "cancel").touch()
            run["cancel_requested"] = True
            if run["status"] == "queued":
                run.update(status="cancelled", finished_at=utc_now())
                self._retain_partial(run_id, "cancelled", "Cancelled before collection began.")
            atomic_json(self.directory(run_id) / "run.json", run)
            return run

    def _retain_partial(self, run_id, status, reason):
        directory = self.directory(run_id)
        report = read_json(directory / "report.json")
        if report is None:
            from composition import compose, empty_snapshot
            run = self.get(run_id, False)
            report = compose(empty_snapshot(run["configuration"]["url"]), [], run["configuration"], [], time.monotonic(), status=status).to_dict()
        report["audit_status"] = status
        report["limitations"].append(reason)
        from shared.reporting import validate_report
        validate_report(report)
        atomic_json(directory / "report.json", report)

    @staticmethod
    def _stop_process(process):
        if process.poll() is not None:
            return
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], capture_output=True,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), timeout=10)
        else:
            import signal
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        process.wait(timeout=10)

    def _work(self, run_id):
        with self.worker_slot:
            directory = self.directory(run_id)
            with self.lock:
                run = self.get(run_id, False)
                if run["status"] == "cancelled":
                    return
                run.update(status="running", started_at=utc_now())
                atomic_json(directory / "run.json", run)
            process = None
            try:
                # Target content cannot read application credentials. Only process essentials pass through.
                allowed_env = {"PATH","HOME","SYSTEMROOT","WINDIR","TEMP","TMP","USERPROFILE","LOCALAPPDATA","PROGRAMFILES","PROGRAMFILES(X86)","BRANDLENS_BROWSER_PATH","PLAYWRIGHT_BROWSERS_PATH"}
                worker_env = {k:v for k,v in os.environ.items() if k.upper() in allowed_env}
                worker_env["PYTHONIOENCODING"] = "utf-8"
                flags = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {"start_new_session": True}
                with (directory / "worker.log").open("w", encoding="utf-8") as log:
                    process = subprocess.Popen([sys.executable, str(ROOT/"shared/audit_worker.py"), str(directory)],
                        cwd=ROOT, env=worker_env, stdin=subprocess.DEVNULL, stdout=log, stderr=log, **flags)
                    self.processes[run_id] = process
                    deadline = time.monotonic() + run["configuration"]["max_seconds"]
                    cancellation_deadline = None
                    while process.poll() is None:
                        if (directory / "cancel").exists():
                            cancellation_deadline = cancellation_deadline or time.monotonic() + 10
                        if time.monotonic() >= deadline or (cancellation_deadline and time.monotonic() >= cancellation_deadline):
                            self._stop_process(process)
                            break
                        time.sleep(.2)
                report = read_json(directory / "report.json")
                cancelled = (directory / "cancel").exists()
                if cancelled:
                    self._retain_partial(run_id, "cancelled", "Cancelled by the user; completed captures and checks are retained.")
                    status = "cancelled"
                elif process.returncode != 0:
                    self._retain_partial(run_id, "partial", "Worker stopped or reached its hard deadline; only validated checkpoints are retained.")
                    status = "partial"
                elif report:
                    status = report["audit_status"]
                else:
                    self._retain_partial(run_id, "failed", "Worker exited without a final report.")
                    status = "failed"
                run.update(status=status, finished_at=utc_now())
            except Exception as exc:
                if process:
                    self._stop_process(process)
                run.update(status="failed", finished_at=utc_now(), error="Audit worker failed: " + type(exc).__name__)
                try:
                    self._retain_partial(run_id, "failed", run["error"])
                except Exception:
                    pass
            finally:
                self.processes.pop(run_id, None)
                atomic_json(directory / "run.json", run)

    def shutdown(self):
        for run_id, process in list(self.processes.items()):
            (self.directory(run_id) / "cancel").touch()
        for process in list(self.processes.values()):
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self._stop_process(process)
