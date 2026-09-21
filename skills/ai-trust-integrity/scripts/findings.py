from __future__ import annotations

import sys

sys.path.insert(0, __file__.rsplit("/skills/", 1)[0])
from shared.models import Finding, EvidenceItem, Severity, Provenance, Recommendation  # noqa: E402

from hidden_content import analyze_hidden_instruction_content, check_content_forking  # noqa: E402

# Cloaking check is opt-in and bounded to very few pages: it issues extra
# live requests against the target site, so it is deliberately limited to
# the homepage only, keeping the extra network cost fixed and small
# regardless of crawl size.
CLOAKING_SIMILARITY_CONCERN_THRESHOLD = 0.5


def build_trust_integrity_findings(crawl_result: dict, run_cloaking_check: bool = True) -> tuple[list[Finding], dict]:
    pages = [p for p in crawl_result["pages"] if p.status_code < 400 and p.raw_html]
    findings: list[Finding] = []
    counter = 1

    all_exposures = []
    for page in pages:
        all_exposures.extend(analyze_hidden_instruction_content(page))

    if all_exposures:
        affected_urls = sorted(set(e["url"] for e in all_exposures))
        sample = all_exposures[0]
        findings.append(Finding(
            id=f"TRUST-{counter:03d}",
            title="Hidden, machine-readable content contains instruction-like language",
            severity=Severity.HIGH,
            confidence=0.6,
            category="ai_trust_integrity",
            evidence=(
                f"On {sample['url']}, content hidden via {sample['mechanism']} but still present in the raw HTML "
                f"contains instruction-like phrasing (e.g. matched pattern: "
                f"\"{sample['instruction_patterns_matched'][0]['matched_text']}\"). "
                f"{len(all_exposures)} such block(s) found across {len(affected_urls)} page(s)."
            ),
            evidence_items=[EvidenceItem(
                source_url=e["url"], evidence_type="hidden_instruction_content",
                location=e["mechanism"], observed_value=e["hidden_text_excerpt"],
                expected_behavior="Machine-readable content should match what is visibly presented to human visitors.",
                provenance=Provenance.DETERMINISTIC, confidence=0.6,
            ) for e in all_exposures[:5]],
            impact=(
                "Hidden content that an AI system could read but a human visitor cannot see creates a discrepancy "
                "between what is shown and what is machine-interpreted, which is a trust/integrity risk regardless "
                "of whether the intent was malicious -- it should be reviewed and either removed or made visible."
            ),
            affected_pages=affected_urls,
            suggested_action=Recommendation(
                summary="Review and remove (or make visible) any hidden content containing instruction-like phrasing.",
                priority="high",
                why="Machine-readable content invisible to human visitors undermines the assumption that AI systems and humans see the same page, and is a known emerging vector for manipulating AI agents that fetch web content.",
                implementation_guidance="Audit CSS-hidden elements, HTML comments, and off-screen-positioned text for this pattern; remove or convert to genuinely visible content if legitimate, delete if not.",
                verification="Re-run the hidden-content scan and confirm no instruction-like patterns remain in non-visible content.",
            ),
        ))
        counter += 1

    if run_cloaking_check:
        cloak_result = check_content_forking(crawl_result["base_url"])
        if cloak_result and cloak_result["similarity_ratio"] < CLOAKING_SIMILARITY_CONCERN_THRESHOLD:
            findings.append(Finding(
                id=f"TRUST-{counter:03d}",
                title="Content served to a browser-like user-agent differs substantially from content served to a bot-like user-agent",
                severity=Severity.MEDIUM,
                confidence=0.5,
                category="ai_trust_integrity",
                evidence=(
                    f"Homepage content similarity between browser-UA and bot-UA fetches: "
                    f"{cloak_result['similarity_ratio']} (word-overlap ratio). "
                    f"{cloak_result['browser_only_word_count']} words appeared only in the browser-UA fetch; "
                    f"{cloak_result['bot_only_word_count']} only in the bot-UA fetch."
                ),
                evidence_items=[EvidenceItem(
                    source_url=crawl_result["base_url"], evidence_type="user_agent_content_diff",
                    location="homepage", observed_value=str(cloak_result),
                    expected_behavior="Content should generally be consistent regardless of the requesting user-agent.",
                    provenance=Provenance.DETERMINISTIC, confidence=0.5,
                )],
                impact="Significant user-agent-based content differences (cloaking) can cause AI systems to form an inaccurate picture of the brand, or may violate the terms of service of the AI/search platforms involved.",
                affected_pages=[crawl_result["base_url"]],
                suggested_action=Recommendation(
                    summary="Confirm whether user-agent-based content variation is intentional (e.g. A/B testing infrastructure) and ensure any bot-served content is a fair, accurate representation of the page.",
                    priority="medium",
                    why="Unexplained content forking is treated with suspicion by search/AI platforms and can lead to demotion or de-indexing even when unintentional.",
                    implementation_guidance="Review server/CDN logic that varies response content by User-Agent header; ensure parity for content that matters to discoverability.",
                    verification="Re-run the content-forking check and confirm similarity_ratio increases to an acceptable level.",
                ),
            ))
            counter += 1

    dimension_meta = {
        "hidden_instruction_exposures_found": len(all_exposures),
        "cloaking_check_performed": run_cloaking_check,
    }
    return findings, dimension_meta
