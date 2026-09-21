"""Single entrypoint implementation: schedule, compose, validate, preserve partial work."""
from __future__ import annotations

import importlib.metadata
import importlib.util
import json
import platform
import sys
import time
import uuid
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from shared.artifacts import capture_snapshot, add_artifact, utc_now
from shared.budget import AuditBudget, BudgetExceeded
from shared.capabilities import capabilities
from shared.analysis_support import value
from shared.reporting import (StructuredAuditResult, normalize_findings, score_checks,
    relationships, legacy_views, validate_report, CATEGORY_ALIASES)

SPECIALISTS = (
    ("ai-discoverability-audit", "ai_discoverability"),
    ("freshness-corroboration", "freshness_corroboration"),
    ("answerability-simulation", "answerability"),
    ("engagement-audit", "engagement"),
    ("ai-trust-integrity", "ai_trust_integrity"),
)


def load_skill(skill, filename="analysis.py"):
    scripts = ROOT / "skills" / skill / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    alias = "brandlens_" + skill.replace("-", "_") + "_" + filename.replace(".", "_")
    if alias in sys.modules:
        return sys.modules[alias]
    spec = importlib.util.spec_from_file_location(alias, scripts / filename)
    module = importlib.util.module_from_spec(spec)
    sys.modules[alias] = module
    try:
        spec.loader.exec_module(module)
    except Exception:
        sys.modules.pop(alias, None)
        raise
    return module


def validate_request(url, max_pages=25, render=True, max_seconds=180, max_depth=3, site_type="auto"):
    from shared.network_policy import normalize_url
    url = normalize_url(str(url).strip())
    parsed = urlsplit(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Enter a public HTTP(S) URL without embedded credentials.")
    for value, name, lower, upper in ((max_pages,"max_pages",1,100), (max_seconds,"max_seconds",15,240), (max_depth,"max_depth",0,5)):
        if isinstance(value, bool) or not isinstance(value, int) or not lower <= value <= upper:
            raise ValueError(f"{name} must be an integer between {lower} and {upper}.")
    if not isinstance(render, bool):
        raise ValueError("render must be true or false.")
    if site_type not in ("auto", "saas", "ecommerce", "university", "services", "publishing", "nonprofit", "generic"):
        raise ValueError("Unsupported site type.")
    return dict(url=url, max_pages=max_pages, render=render, max_seconds=max_seconds, max_depth=max_depth, site_type=site_type)


def _versions():
    result = {"python": platform.python_version(), "platform": platform.platform(), "engine": "BrandLens 1.1.0"}
    for package in ("beautifulsoup4", "lxml", "requests", "jsonschema", "playwright"):
        try:
            result[package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            result[package] = "not installed"
    return result


def empty_snapshot(url):
    return dict(base_url=url, pages=[], pages_crawled=0, skipped_by_robots=[], fetch_errors=[],
        coverage={}, limitations=[], capture_id="capture-" + uuid.uuid4().hex, captured_at=utc_now())


def compose(snapshot, outputs, config, skill_runs, started, *, status="completed", additional_limits=None):
    artifacts = capture_snapshot(snapshot)
    checks, findings, intents, journeys, recommendations, fixes, claims = [], [], [], [], [], [], []
    limits = list(snapshot.get("limitations", [])) + list(additional_limits or [])
    site_type = dict(value="generic", inferred=True, reasons=["No classified content observed"], override=config["site_type"])
    for output in outputs:
        findings.extend(output.get("findings", []))
        checks.extend(output.get("checks", []))
        intents.extend(output.get("intents", []))
        journeys.extend(output.get("journeys", []))
        claims.extend(output.get("claims", []))
        recommendations.extend(output.get("recommendations", []))
        fixes.extend(output.get("fixes", output.get("local_simulations", [])))
        limits.extend(output.get("limitations", []))
        if output.get("metadata", {}).get("site_type"):
            site_type = output["metadata"]["site_type"]
    for check in checks:
        check["category"] = CATEGORY_ALIASES.get(check["category"], check["category"])
        check.setdefault("weight", 1)
        check.setdefault("evidence_refs", [])
    completed_skills = {s["skill"] for s in skill_runs if s["status"] == "completed"}
    for skill, category in SPECIALISTS:
        if skill not in completed_skills:
            checks.append(dict(id="not-tested-" + skill, category=category, status="not_tested", weight=1,
                evidence_refs=[], rationale="Specialist did not complete; this is not a verified site defect."))
    findings = normalize_findings(findings, artifacts)
    pages = snapshot.get("pages", [])
    observed = [p for p in pages if 200 <= p.status_code < 400 and p.visible_text_raw and getattr(p, 'extraction_status', 'observed') == 'observed']
    rendered = [p for p in pages if p.rendering_available]
    if not observed and status == "completed":
        status = "partial"
    # Optional external capabilities never masquerade as completed checks.
    limits += ["Results apply to captured public pages and the named retrieval profiles; missing observations are not verified defects.",
        "External corroboration and actual AI-provider citations were not assessed; no search or model adapter was invoked.",
        "Visitor tasks are bounded read-only simulations, not user analytics or accessibility certification.",
        "Evidence hashes identify captured bytes, not the truth of a website's claims."]
    scores = score_checks(checks)
    total_weight = sum(s["applicable_weight"] for s in scores.values())
    completed_weight = sum(s["completed_weight"] for s in scores.values())
    coverage = dict(snapshot.get("coverage", {}))
    coverage.update(pages_captured=len(pages), pages_analyzed=len(observed), pages_rendered=len(rendered),
        page_budget=config["max_pages"], checks_completed=sum(c["status"] in ("pass", "fail") for c in checks),
        checks_total=len(checks), completed_weight=completed_weight, applicable_weight=total_weight,
        ratio=round(completed_weight/total_weight, 4) if total_weight else 0,
        blocked_urls=snapshot.get("skipped_by_robots", []), fetch_errors=snapshot.get("fetch_errors", []),
        interpretation="Coverage is of planned checks and bounded crawl scope, not a fraction of the entire website.")
    robots = snapshot.get("robots")
    coverage["robots_policy"] = {key: value(robots, key) for key in ("robots_url", "status", "status_code", "error")} if robots else {"status":"not_tested"}
    data = dict(site=config["url"], audited_at=snapshot.get("captured_at") or utc_now(),
        schema_version="1.0.0", audit_status=status,
        summary=dict(total_findings=len(findings), **{s:sum(f["severity"]==s for f in findings) for s in ("critical","high","medium","low")}),
        findings=findings, checks=checks, scores=scores, coverage=coverage, intents=intents, journeys=journeys,
        claims=claims, recommendations=recommendations, local_simulations=fixes, artifacts=artifacts,
        site_type=site_type, limitations=list(dict.fromkeys(str(x) for x in limits)),
        provenance=dict(configuration=config, versions=_versions(), capabilities=capabilities(),
            capture_ids=sorted({p.capture_id for p in pages if getattr(p, "capture_id", "")}),
            skill_runs=skill_runs, timings=dict(duration_seconds=round(time.monotonic()-started,3)),
            mode=snapshot.get("mode", "live"), scoring_version="bl-checks-1", models_used=[],
            replay_policy="Stored artifacts only; opening this report does not re-fetch the target."),
        audit_metadata=dict(pages_crawled=len(pages), pages_analyzed=len(observed), pages_rendered=len(rendered),
            duration_seconds=round(time.monotonic()-started,3), skipped_by_robots_count=len(snapshot.get("skipped_by_robots",[])),
            fetch_errors_count=len(snapshot.get("fetch_errors",[]))))
    data["relationships"] = relationships(data)
    data = legacy_views(data)
    validate_report(data)
    return StructuredAuditResult(data)


def analyze_snapshot(snapshot, config, *, budget=None, progress=None, checkpoint=None, started=None, crawl_run=None):
    """Replay/fixture composition entry used by the same orchestrator; it never fetches."""
    started = started or time.monotonic()
    budget = budget or AuditBudget(config["max_seconds"])
    capture_snapshot(snapshot)
    outputs, runs, limits = [], [crawl_run] if crawl_run else [], []
    context = {"site_type": config["site_type"], "configuration": config, "budget": budget}
    result = compose(snapshot, outputs, config, runs, started, status="partial")
    if checkpoint:
        checkpoint(result.to_dict())
    for skill, category in SPECIALISTS:
        begin = time.monotonic()
        try:
            budget.check()
            if progress:
                progress(dict(phase=skill, pages_captured=len(snapshot.get("pages", [])),
                    checks_completed=sum(len(o.get("checks", [])) for o in outputs), message="Running " + skill))
            output = load_skill(skill).run(snapshot, context)
            if not isinstance(output, dict):
                raise ValueError("Specialist must return a structured object")
            # Validate the composed candidate before retaining any specialist output.
            run = dict(skill=skill, status="completed", duration_seconds=round(time.monotonic()-begin,3))
            candidate = compose(snapshot, outputs+[output], config, runs+[run], started, status="partial", additional_limits=limits)
            outputs.append(output)
            runs.append(run)
            result = candidate
            if output.get("intents"):
                context["intents"] = output["intents"]
            if output.get("claims"):
                context["claims"] = output["claims"]
            if checkpoint:
                checkpoint(result.to_dict())
        except BudgetExceeded as exc:
            limits.append(str(exc))
            break
        except Exception as exc:
            # Deterministic findings from already validated skills survive a failure.
            runs.append(dict(skill=skill, status="failed", duration_seconds=round(time.monotonic()-begin,3), error=type(exc).__name__))
            limits.append(f"{skill} unavailable: {type(exc).__name__}: {str(exc)[:180]}")
    status = "cancelled" if budget.stop_reason == "cancelled" else "completed"
    if status != "cancelled" and (budget.stop_reason or any(r["status"] != "completed" for r in runs) or len(outputs)<len(SPECIALISTS)
            or snapshot.get("fetch_errors") or snapshot.get("skipped_by_robots") or snapshot.get("coverage", {}).get("truncated")
            or snapshot.get("coverage", {}).get("remaining_frontier") or snapshot.get("coverage", {}).get("stop_reason")):
        status = "partial"
    result = compose(snapshot, outputs, config, runs, started, status=status, additional_limits=limits)
    if checkpoint:
        checkpoint(result.to_dict())
    if progress:
        progress(dict(phase="report", pages_captured=result.data["coverage"]["pages_captured"],
            checks_completed=result.data["coverage"]["checks_completed"], message="Validated " + status + " report"))
    return result


def run_audit(url, max_pages=25, render=True, run_cloaking_check=False, *, max_seconds=180, max_depth=3,
              site_type="auto", cancel_event=None, progress=None, checkpoint=None, _client=None):
    config = validate_request(url,max_pages,render,max_seconds,max_depth,site_type)
    started = time.monotonic()
    budget = AuditBudget(max_seconds, cancel_event=cancel_event)
    snapshot = empty_snapshot(config["url"])
    if checkpoint:
        checkpoint(compose(snapshot, [], config, [], started, status="partial").to_dict())
    try:
        snapshot = load_skill("crawl-render-audit", "crawler.py").crawl(config["url"], max_pages=max_pages,
            budget=budget, cancel_event=cancel_event, progress=progress, render=render, max_depth=max_depth, client=_client)
        crawl_run = dict(skill="crawl-render-audit", status="completed", duration_seconds=round(time.monotonic()-started,3))
    except Exception as exc:
        snapshot["limitations"].append("Capture constrained: " + str(exc)[:240])
        crawl_run = dict(skill="crawl-render-audit", status="failed", error=type(exc).__name__, duration_seconds=round(time.monotonic()-started,3))
    if run_cloaking_check:
        snapshot.setdefault("limitations", []).append("Legacy user-agent comparison was requested but not run: repeat responses cannot establish intentional cloaking.")
    return analyze_snapshot(snapshot, config, budget=budget, progress=progress, checkpoint=checkpoint, started=started, crawl_run=crawl_run)


def write_reports(result, output_path):
    Path(output_path).write_text(json.dumps(result.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
