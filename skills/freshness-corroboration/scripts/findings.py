from __future__ import annotations

import sys

sys.path.insert(0, __file__.rsplit("/skills/", 1)[0])
from shared.models import Finding, EvidenceItem, Severity, Provenance, Recommendation  # noqa: E402

from claim_extractor import extract_claims, freshness_signal  # noqa: E402
from contradiction import find_contradictions  # noqa: E402


def build_freshness_findings(crawl_result: dict) -> tuple[list[Finding], dict]:
    pages = [p for p in crawl_result["pages"] if p.status_code < 400 and p.visible_text_raw]
    claims = extract_claims(pages)
    contradictions = find_contradictions(claims)
    freshness = freshness_signal(claims)

    findings: list[Finding] = []
    counter = 1

    for conflict in contradictions:
        values_desc = "; ".join(
            f'"{value}" on {", ".join(item["url"] for item in items)}'
            for value, items in conflict["conflicting_values"].items()
        )
        findings.append(Finding(
            id=f"FRESH-{counter:03d}",
            title=f"Conflicting values found for '{conflict['attribute']}' across pages",
            severity=Severity.HIGH,
            confidence=0.8,
            category="freshness_corroboration",
            evidence=f"Attribute '{conflict['attribute']}' has conflicting stated values: {values_desc}.",
            evidence_items=[EvidenceItem(
                source_url=crawl_result["base_url"], evidence_type="contradiction",
                location="cross-page", observed_value=str(conflict["conflicting_values"]),
                provenance=Provenance.DETERMINISTIC, confidence=0.8,
            )],
            impact="An AI assistant sourcing from either page may state a factually inconsistent answer, undermining trust and possibly appearing incorrect to a user who checks another page.",
            affected_pages=[item["url"] for items in conflict["conflicting_values"].values() for item in items],
            suggested_action=Recommendation(
                summary=f"Reconcile the conflicting '{conflict['attribute']}' values to a single, consistent, current figure across all pages.",
                priority="high",
                why="Cross-page consistency is a key trust signal AI systems use when deciding whether to repeat a claim.",
                implementation_guidance="Identify the authoritative current value and update every page stating this attribute, ideally sourcing it from one shared content component/CMS field to prevent future drift.",
                verification="Re-run claim extraction and confirm only one distinct value remains for this attribute.",
            ),
        ))
        counter += 1

    if freshness["possible_stale_copyright_pages"]:
        findings.append(Finding(
            id=f"FRESH-{counter:03d}",
            title="Copyright year suggests content may not have been recently reviewed",
            severity=Severity.LOW,
            confidence=0.3,
            category="freshness_corroboration",
            evidence=f"Copyright year(s) found: {freshness['copyright_years_found']}, more than 1 year behind the current year.",
            evidence_items=[EvidenceItem(
                source_url=crawl_result["base_url"], evidence_type="freshness_signal",
                location="footer/copyright", observed_value=str(freshness["copyright_years_found"]),
                expected_behavior="A current copyright year is a weak but easy freshness signal.",
                provenance=Provenance.DETERMINISTIC, confidence=0.3,
            )],
            impact="A stale-looking copyright notice is a very weak signal on its own; flagged at low severity/confidence deliberately, since an outdated copyright does not necessarily mean outdated content.",
            affected_pages=freshness["possible_stale_copyright_pages"],
            suggested_action=Recommendation(
                summary="Update the copyright year, and separately confirm the underlying page content itself is current.",
                priority="low",
                why="A stale copyright year can create an impression of neglect even when content is otherwise current.",
                implementation_guidance="Automate the copyright year via a template variable so it never goes stale again.",
                verification="Re-check the footer copyright year against the current year.",
            ),
        ))
        counter += 1

    dimension_meta = {
        "claims_extracted": len(claims),
        "contradictions_found": len(contradictions),
        "freshness_signal": freshness,
    }
    return findings, dimension_meta
