"""Real local API + isolated worker, lifecycle persistence and inert artifact exports."""
import json
from http.server import ThreadingHTTPServer
import threading
import time
import urllib.request
import urllib.error
import pytest
from shared.web_api import AuditHandler
from shared.run_store import RunStore, TERMINAL, atomic_json
from shared.reporting import validate_report


@pytest.fixture
def api(tmp_path):
    store = RunStore(tmp_path/"runs")
    handler = type("TestHandler", (AuditHandler,), {"store":store})
    server = ThreadingHTTPServer(("127.0.0.1",0), handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    origin = f"http://127.0.0.1:{server.server_port}"
    def request(path, payload=None, headers=None):
        req = urllib.request.Request(origin+path, data=json.dumps(payload).encode() if payload is not None else None,
            headers={"Content-Type":"application/json", **(headers or {})})
        try:
            with urllib.request.urlopen(req,timeout=30) as response:
                body=response.read()
                return response.status, json.loads(body) if "json" in response.headers.get("Content-Type", "") else body.decode()
        except urllib.error.HTTPError as response:
            return response.code, json.loads(response.read())
    yield store, request
    store.shutdown();server.shutdown();server.server_close()


def test_api_worker_persists_partial_blocked_destination_and_exports(api):
    store, request = api
    status, run = request("/api/audits", {"url":"https://127.0.0.1/", "render":False,"max_seconds":15})
    assert status == 202
    deadline = time.monotonic()+20
    while time.monotonic()<deadline:
        status, final = request("/api/audits/"+run["id"])
        assert status == 200, final
        if final["status"] in TERMINAL: break
        time.sleep(.1)
    assert final["status"] == "partial"
    validate_report(final["report"])
    assert final["report"]["coverage"]["pages_captured"] == 0
    assert store.get(run["id"])["status"] == "partial"
    status, report = request(f"/api/audits/{run['id']}/export?format=json")
    assert status == 200 and report["site"] == "https://127.0.0.1/"
    status, html = request(f"/api/audits/{run['id']}/export?format=html")
    assert status == 200 and "BrandLens" in html
    assert request("/api/audits")[1]["runs"][0]["id"] == run["id"]


def test_api_rejects_foreign_origin_and_local_bypass(api):
    _, request = api
    assert request("/api/audits",{"url":"https://example.com"}, {"Origin":"https://hostile.example"})[0] == 400
    assert request("/api/audits",{"url":"https://example.com", "allow_private":True})[0] == 400
    assert request("/api/audits/not-a-run-id")[0] == 400


def test_queued_cancel_and_restart_recover_real_state(tmp_path):
    from composition import validate_request
    store = RunStore(tmp_path,start_workers=False)
    run=store.create(validate_request("https://example.com",render=False))
    store.cancel(run["id"])
    cancelled=store.get(run["id"])
    assert cancelled["status"] == "cancelled"
    validate_report(cancelled["report"])
    interrupted=store.create(validate_request("https://example.com",render=False))
    recovered=RunStore(tmp_path,start_workers=False)
    assert recovered.get(interrupted["id"])["status"] == "failed"
    assert recovered.get(run["id"])["status"] == "cancelled"


def test_fresh_fixture_runs_real_pipeline_without_public_network(api):
    _, request = api
    status, run = request('/api/demo/run', {'sample': 'demo', 'render': False})
    assert status == 202
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        status, final = request('/api/audits/' + run['id'])
        assert status == 200, final
        if final['status'] in TERMINAL:
            break
        time.sleep(.1)
    report = final['report']
    validate_report(report)
    assert report['provenance']['mode'] == 'fixture_replay'
    assert report['coverage']['pages_captured'] == 3
    assert len(report['provenance']['skill_runs']) == 6
    assert report['findings']
    assert report['local_simulations']
    assert request('/api/demo/run', {'sample': '../private'})[0] == 400
    assert request('/api/demo/run', {'sample': 'demo', 'url': 'http://localhost'})[0] == 400


def test_health_identifies_application(api):
    _, request = api
    assert request('/api/health') == (200, {'application': 'BrandLens', 'status': 'ready', 'version': '1.1.0'})
