"""Cross-skill report invariants; tampering and partial coverage are meaningful failures."""
import copy
import json
from pathlib import Path
import sys
import threading
import time
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"skills/audit-orchestrator/scripts"))
from composition import run_audit, validate_request, compose, empty_snapshot, analyze_snapshot
from shared.budget import AuditBudget
from shared.reporting import validate_report, score_checks
from shared.artifacts import capture_snapshot
from fixture_client import FixtureClient


@pytest.fixture
def report():
    return run_audit("https://fixture.test/index.html", render=False, site_type="saas",
        _client=FixtureClient.from_directory(ROOT/"tests/fixtures/brandlens_demo")).to_dict()


def test_real_composition_all_skills_and_counts(report):
    validate_report(report)
    assert len(report["provenance"]["skill_runs"]) == 6
    assert all(s["status"] == "completed" for s in report["provenance"]["skill_runs"])
    assert report["summary"]["total_findings"] == len(report["findings"]) > 0
    assert all(f["evidence_refs"] for f in report["findings"])
    assert {i["key"] for i in report["intents"]} == {"pricing", "integrations", "contact"}


@pytest.mark.parametrize("mutation", ["counts", "reference", "hash", "enum", "quote", "offset", "check", "fact_support"])
def test_report_rejects_tampering(report, mutation):
    modified = copy.deepcopy(report)
    if mutation == "counts": modified["summary"]["high"] += 1
    if mutation == "reference": modified["findings"][0]["evidence_refs"] = ["missing"]
    if mutation == "hash": next(iter(modified["artifacts"].values()))["content"] += "changed"
    if mutation == "enum": modified["findings"][0]["severity"] = "urgent"
    intent = next(i for i in modified["intents"] if i["status"] == "supported")
    if mutation == "quote": intent["evidence"][0]["quote"] = "Invented source answer"
    if mutation == "offset": intent["evidence"][0]["start"] += 1
    if mutation == "check": modified["findings"][0]["check_id"] = "missing"
    if mutation == "fact_support": intent["evidence"][0]["supports"] = ["invented fact"]
    with pytest.raises(Exception): validate_report(modified)


def test_blocked_check_retains_score_denominator():
    checks = [dict(id="p",category="answerability",status="pass",weight=1), dict(id="b",category="answerability",status="blocked",weight=1)]
    score = score_checks(checks)["answerability"]
    assert score["value"] == 50 and score["coverage"] == .5 and score["status"] == "provisional"
    checks.append(dict(id="u",category="answerability",status="unknown",weight=1))
    assert score_checks(checks)["answerability"]["value"] == 33
    assert score_checks(checks)["answerability"]["status"] == "provisional"


def test_cancelled_run_keeps_valid_partial_report():
    event = threading.Event(); event.set()
    data = run_audit("https://fixture.test/index.html", render=False, cancel_event=event,
        _client=FixtureClient.from_directory(ROOT/"tests/fixtures/brandlens_demo")).to_dict()
    assert data["audit_status"] == "cancelled"
    assert data["overall_score"] is None
    validate_report(data)


def test_no_capture_is_never_a_perfect_audit():
    data = run_audit("https://fixture.test/", render=False, _client=FixtureClient({"/robots.txt":(503,"unavailable","text/plain")})).to_dict()
    assert data["audit_status"] == "partial" and data["overall_score"] is None
    assert not data["findings"]
    assert data["coverage"]["pages_analyzed"] == 0


def test_one_specialist_failure_preserves_prior_findings(monkeypatch):
    import composition
    original = composition.load_skill
    def fail_one(skill, filename="analysis.py"):
        if skill == "ai-trust-integrity": raise RuntimeError("Fixture failure")
        return original(skill, filename)
    monkeypatch.setattr(composition, "load_skill", fail_one)
    data = run_audit("https://fixture.test/index.html",render=False,site_type="saas",
        _client=FixtureClient.from_directory(ROOT/"tests/fixtures/brandlens_demo")).to_dict()
    assert data["audit_status"] == "partial" and data["findings"]
    assert any(s["status"] == "failed" for s in data["provenance"]["skill_runs"])
    validate_report(data)


def test_replay_validation_performs_no_fetch(report, monkeypatch):
    import socket
    monkeypatch.setattr(socket, "create_connection", lambda *a, **k: pytest.fail("Replay attempted network"))
    validate_report(report)
    from html_report import render_html_report
    exported = render_html_report(report)
    assert "BrandLens" in exported and "Local simulation" in exported
    assert "<script>" not in exported


@pytest.mark.parametrize("kwargs", [{"max_pages":0},{"max_pages":True},{"max_seconds":300},{"render":"true"},{"site_type":"other"},{"max_depth":8}])
def test_request_rejects_unsafe_budget_types(kwargs):
    with pytest.raises(ValueError): validate_request("https://example.com", **kwargs)


def test_robots_diagnostic_and_unknown_survive_all_report_views():
    report = run_audit('https://fixture.test/',render=False,
        _client=FixtureClient({'/robots.txt':(503,'temporarily unavailable','text/plain')})).to_dict()
    assert report['coverage']['robots_policy']['status_code']==503
    assert report['coverage']['robots_policy']['status']=='unknown'
    assert report['coverage']['pages_captured']==0
    assert not report['findings']
    for group in report['simulations'].values():
        assert group
        assert all(item['result'] in {'blocked','unknown','not_tested'} for item in group)
    validate_report(report)
