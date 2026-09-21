"""
Shared data models for the Brand AI-Readiness Audit Marketplace.

These dataclasses are the contract every skill writes evidence and findings
against. Keeping them in one shared module (instead of duplicating shapes
per-skill) is what lets the audit-orchestrator compose skill outputs
mechanically instead of re-interpreting ad-hoc dicts.
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class Severity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class Provenance(str, Enum):
    """Where a piece of evidence came from. Never blur this line -- a
    deterministic observation ("robots.txt disallows /pricing") and a
    semantic interpretation ("this may hide commercial info") must stay
    distinguishable all the way through the pipeline."""

    DETERMINISTIC = "deterministic"   # parsed/measured directly from bytes on the wire
    SEMANTIC = "semantic"             # LLM / heuristic interpretation of deterministic evidence
    SIMULATION = "simulation"         # produced by a simulated task/question run


class AnswerResult(str, Enum):
    SUCCESS = "success"
    PARTIAL = "partial"
    FAILURE = "failure"
    CONFLICT = "conflict"


class ClaimStatus(str, Enum):
    SUPPORTED = "supported"
    PARTIALLY_SUPPORTED = "partially_supported"
    UNCORROBORATED = "uncorroborated"
    CONFLICTING = "conflicting"
    POTENTIALLY_STALE = "potentially_stale"
    AMBIGUOUS = "ambiguous"


# ---------------------------------------------------------------------------
# Core observation types
# ---------------------------------------------------------------------------

@dataclass
class Page:
    """A single crawled page, in both its raw and (optionally) rendered
    representations."""

    url: str
    final_url: str
    status_code: int
    content_type: str = ""
    raw_html: str = ""
    rendered_html: Optional[str] = None
    rendering_available: bool = False
    title: str = ""
    meta_description: str = ""
    headings: list[str] = field(default_factory=list)
    visible_text_raw: str = ""
    visible_text_rendered: Optional[str] = None
    internal_links: list[str] = field(default_factory=list)
    structured_data: list[dict[str, Any]] = field(default_factory=list)
    canonical_url: Optional[str] = None
    fetch_error: Optional[str] = None
    page_role: str = "unknown"  # e.g. homepage, pricing, about, product, contact, policy
    captured_at: str = ""
    capture_id: str = ""
    content_hash: str = ""
    raw_content_hash: str = ""
    raw_text_id: str = ""
    rendered_text_id: str = ""
    crawl_depth: int = 0
    discovered_from: Optional[str] = None
    discovery_path: list[str] = field(default_factory=list)
    redirects: list[dict] = field(default_factory=list)
    links: list[dict] = field(default_factory=list)
    render_observations: dict = field(default_factory=dict)
    screenshot: Optional[str] = None
    extraction_status: str = "observed"
    representation_profile: str = "raw-http"

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        # Raw/rendered HTML bodies are large and not evidence themselves;
        # keep them out of the serialized evidence trail, only expose
        # derived facts. Callers that need the bodies use the Page object
        # directly, not this dict.
        d.pop("raw_html", None)
        d.pop("rendered_html", None)
        return d


@dataclass
class EvidenceItem:
    """One atomic, traceable piece of evidence backing a finding."""

    source_url: str
    evidence_type: str          # e.g. "dom_diff", "robots_rule", "structured_data", "hidden_text"
    location: str                # e.g. "raw_html", "rendered_dom", "meta[name=description]"
    observed_value: str
    expected_behavior: str = ""
    measurement: str = ""
    provenance: Provenance = Provenance.DETERMINISTIC
    confidence: float = 1.0

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["provenance"] = self.provenance.value
        return d


@dataclass
class Claim:
    """An extracted factual claim about the brand/entity, with provenance
    back to the page it came from."""

    claim_id: str
    entity: str
    attribute: str               # e.g. "support_hours", "return_window", "price"
    value: str
    source_url: str
    location: str
    status: ClaimStatus = ClaimStatus.UNCORROBORATED

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["status"] = self.status.value
        return d


@dataclass
class SimulationResult:
    """Result of one simulated question (answerability) or task (engagement)."""

    kind: str                    # "answerability" | "engagement"
    prompt: str                  # the question or the task description
    result: str                  # AnswerResult value, or "completed"/"failed" for tasks
    detail: dict[str, Any] = field(default_factory=dict)
    evidence_refs: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Recommendation:
    summary: str
    priority: str                # Severity value
    why: str
    implementation_guidance: str
    verification: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Finding:
    id: str
    title: str
    severity: Severity
    confidence: float
    category: str
    evidence: str                                  # human-readable evidence summary (required by Adobe schema)
    evidence_items: list[EvidenceItem] = field(default_factory=list)
    impact: str = ""
    suggested_action: Optional[Recommendation] = None
    affected_pages: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "severity": self.severity.value if isinstance(self.severity, Severity) else self.severity,
            "confidence": round(self.confidence, 2),
            "category": self.category,
            "evidence": self.evidence,
            "evidence_items": [e.to_dict() for e in self.evidence_items],
            "impact": self.impact,
            "affected_pages": self.affected_pages,
            "suggested_action": self.suggested_action.to_dict() if self.suggested_action else None,
        }


@dataclass
class AuditResult:
    """The final composed audit, matching (and extending) Adobe's required
    minimum schema."""

    site: str
    findings: list[Finding] = field(default_factory=list)
    proactive_recommendations: list[Recommendation] = field(default_factory=list)
    simulations: dict[str, list[SimulationResult]] = field(default_factory=lambda: {"answerability": [], "engagement": []})
    dimension_scores: dict[str, float] = field(default_factory=dict)
    audit_metadata: dict[str, Any] = field(default_factory=dict)
    audited_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def summary(self) -> dict[str, int]:
        counts = {"total_findings": len(self.findings), "critical": 0, "high": 0, "medium": 0, "low": 0, "info": 0}
        for f in self.findings:
            sev = f.severity.value if isinstance(f.severity, Severity) else f.severity
            if sev in counts:
                counts[sev] += 1
        return counts

    def overall_score(self) -> int:
        """0-100. Simple, disclosed formula (not fake precision): start at
        100, subtract a fixed penalty per finding by severity, weighted by
        confidence. Documented here rather than hidden in a magic constant
        table elsewhere."""
        penalty_weight = {"critical": 25, "high": 12, "medium": 5, "low": 2, "info": 0}
        score = 100.0
        for f in self.findings:
            sev = f.severity.value if isinstance(f.severity, Severity) else f.severity
            score -= penalty_weight.get(sev, 0) * f.confidence
        return max(0, round(score))

    def priority_order(self) -> list[str]:
        """Finding IDs ranked by a disclosed formula: severity_weight x
        confidence, descending. This is the explicit prioritization output
        the brief asks for (impact x confidence, effort-adjusted where an
        effort signal exists) -- exposed as a simple ordered ID list rather
        than a fabricated-precision numeric score per finding."""
        weight = {"critical": 4, "high": 3, "medium": 2, "low": 1, "info": 0}
        def score(f: Finding) -> float:
            sev = f.severity.value if isinstance(f.severity, Severity) else f.severity
            return weight.get(sev, 0) * f.confidence
        return [f.id for f in sorted(self.findings, key=score, reverse=True)]

    def to_dict(self) -> dict[str, Any]:
        from shared.readable_report import enrich_report
        return enrich_report({
            "site": self.site,
            "audited_at": self.audited_at,
            "summary": self.summary(),
            "overall_score": self.overall_score(),
            "dimension_scores": self.dimension_scores,
            "priority_order": self.priority_order(),
            "findings": [f.to_dict() for f in self.findings],
            "proactive_recommendations": [r.to_dict() for r in self.proactive_recommendations],
            "simulations": {
                k: [s.to_dict() for s in v] for k, v in self.simulations.items()
            },
            "audit_metadata": self.audit_metadata,
        })
