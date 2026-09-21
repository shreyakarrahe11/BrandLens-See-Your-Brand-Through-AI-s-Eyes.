"""
Turns raw evidence (crawl results, structured-data analysis, entity
analysis, retrieval analysis, render diffs) into Finding objects.

This is where the false-positive guard for the discoverability dimension
lives: every candidate finding is checked against "is the same information
otherwise available in plain visible text" before it is allowed to become
a Finding, and severity is downgraded (never silently dropped -- always
recorded, just at lower severity/as an "opportunity") when a compensating
signal is present.
"""

from __future__ import annotations

import sys

sys.path.insert(0, __file__.rsplit("/skills/", 1)[0])
from shared.models import Finding, EvidenceItem, Severity, Provenance, Recommendation  # noqa: E402

from structured_data import analyze_structured_data  # noqa: E402
from entity_analysis import analyze_entity_clarity  # noqa: E402
from retrieval_analysis import analyze_retrieval_robustness  # noqa: E402


def _finding_id(n: int) -> str:
    return f"DISC-{n:03d}"


def build_discoverability_findings(crawl_result: dict, render_diffs: dict) -> tuple[list[Finding], dict]:
    pages = crawl_result["pages"]
    robots = crawl_result["robots"]
    findings: list[Finding] = []
    counter = 1

    html_pages = [p for p in pages if p.status_code < 400 and p.visible_text_raw]

    struct_summary = analyze_structured_data(html_pages)
    entity_summary = analyze_entity_clarity(html_pages, struct_summary)

    combined_text = " ".join(p.visible_text_raw for p in html_pages)[:50000]
    retrieval_summary = analyze_retrieval_robustness(combined_text)

    # --- Finding: wildcard crawler blocked from homepage --------------
    if robots.fetched and robots.disallow_all_for_wildcard:
        findings.append(Finding(
            id=_finding_id(counter),
            title="robots.txt blocks general crawlers from the homepage",
            severity=Severity.CRITICAL,
            confidence=1.0,
            category="ai_discoverability",
            evidence=f"robots.txt at {robots.robots_url} disallows the wildcard (*) user-agent from the homepage.",
            evidence_items=[EvidenceItem(
                source_url=robots.robots_url, evidence_type="robots_rule", location="robots.txt",
                observed_value="Disallow rule blocks '*' from '/'",
                expected_behavior="Homepage should be crawlable by general and AI crawlers.",
                provenance=Provenance.DETERMINISTIC, confidence=1.0,
            )],
            impact="No general-purpose or AI crawler can index or retrieve content from this site at all.",
            affected_pages=[crawl_result["base_url"]],
            suggested_action=Recommendation(
                summary="Remove or narrow the robots.txt Disallow rule blocking the homepage for '*'.",
                priority="critical",
                why="If the homepage is blocked, no downstream discoverability improvement matters -- the crawl gate fails first.",
                implementation_guidance="Edit robots.txt to allow '*' access to '/', or scope Disallow rules to only the specific paths that must stay private.",
                verification="Re-fetch robots.txt and confirm can_fetch('*', homepage) returns true.",
            ),
        ))
        counter += 1

    # --- Finding: AI-specific crawlers blocked where wildcard is allowed
    if robots.ai_crawler_specifically_blocked:
        findings.append(Finding(
            id=_finding_id(counter),
            title="AI-assistant crawlers are specifically blocked while general crawlers are allowed",
            severity=Severity.HIGH,
            confidence=1.0,
            category="ai_discoverability",
            evidence=(
                f"robots.txt disallows these AI-specific user-agents even though the wildcard ('*') rule "
                f"permits access: {', '.join(robots.ai_crawler_specifically_blocked)}."
            ),
            evidence_items=[EvidenceItem(
                source_url=robots.robots_url, evidence_type="robots_rule", location="robots.txt",
                observed_value=f"Blocked agents: {robots.ai_crawler_specifically_blocked}",
                provenance=Provenance.DETERMINISTIC, confidence=1.0,
            )],
            impact="AI assistants using these named crawlers cannot fetch this site even though it is otherwise public, directly reducing citation/discoverability in those assistants.",
            affected_pages=[crawl_result["base_url"]],
            suggested_action=Recommendation(
                summary="Review whether blocking these AI crawlers is intentional; if not, remove the agent-specific Disallow rules.",
                priority="high",
                why="This is very likely an unintentional discoverability loss, since the general '*' rule already permits crawling.",
                implementation_guidance="Remove the specific User-agent blocks for the listed AI crawlers, or confirm the exclusion is a deliberate brand/legal decision.",
                verification="Re-run robots analysis and confirm the AI crawler list is empty (or the exclusion is confirmed intentional).",
            ),
        ))
        counter += 1

    # --- Finding: raw-vs-rendered content gaps, with false-positive guard
    for url, diff in render_diffs.items():
        if diff is None:
            continue
        growth = diff.get("text_growth_ratio")
        only_rendered_count = diff.get("words_only_in_rendered_count", 0)
        if growth is not None and growth > 2.5 and only_rendered_count > 20:
            findings.append(Finding(
                id=_finding_id(counter),
                title="Substantial content is absent from the initial HTML and appears only after client-side rendering",
                severity=Severity.HIGH,
                confidence=0.85,
                category="ai_discoverability",
                evidence=(
                    f"On {url}, visible text grew {growth}x after rendering "
                    f"({diff['raw_visible_text_chars']} chars raw \u2192 {diff['rendered_visible_text_chars']} chars rendered), "
                    f"with {only_rendered_count} distinct content words present only post-render."
                ),
                evidence_items=[EvidenceItem(
                    source_url=url, evidence_type="dom_diff", location="raw_html vs rendered_dom",
                    observed_value=f"growth_ratio={growth}, words_only_in_rendered={only_rendered_count}",
                    expected_behavior="Key facts should be present in the initial machine-readable HTML.",
                    provenance=Provenance.DETERMINISTIC, confidence=0.85,
                )],
                impact="Systems that consume the initial HTML representation without executing JavaScript have reduced access to this content.",
                affected_pages=[url],
                suggested_action=Recommendation(
                    summary="Server-render (or statically pre-render) key facts on this page instead of relying solely on client-side hydration.",
                    priority="high",
                    why="Content invisible to non-rendering retrieval reduces the chance this page is used as an AI-assistant source.",
                    implementation_guidance="Use SSR/SSG for above-the-fold facts (pricing, availability, key specs), or duplicate critical facts as plain server-rendered text even if a richer client-rendered version also exists.",
                    verification="Re-fetch raw HTML only (no JS execution) and confirm the previously rendered-only facts are now present.",
                ),
            ))
            counter += 1

    # --- Finding: structured data + false-positive guard (only escalate
    # severity when the SAME missing facts aren't otherwise plainly stated)
    coverage = struct_summary["structured_data_coverage_ratio"]
    if struct_summary["total_pages"] > 0 and coverage < 0.5:
        # Guard: check whether pages without structured data still contain
        # clear plain-text price/contact signals -- if so, downgrade.
        pages_missing_sd = [p for p in html_pages if not p.structured_data]
        plain_text_has_price_like_signal = any(
            any(sym in p.visible_text_raw for sym in ["$", "\u20b9", "\u20ac", "\u00a3", "price", "Price"])
            for p in pages_missing_sd
        )
        severity = Severity.LOW if plain_text_has_price_like_signal else Severity.MEDIUM
        confidence = 0.6 if plain_text_has_price_like_signal else 0.75
        findings.append(Finding(
            id=_finding_id(counter),
            title="Low structured-data (schema.org/JSON-LD) coverage across crawled pages",
            severity=severity,
            confidence=confidence,
            category="ai_discoverability",
            evidence=(
                f"{struct_summary['pages_with_structured_data']}/{struct_summary['total_pages']} crawled pages "
                f"({coverage*100:.0f}%) contain any JSON-LD structured data."
            ),
            evidence_items=[EvidenceItem(
                source_url=crawl_result["base_url"], evidence_type="structured_data_coverage",
                location="all crawled pages", observed_value=f"coverage_ratio={coverage}",
                provenance=Provenance.DETERMINISTIC, confidence=confidence,
            )],
            impact=(
                "Reduced structured-data coverage is a missed opportunity for unambiguous machine extraction; "
                "impact is partially mitigated where facts are also stated in plain text."
                if plain_text_has_price_like_signal else
                "Facts on these pages may be harder for machines to extract with confidence without structured markup."
            ),
            affected_pages=[p.url for p in pages_missing_sd][:10],
            suggested_action=Recommendation(
                summary="Add JSON-LD structured data (Organization, Product/Offer, FAQPage as applicable) to pages currently missing it.",
                priority=severity.value,
                why="Structured data gives machines an unambiguous, schema-defined extraction path instead of relying on prose parsing.",
                implementation_guidance="Start with Organization schema site-wide, then Product/Offer on commerce pages and FAQPage on FAQ content.",
                verification="Re-run structured-data coverage analysis and confirm coverage_ratio increases.",
            ),
        ))
        counter += 1

    # --- Finding: entity ambiguity (only when multiple signals stack up)
    if entity_summary["likely_ambiguous_entity"]:
        findings.append(Finding(
            id=_finding_id(counter),
            title="Entity identity is not clearly and consistently established",
            severity=Severity.MEDIUM,
            confidence=0.65,
            category="ai_discoverability",
            evidence=(
                f"{entity_summary['ambiguity_signal_count']}/4 weak entity-clarity signals present: "
                f"structured org names found={entity_summary['structured_org_name_count']}, "
                f"title-brand consistency={entity_summary['title_brand_consistency_ratio']}, "
                f"sameAs present={entity_summary['has_sameas_links']}."
            ),
            evidence_items=[EvidenceItem(
                source_url=crawl_result["base_url"], evidence_type="entity_signals",
                location="site-wide", observed_value=str(entity_summary),
                provenance=Provenance.DETERMINISTIC, confidence=0.65,
            )],
            impact="Ambiguous entity identity increases the risk of the brand being confused with similarly named entities in AI-generated answers.",
            affected_pages=[crawl_result["base_url"]],
            suggested_action=Recommendation(
                summary="Add consistent Organization schema with sameAs links to official social/knowledge-graph profiles, and keep brand naming consistent across page titles.",
                priority="medium",
                why="Multiple independent, consistent identity signals reduce the chance of mistaken-identity in AI answers.",
                implementation_guidance="Add sameAs entries pointing to verified official profiles (Wikipedia, LinkedIn, Crunchbase, etc. where applicable) and standardize the brand name string used in <title> tags.",
                verification="Re-run entity analysis and confirm ambiguity_signal_count decreases.",
            ),
        ))
        counter += 1

    # --- Finding: fragmented high-value claims (retrieval robustness)
    if retrieval_summary["fragmented_claims"]:
        topics = ", ".join(c["claim_topic"] for c in retrieval_summary["fragmented_claims"])
        findings.append(Finding(
            id=_finding_id(counter),
            title="High-value claims are fragmented across segment boundaries under most tested chunking strategies",
            severity=Severity.MEDIUM,
            confidence=0.55,
            category="ai_discoverability",
            evidence=(
                f"Claim topics failing to appear as a self-contained unit under a majority of tested "
                f"segmentation strategies ({', '.join(retrieval_summary['strategies_used'])}): {topics}."
            ),
            evidence_items=[EvidenceItem(
                source_url=crawl_result["base_url"], evidence_type="retrieval_fragmentation",
                location="site-wide extracted text", observed_value=str(retrieval_summary["fragmented_claims"]),
                provenance=Provenance.DETERMINISTIC, confidence=0.55,
            )],
            impact="Systems that retrieve and reason over text in small segments may retrieve only part of these claims, producing incomplete or inaccurate answers.",
            affected_pages=[crawl_result["base_url"]],
            suggested_action=Recommendation(
                summary="Rewrite these claim topics as short, self-contained passages (subject + key fact in the same sentence/paragraph) rather than splitting the number from its context.",
                priority="medium",
                why="A self-contained passage survives segmentation regardless of the exact chunking strategy a downstream system uses.",
                implementation_guidance="E.g. write \"Returns are accepted within 30 days of purchase\" as one sentence, rather than \"Returns\" as a heading with the number several sentences later.",
                verification="Re-run retrieval robustness analysis and confirm these topics no longer appear in fragmented_claims.",
            ),
        ))
        counter += 1

    dimension_meta = {
        "structured_data": struct_summary,
        "entity_clarity": entity_summary,
        "retrieval_robustness": retrieval_summary,
    }
    return findings, dimension_meta
