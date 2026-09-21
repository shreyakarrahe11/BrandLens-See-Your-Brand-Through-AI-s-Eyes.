"""Final schema validation, conservative scoring, relationship composition and adapters."""
from __future__ import annotations

from copy import deepcopy
from pathlib import Path
import hashlib
import json

from shared.artifacts import verify_artifacts, validate_quote

ROOT = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT / "skills/audit-orchestrator/references/output-schema.json"
DIMENSIONS = {"discoverability": "ai_discoverability", "answerability": "answerability",
    "engagement": "engagement", "freshness": "freshness_corroboration", "trust_integrity": "ai_trust_integrity"}
CATEGORY_ALIASES = {"ai-discoverability-audit": "ai_discoverability", "discoverability": "ai_discoverability",
    "answerability_simulation": "answerability", "answerability-simulation": "answerability",
    "engagement_audit": "engagement", "engagement-audit": "engagement",
    "freshness": "freshness_corroboration", "freshness-corroboration": "freshness_corroboration",
    "integrity": "ai_trust_integrity", "trust_integrity": "ai_trust_integrity", "ai-trust-integrity": "ai_trust_integrity"}
SEVERITIES = ("critical", "high", "medium", "low")
STATUSES = ("pass", "fail", "unknown", "blocked", "not_applicable", "not_tested")


class StructuredAuditResult:
    def __init__(self, data):
        self.data = data
        self.site = data["site"]
        self.audit_metadata = data["audit_metadata"]

    def to_dict(self):
        return deepcopy(self.data)

    def overall_score(self):
        return self.data["overall_score"]


def stable_id(prefix, *values):
    return prefix + "-" + hashlib.sha256(json.dumps(values, sort_keys=True, default=str).encode()).hexdigest()[:16]


def normalize_findings(findings, artifacts):
    merged = {}
    for original in findings:
        f = deepcopy(original.to_dict() if hasattr(original, "to_dict") else original)
        if f.get("severity") == "info":
            continue  # proactive ideas are not defects
        f["category"] = CATEGORY_ALIASES.get(f.get("category"), f.get("category", "ai_discoverability"))
        f.setdefault("check_id", f.get("id", ""))
        f.setdefault("confidence_rationale", "Review the captured source and the check's stated limitations.")
        if isinstance(f.get("confidence"), (float, int)):
            f["confidence"] = "high" if f["confidence"] >= .9 else "medium" if f["confidence"] >= .65 else "low"
        f.setdefault("confidence", "medium")
        f.setdefault("evidence_refs", [])
        f.setdefault("affected_pages", [])
        f.setdefault("affected_intents", f.get("intent_ids", []))
        f.setdefault("mechanism", f.get("impact") or f.get("evidence", ""))
        f.setdefault("root_cause_group", stable_id("cause", f["check_id"], sorted(f["affected_pages"])))
        f.setdefault("effort", "medium")
        f.setdefault("verification", (f.get("suggested_action") or {}).get("verification", "Re-run the same check against a new capture."))
        f.setdefault("coverage_limits", [])
        f.setdefault("counterevidence", [])
        f.setdefault("steps", ["Read stored observations", "Apply the declared check", "Record the supporting source"])
        action = f.setdefault("suggested_action", {})
        action.setdefault("priority", f["severity"])
        action.setdefault("verification", f["verification"])
        f["impact"] = f["mechanism"]
        key = (f["check_id"], f["title"], tuple(sorted(f["affected_pages"])))
        if key in merged:
            merged[key]["evidence_refs"] = sorted(set(merged[key]["evidence_refs"] + f["evidence_refs"]))
            merged[key]["affected_intents"] = sorted(set(merged[key]["affected_intents"] + f["affected_intents"]))
        else:
            merged[key] = f
    return list(merged.values())


def score_checks(checks):
    """Unknown/blocked/not-tested retain denominator weight. Each declared check counts once."""
    scores = {}
    for dimension, category in DIMENSIONS.items():
        selected = [c for c in checks if CATEGORY_ALIASES.get(c["category"], c["category"]) == category]
        groups = {}
        for c in selected:
            # A verified shared cause may group failures; hypotheses must not erase checks.
            key = c.get("verified_root_cause") or c["id"]
            groups.setdefault(key, []).append(c)
        contributions = []
        applicable = completed = passed = 0.0
        counts = {s: 0 for s in STATUSES}
        for group_id, cs in groups.items():
            status = next((s for s in ("fail", "blocked", "unknown", "not_tested", "pass", "not_applicable") if any(c["status"] == s for c in cs)), "unknown")
            weight = max(float(c.get("weight", 1)) for c in cs)
            counts[status] += 1
            if status != "not_applicable":
                applicable += weight
            if status in ("pass", "fail"):
                completed += weight
            if status == "pass":
                passed += weight
            contributions.append(dict(group_id=group_id, check_ids=[c["id"] for c in cs], status=status,
                weight=weight, applicable_weight=weight if status != "not_applicable" else 0,
                completed_weight=weight if status in ("pass", "fail") else 0,
                passed_weight=weight if status == "pass" else 0,
                rationale=[c.get("rationale", "No rationale recorded.") for c in cs],
                evidence_refs=sorted({ref for c in cs for ref in c.get("evidence_refs", [])})))
        coverage = completed / applicable if applicable else 0
        value = round(100 * passed / applicable) if completed > 0 and applicable > 0 else None
        scores[dimension] = dict(value=value, status="unavailable" if value is None else "provisional" if coverage < 1 else "assessed",
            coverage=coverage, passed_weight=passed, completed_weight=completed, applicable_weight=applicable, counts=counts,
            contributions=contributions, formula="round(100 * passed_weight / applicable_weight); unavailable only when no applicable check completed",
            interpretation="Heuristic check summary; not a citation, conversion or calibrated probability estimate.",
            method="bl-checks-1: passing weight / all applicable weight; unknown and blocked retain weight")
    return scores


def prioritize(findings):
    severity = {"critical": 4, "high": 3, "medium": 2, "low": 1}
    strength = {"high": 3, "medium": 2, "low": 1}
    effort = {"low": 1, "small": 1, "medium": 2, "high": 3, "large": 3, "owner_input": 4}
    def key(f):
        return (-severity.get(f["severity"], 0), -len(set(f.get("affected_intents", []))),
            -strength.get(f["confidence"], 0), -len(set(f["affected_pages"])), effort.get(f["effort"], 2), f["id"])
    return [f["id"] for f in sorted(findings, key=key)]


def relationships(report):
    nodes, edges = {}, []
    def node(identifier, kind, label, refs=None):
        nodes[identifier] = dict(id=identifier, kind=kind, label=label, evidence_refs=refs or [])
    def edge(source, target, relation, refs=None, verified=True):
        edges.append(dict(source=source, target=target, relation=relation, evidence_refs=refs or [],
            status="observed" if verified else "hypothesis"))
    for aid, artifact in report["artifacts"].items():
        node(aid, "evidence", artifact["kind"], [aid])
        pid = stable_id("page", artifact["source_url"])
        node(pid, "page", artifact["source_url"], [aid])
        edge(pid, aid, "captured_as", [aid])
    for check in report["checks"]:
        node(check["id"], "check", check.get("title", check["id"]), check.get("evidence_refs", []))
    for intent in report["intents"]:
        node(intent["id"], "intent", intent.get("question", ""), intent.get("evidence_refs", []))
        for ref in intent.get("evidence_refs", []):
            edge(intent["id"], ref, "retrieves", [ref])
    for claim in report.get("claims", []):
        cid = claim.get("id") or claim.get("claim_id")
        if cid:
            refs = claim.get("evidence_refs", [])
            node(cid, "claim", str(claim.get("value", claim.get("text", cid))), refs)
            for ref in refs:
                edge(cid, ref, "extracted_from", [ref])
    groups = {}
    for f in report["findings"]:
        node(f["id"], "finding", f["title"], f["evidence_refs"])
        if f["check_id"] in nodes:
            edge(f["check_id"], f["id"], "observed_finding", f["evidence_refs"])
        for ref in f["evidence_refs"]:
            edge(f["id"], ref, "supported_by", [ref])
        for iid in f["affected_intents"]:
            if iid in nodes:
                edge(f["id"], iid, "may_affect", f["evidence_refs"], False)
        groups.setdefault(f["root_cause_group"], []).append(f)
    for fix in report.get("local_simulations", []):
        fid = fix.get("id") or stable_id("fix", fix)
        node(fid, "local_fix", fix.get("title", fix.get("summary", "Local simulation")), fix.get("evidence_refs", []))
        for finding in fix.get("finding_ids", [fix.get("finding_id")]):
            if finding and finding in nodes:
                edge(fid, finding, "locally_tests", fix.get("evidence_refs", []))
    leverage = [dict(id=gid, finding_ids=[f["id"] for f in fs], affected_intents=sorted({i for f in fs for i in f["affected_intents"]}),
        affected_pages=sorted({p for f in fs for p in f["affected_pages"]}),
        evidence_refs=sorted({r for f in fs for r in f["evidence_refs"]}),
        relationship="hypothesis" if len(fs)>1 else "single observation",
        rationale="Unique tested intents and pages; grouping alone does not prove a common cause.") for gid, fs in groups.items()]
    leverage.sort(key=lambda g: (-len(g["affected_intents"]), -len(g["affected_pages"]), g["id"]))
    return dict(nodes=list(nodes.values()), edges=edges, highest_leverage=leverage)


def legacy_views(report):
    """Keep the original dashboard contract without reinstating unearned scores."""
    from shared.readable_report import enrich_report
    report["dimension_scores"] = {k: v["value"] for k, v in report["scores"].items()}
    available = [s["value"] for s in report["scores"].values() if s["value"] is not None]
    report["overall_score"] = round(sum(available) / len(available)) if available else None
    report["priority_order"] = prioritize(report["findings"])
    report["proactive_recommendations"] = report["recommendations"]
    status_map = {"supported": "success", "partially_supported": "partial", "conflicting": "conflict",
        "blocked": "blocked", "not_tested": "not_tested", "insufficient_evidence": "unknown", "unknown": "unknown"}
    report["simulations"] = {
        "answerability": [dict(kind="answerability", prompt=i["question"], result=status_map.get(i["status"], "unknown"),
            detail=dict(answer=i.get("answer"), **{k:v for k,v in i.items() if k not in ("answer", "question")}), evidence_refs=i.get("evidence_refs", [])) for i in report["intents"]],
        "engagement": [dict(kind="engagement", prompt=j.get("task", j.get("title", "Visitor task")),
            result="completed" if j.get("status") in ("supported", "completed", "success", "handoff") else
                {"partially_supported":"partial", "blocked":"blocked", "not_tested":"not_tested", "failed":"failed", "conflicting":"conflict"}.get(j.get("status"), "unknown"),
            detail=j, evidence_refs=j.get("evidence_refs", [])) for j in report["journeys"]]}
    data = enrich_report(report)
    for f in data["findings"]:
        f["explanation"]["meaning"] = f["evidence"]
        f["explanation"]["why_it_matters"] = f["mechanism"]
        f["explanation"]["verification"] = f["verification"]
        f["explanation"]["steps"] = [f["suggested_action"]["summary"]]
    data["reader_summary"].update(
        score_explanation="Passing check weight divided by all applicable check weight. Blocked and unknown checks remain in the denominator. A dimension is unavailable only when no applicable check completed; incomplete coverage is explicitly provisional.",
        priority_explanation="Severity, unique affected tested intents, evidence strength, observed page reach, estimated effort, then stable ID. Effort and task importance are review assumptions; no revenue impact is predicted.",
        limitations=" ".join(str(x) for x in report["limitations"]),
        rendering_note=f"{report['audit_metadata'].get('pages_rendered', 0)} captured pages rendered in isolation; external network effects are disabled. This is a tested retrieval profile, not every AI assistant.")
    return data


def validate_report(report):
    from jsonschema import Draft202012Validator, FormatChecker
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(report)
    artifacts = report["artifacts"]
    verify_artifacts(artifacts)
    findings = report["findings"]
    if len({f["id"] for f in findings}) != len(findings):
        raise ValueError("Duplicate finding IDs")
    if len({c["id"] for c in report["checks"]}) != len(report["checks"]):
        raise ValueError("Duplicate check IDs")
    if report["summary"]["total_findings"] != len(findings):
        raise ValueError("Total finding count mismatch")
    for severity in SEVERITIES:
        if report["summary"][severity] != sum(f["severity"] == severity for f in findings):
            raise ValueError("Severity count mismatch")
    check_ids = {c["id"] for c in report["checks"]}
    for f in findings:
        if f["check_id"] not in check_ids:
            raise ValueError(f"Finding refers to missing check: {f['check_id']}")
        if not f["evidence_refs"]:
            raise ValueError("Substantive findings require captured evidence")
    def walk(value):
        if isinstance(value, dict):
            for ref in value.get("evidence_refs", []):
                if ref not in artifacts:
                    raise ValueError(f"Missing evidence artifact: {ref}")
            for quote in value.get("quotes", []):
                validate_quote(quote, artifacts)
            if "quote" in value and (value.get("evidence_refs") or value.get("evidence_ref") or value.get("artifact_id")):
                validate_quote(value, artifacts)
            for item in value.values():
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)
    walk(report)
    for intent in report["intents"]:
        if intent["status"] == "supported" and (not intent.get("answer") or not intent.get("evidence_refs")):
            raise ValueError("A supported answer needs source evidence")
        from shared.analysis_support import supported_facts, INTENT_RULES
        if intent.get("key") in INTENT_RULES:
            observed = set()
            for quote in intent.get("evidence", []):
                facts = supported_facts(intent["key"], quote["quote"])
                if not set(quote.get("supports", [])).issubset(facts):
                    raise ValueError("Quote does not satisfy its declared fact relationship")
                observed.update(facts)
            if intent["status"] == "supported" and not set(intent.get("required_facts", [])).issubset(observed):
                raise ValueError("Supported answer has missing required facts")
    graph = report.get("relationships", {})
    node_ids = {n["id"] for n in graph.get("nodes", [])}
    if any(e["source"] not in node_ids or e["target"] not in node_ids for e in graph.get("edges", [])):
        raise ValueError("Dangling relationship")
    return report
