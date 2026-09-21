import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "skills" / "audit-orchestrator" / "scripts"))

from orchestrator import run_audit  # noqa: E402

REQUIRED_TOP_LEVEL_FIELDS = {"site", "audited_at", "summary", "findings"}
REQUIRED_FINDING_FIELDS = {"id", "title", "severity", "evidence", "suggested_action"}
REQUIRED_SUMMARY_FIELDS = {"total_findings", "critical", "high", "medium"}


def test_end_to_end_audit_produces_valid_schema(good_site_url, good_site_client):
    # Inject captured fixture bytes so pipeline checks never use public DNS.
    result = run_audit(good_site_url, max_pages=10, render=False, run_cloaking_check=False, _client=good_site_client)
    data = result.to_dict()

    assert REQUIRED_TOP_LEVEL_FIELDS.issubset(data.keys())
    assert REQUIRED_SUMMARY_FIELDS.issubset(data["summary"].keys())
    assert data["summary"]["total_findings"] == len(data["findings"])

    for finding in data["findings"]:
        assert REQUIRED_FINDING_FIELDS.issubset(finding.keys())
        assert finding["severity"] in {"critical", "high", "medium", "low", "info"}
        assert 0.0 <= finding["confidence"] <= 1.0
        assert finding["suggested_action"]["summary"]
        assert finding["suggested_action"]["verification"]

    # JSON-serializable end to end (what actually gets written to disk).
    json.dumps(data)


def test_end_to_end_detects_aligned_price_contradiction(good_site_url, good_site_client):
    # Both passages name the same plan, region, year, currency and billing unit.
    for page, price in (("/index.html", 19), ("/pricing.html", 29)):
        good_site_client.resources[page] += (
            f"<p>Acme Cloud Starter plan costs USD {price} per month for US customers during 2026.</p>"
        )
    result = run_audit(good_site_url, max_pages=10, render=False, run_cloaking_check=False, _client=good_site_client)
    data = result.to_dict()
    freshness_findings = [f for f in data["findings"] if f["category"] == "freshness_corroboration"]
    assert any(f["check_id"].startswith("freshness.plan-price") for f in freshness_findings), (
        f"Expected the explicitly aligned price contradiction to be detected. Got: {freshness_findings}"
    )


def test_end_to_end_answerability_simulation_runs(good_site_url, good_site_client):
    result = run_audit(good_site_url, max_pages=10, render=False, run_cloaking_check=False, _client=good_site_client)
    data = result.to_dict()
    assert len(data["simulations"]["answerability"]) > 0
    # The fixture site clearly states pricing, so at least one question should succeed.
    results = {r["result"] for r in data["simulations"]["answerability"]}
    assert "success" in results


def test_end_to_end_trust_integrity_flags_hidden_instructions(hidden_site_url, hidden_site_client):
    result = run_audit(hidden_site_url, max_pages=5, render=False, run_cloaking_check=False, _client=hidden_site_client)
    data = result.to_dict()
    trust_findings = [f for f in data["findings"] if f["category"] == "ai_trust_integrity"]
    assert len(trust_findings) >= 1
    assert any("hidden" in f["title"].lower() for f in trust_findings)


def test_weak_site_surfaces_multiple_distinct_problem_categories(weak_site_url, weak_site_client):
    """Exercise supported hidden-directive and missing-answer checks together."""
    result = run_audit(weak_site_url, max_pages=15, render=False, run_cloaking_check=False, _client=weak_site_client)
    data = result.to_dict()
    categories_found = {f["category"] for f in data["findings"]}
    assert {"ai_trust_integrity", "answerability"} <= categories_found
    assert isinstance(data["overall_score"], int)  # Partial evidence still yields an explicitly provisional aggregate score.
    assert "priority_order" in data
    assert len(data["priority_order"]) == len(data["findings"])


def test_html_report_renders_without_error(good_site_url, good_site_client):
    sys.path.insert(0, str(REPO_ROOT / "skills" / "audit-orchestrator" / "scripts"))
    from html_report import render_html_report  # noqa: E402
    result = run_audit(good_site_url, max_pages=10, render=False, run_cloaking_check=False, _client=good_site_client)
    html = render_html_report(result.to_dict())
    assert "<html" in html
    assert result.site in html
    assert isinstance(result.overall_score(), int)
    assert str(result.overall_score()) in html
    assert "None" not in html


def test_no_crash_and_reasonable_runtime(good_site_url, good_site_client):
    result = run_audit(good_site_url, max_pages=10, render=False, run_cloaking_check=False, _client=good_site_client)
    data = result.to_dict()
    assert data["audit_metadata"]["duration_seconds"] < 30  # in-memory fixture capture
    assert data["coverage"]["pages_analyzed"] == 5
    assert all(run["status"] == "completed" for run in data["provenance"]["skill_runs"])
    assert isinstance(data["overall_score"], int)
