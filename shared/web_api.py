"""Local BrandLens API, retaining the static site's routes and server boundary."""
from __future__ import annotations

import json
import logging
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sys
from urllib.parse import urlparse, parse_qs

ROOT = Path(__file__).resolve().parents[1]
WEBSITE = ROOT / "website"
sys.path.insert(0, str(ROOT / "skills/audit-orchestrator/scripts"))
from orchestrator import validate_request
from shared.capabilities import capabilities
from shared.run_store import RunStore, read_json, TERMINAL
from shared.reporting import validate_report


class AuditHandler(SimpleHTTPRequestHandler):
    store = None

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WEBSITE), **kwargs)

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        super().end_headers()

    def _local_origin(self):
        expected = f"127.0.0.1:{self.server.server_port}"
        aliases = {expected, f"localhost:{self.server.server_port}"}
        if self.headers.get("Host", "") not in aliases:
            raise ValueError("This server accepts local BrandLens requests only.")
        origin = self.headers.get("Origin")
        if origin and origin not in {"http://" + host for host in aliases}:
            raise ValueError("Cross-origin audit requests are not accepted.")

    def do_OPTIONS(self):
        self._json({"error": "Cross-origin requests are not supported."}, 403)

    def _payload(self):
        self._local_origin()
        if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
            raise ValueError("Use Content-Type: application/json.")
        size = int(self.headers.get("Content-Length", "0"))
        if not 0 <= size <= 16384:
            raise ValueError("Request exceeds the 16 KiB limit.")
        self.connection.settimeout(5)
        payload = json.loads(self.rfile.read(size) or b"{}")
        if not isinstance(payload, dict):
            raise ValueError("Expected a JSON object.")
        return payload

    @staticmethod
    def _configuration(payload):
        allowed = {"url", "max_pages", "render", "max_seconds", "max_depth", "site_type"}
        unknown = set(payload) - allowed
        if unknown:
            raise ValueError("Unknown configuration: " + ", ".join(sorted(unknown)))
        return validate_request(**payload)

    def do_POST(self):
        try:
            payload = self._payload()
            parts = urlparse(self.path).path.strip("/").split("/")
            if parts == ["api", "audits"]:
                run = self.store.create(self._configuration(payload))
                self._json(run, 202)
            elif parts == ["api", "demo", "run"]:
                if set(payload) - {"sample", "render"}:
                    raise ValueError("Only sample and render are accepted for fixture runs.")
                sample = payload.get("sample", "demo")
                fixtures = {"demo": "brandlens_demo", "good": "site_good", "weak": "site_weak"}
                if sample not in fixtures:
                    raise ValueError("Choose demo, good, or weak.")
                config = validate_request("https://fixture.test/index.html", max_pages=10,
                    render=payload.get("render", True), max_seconds=60,
                    site_type="saas" if sample == "demo" else "auto")
                self._json(self.store.create(config, fixture=fixtures[sample]), 202)
            elif parts == ["api", "audit"]:
                # The original synchronous endpoint is retained and uses the same worker.
                import time
                run = self.store.create(self._configuration(payload))
                while run["status"] not in TERMINAL:
                    time.sleep(.25)
                    run = self.store.get(run["id"])
                self._json(run.get("report") or {"error": run.get("error", "Audit failed")}, 200 if run.get("report") else 502)
            elif len(parts) == 4 and parts[:2] == ["api", "audits"] and parts[3] == "cancel":
                self._json(self.store.cancel(parts[2]), 202)
            else:
                self._json({"error": "Unknown API route."}, 404)
        except KeyError as exc:
            self._json({"error": str(exc)}, 404)
        except (ValueError, TypeError, json.JSONDecodeError) as exc:
            self._json({"error": str(exc)}, 400)
        except (BrokenPipeError, ConnectionResetError):
            pass  # Audit worker continues after a browser disconnects.
        except Exception:
            logging.exception("Local API failed")
            self._json({"error": "The audit request failed. Review local server logs."}, 500)

    def do_GET(self):
        parsed = urlparse(self.path)
        if not parsed.path.startswith("/api/"):
            return super().do_GET()
        try:
            self._local_origin()
            parts = parsed.path.strip("/").split("/")
            if parts == ["api", "capabilities"]:
                return self._json(capabilities())
            if parts == ["api", "health"]:
                return self._json({"application": "BrandLens", "status": "ready", "version": "1.1.0"})
            if parts == ["api", "demo"]:
                sample = parse_qs(parsed.query).get("sample", ["demo"])[0]
                filename = {"good":"sample-audit-good.json", "weak":"sample-audit-weak.json", "demo":"brandlens-demo.json"}.get(sample)
                if not filename:
                    raise ValueError("Unknown fixture sample.")
                data = read_json(ROOT / "examples" / filename)
                if not data:
                    return self._json({"error": "Fixture replay is not generated yet. Run python scripts/demo_audit.py."}, 503)
                validate_report(data)
                return self._json(data)
            if parts == ["api", "audits"]:
                return self._json({"runs": self.store.list()})
            if len(parts) >= 3 and parts[:2] == ["api", "audits"]:
                run = self.store.get(parts[2], include_report=len(parts)==3)
                if len(parts) == 3:
                    return self._json(run)
                report = read_json(self.store.directory(parts[2]) / "report.json")
                if not report:
                    return self._json({"error": "No validated checkpoint is available yet."}, 409)
                validate_report(report)
                if len(parts) == 4 and parts[3] == "report":
                    return self._json(report)
                if len(parts) == 4 and parts[3] == "export":
                    output = parse_qs(parsed.query).get("format", ["json"])[0]
                    if output == "html":
                        from html_report import render_html_report
                        return self._send(render_html_report(report).encode("utf-8"), "text/html; charset=utf-8", filename="brandlens-report.html")
                    if output != "json":
                        raise ValueError("Export format must be json or html.")
                    return self._json(report, filename="brandlens-report.json")
                if len(parts) == 5 and parts[3] == "artifacts":
                    artifact = report["artifacts"].get(parts[4])
                    if not artifact:
                        raise KeyError("Evidence artifact not found")
                    # Captured target HTML is always returned as JSON data, never executable HTML.
                    return self._json(artifact)
            self._json({"error": "Unknown API route."}, 404)
        except KeyError as exc:
            self._json({"error": str(exc)}, 404)
        except ValueError as exc:
            self._json({"error": str(exc)}, 400)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _json(self, payload, status=200, filename=None):
        self._send(json.dumps(payload, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8", status, filename)

    def _send(self, body, content_type, status=200, filename=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        logging.info("%s - %s", self.address_string(), fmt % args)


def main():
    import argparse
    import threading
    import webbrowser
    parser = argparse.ArgumentParser(description="Run the local BrandLens website and audit worker.")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--open", action="store_true", help="Open the website in your default browser")
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error("Choose a port between 1024 and 65535.")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    AuditHandler.store = RunStore()
    try:
        server = ThreadingHTTPServer(("127.0.0.1", args.port), AuditHandler)
    except OSError as exc:
        parser.exit(1, f"Cannot start on port {args.port}: {exc}. Try --port 8766.\n")
    server.daemon_threads = True
    url = f"http://127.0.0.1:{args.port}"
    logging.info("BrandLens running at %s (Ctrl+C stops the server)", url)
    if args.open:
        threading.Timer(.5, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        AuditHandler.store.shutdown()
        server.server_close()
