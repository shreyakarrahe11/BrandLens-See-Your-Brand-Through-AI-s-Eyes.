from __future__ import annotations

import sys

sys.path.insert(0, __file__.rsplit("/skills/", 1)[0])
from shared.models import Finding, EvidenceItem, Severity, Provenance, Recommendation, SimulationResult  # noqa: E402

from link_journey import analyze_key_info_reachability  # noqa: E402

DEPTH_CONCERN_THRESHOLD = 3  # >3 clicks from homepage to a high-value page is a real friction signal


def build_engagement_findings(crawl_result: dict) -> tuple[list[Finding], list[SimulationResult], dict]:
    pages = [p for p in crawl_result["pages"] if p.status_code < 400]
    reachability = analyze_key_info_reachability(crawl_result["base_url"], pages)

    findings: list[Finding] = []
    sim_results: list[SimulationResult] = []
    counter = 1

    for role, info in reachability["click_depths_by_role"].items():
        task_desc = f"Find {role} information starting from the homepage"
        if not info["page_found"]:
            sim_results.append(SimulationResult(
                kind="engagement", prompt=task_desc, result="failed",
                detail={"reason": "no page with this role was found during crawl"},
            ))
            continue

        depth = info["min_click_depth"]
        completed = depth is not None
        sim_results.append(SimulationResult(
            kind="engagement", prompt=task_desc,
            result="completed" if completed else "failed",
            detail={"click_depth": depth, "url": info["url"]},
            evidence_refs=[info["url"]] if info["url"] else [],
        ))

        if depth is not None and depth > DEPTH_CONCERN_THRESHOLD:
            findings.append(Finding(
                id=f"ENGAGE-{counter:03d}",
                title=f"{role.capitalize()} information requires {depth} clicks from the homepage",
                severity=Severity.MEDIUM,
                confidence=0.7,
                category="engagement",
                evidence=f"Breadth-first search over the internal link graph found the {role} page ({info['url']}) at click-depth {depth} from the homepage.",
                evidence_items=[EvidenceItem(
                    source_url=info["url"], evidence_type="click_depth",
                    location="internal link graph", observed_value=f"depth={depth}",
                    expected_behavior=f"High-value pages like {role} are typically reachable within {DEPTH_CONCERN_THRESHOLD} clicks.",
                    provenance=Provenance.DETERMINISTIC, confidence=0.7,
                )],
                impact="Visitors (and simple browsing agents) needing this information may abandon the task before finding it.",
                affected_pages=[info["url"]],
                suggested_action=Recommendation(
                    summary=f"Add a direct navigation link to the {role} page from the homepage or primary navigation.",
                    priority="medium",
                    why="Reducing click-depth for high-value information directly reduces task-abandonment risk.",
                    implementation_guidance=f"Add '{role.capitalize()}' to the main navigation menu or homepage footer.",
                    verification="Recompute click-depth via the internal link graph and confirm it is within the acceptable threshold.",
                ),
            ))
            counter += 1
        elif not info["page_found"]:
            pass  # handled below as a single combined finding to avoid noise

    missing_roles = [role for role, info in reachability["click_depths_by_role"].items() if not info["page_found"]]
    if missing_roles:
        findings.append(Finding(
            id=f"ENGAGE-{counter:03d}",
            title=f"No dedicated page found for: {', '.join(missing_roles)}",
            severity=Severity.LOW,
            confidence=0.4,
            category="engagement",
            evidence=f"No crawled page was classified with role(s) {missing_roles} based on URL path and content patterns.",
            evidence_items=[EvidenceItem(
                source_url=crawl_result["base_url"], evidence_type="missing_page_role",
                location="site-wide", observed_value=str(missing_roles),
                expected_behavior="Dedicated pages for these topics are common conversion/trust drivers.",
                provenance=Provenance.DETERMINISTIC, confidence=0.4,
            )],
            impact="Low confidence: the information may exist on another page under a different structure (e.g. FAQ folded into an About page) -- this is a proactive-improvement-flavored finding, not a confirmed defect.",
            affected_pages=[crawl_result["base_url"]],
            suggested_action=Recommendation(
                summary=f"Consider adding a clearly identifiable, dedicated page or section for: {', '.join(missing_roles)}.",
                priority="low",
                why="Dedicated, well-labeled pages are easier for both visitors and AI systems to find and cite than information folded into unrelated pages.",
                implementation_guidance="Add a clearly-linked page/section per missing topic if the information exists but is currently undiscoverable by URL/role pattern.",
                verification="Re-crawl and confirm a page is now classified with the expected role.",
            ),
        ))
        counter += 1

    if reachability["dead_end_pages"]:
        findings.append(Finding(
            id=f"ENGAGE-{counter:03d}",
            title=f"{len(reachability['dead_end_pages'])} page(s) have no internal outbound links (navigational dead ends)",
            severity=Severity.LOW,
            confidence=0.6,
            category="engagement",
            evidence=f"Pages with zero internal outbound links found during crawl: {reachability['dead_end_pages'][:10]}.",
            evidence_items=[EvidenceItem(
                source_url=crawl_result["base_url"], evidence_type="dead_end",
                location="internal link graph", observed_value=str(reachability["dead_end_pages"][:10]),
                provenance=Provenance.DETERMINISTIC, confidence=0.6,
            )],
            impact="A visitor landing on these pages has no way to continue exploring the site without using browser back/search, increasing bounce likelihood.",
            affected_pages=reachability["dead_end_pages"][:10],
            suggested_action=Recommendation(
                summary="Add contextual internal links (related content, breadcrumbs, or a persistent navigation menu) to these pages.",
                priority="low",
                why="Dead-end pages force visitors to leave the task flow entirely rather than continuing to the next relevant step.",
                implementation_guidance="Ensure every page includes global navigation and at least one contextually relevant internal link.",
                verification="Re-crawl and confirm these URLs now have at least one internal outbound link.",
            ),
        ))
        counter += 1

    dimension_meta = {"reachability": reachability}
    return findings, sim_results, dimension_meta
