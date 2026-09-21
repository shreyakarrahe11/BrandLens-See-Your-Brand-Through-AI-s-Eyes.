"""Discoverability observations against the shared immutable capture."""
from __future__ import annotations

import json
import re

from bs4 import BeautifulSoup
from shared.analysis_support import (SITE_INTENTS, check, finding, infer_site_type, pages_of, quote, result,
    refs, stable_id, supported_facts, text_of, usable, value)
from shared.local_simulation import simulate_text_equivalent


def run(snapshot, context=None):
    context = context or {}
    output = result()
    pages = [p for p in pages_of(snapshot) if usable(p)]
    inference = infer_site_type(snapshot, context.get("site_type"))
    selected = SITE_INTENTS[inference["value"]]
    rendered = [p for p in pages if value(p, "rendering_available") and value(p, "rendered_html") is not None]
    if not pages:
        output["checks"].append(check("discoverability.extractability", "discoverability", "blocked" if snapshot.get("skipped_by_robots") or snapshot.get("fetch_errors") else "not_tested", "No successful public HTML capture is available."))
    else:
        readable = [p for p in pages if len(text_of(p).strip()) >= 40]
        output["checks"].append(check("discoverability.extractability", "discoverability", "pass" if readable else "unknown",
            f"{len(readable)}/{len(pages)} captured pages expose at least 40 text characters. This is an extraction observation, not proof of answer completeness.", pages,
            coverage={"observed": len(pages), "readable": len(readable)}))
    gap_pages = []
    for page in rendered:
        raw_text, rendered_text = text_of(page), text_of(page, True)
        gaps = []
        for key in selected:
            before = set(supported_facts(key, raw_text))
            after = set(supported_facts(key, rendered_text))
            missing = sorted(after - before)
            if missing:
                excerpts = [s.strip() for s in re.split(r"(?<=[.!?])\s+", rendered_text) if set(supported_facts(key, s)) & set(missing)]
                if excerpts:
                    gaps.append({"intent_id": "intent-" + key, "missing_facts": missing, "rendered_evidence": [quote(page, item, True) for item in excerpts[:2]]})
        if not gaps:
            continue
        gap_pages.append(page)
        check_id = "discoverability.representation-gap." + stable_id("page", value(page, "url"))
        evidence_refs = sorted(set(refs(page) + refs(page, "rendered_text")))
        output["checks"].append(check(check_id, "discoverability", "fail", "Task-bearing factual relationships appear in rendered text but not raw extracted text.", [page], weight=2, evidence_refs=evidence_refs))
        gap_finding = finding(check_id, "discoverability", "Task-relevant facts require the tested rendered profile",
            "; ".join(f"{gap['intent_id']}: {', '.join(gap['missing_facts'])}" for gap in gaps),
            "Provide an equivalent visible HTML answer containing the same verified facts; verify the server or publishing output separately.", [page],
            evidence_refs=evidence_refs, intent_ids=[gap["intent_id"] for gap in gaps], representation_gaps=gaps,
            evidence_items=[item for gap in gaps for item in gap["rendered_evidence"]],
            mechanism="The raw-HTML retrieval profile lacks these facts, while the selected rendered capture supports them.",
            counterevidence=["The tested rendered profile can access the facts. Some AI systems render JavaScript; this is not a claim about all assistants."],
            verification="Re-capture the same URL with both profiles and rerun the recorded fact rule. Local text changes do not verify server rendering.")
        output["findings"].append(gap_finding)
        for gap in gaps:
            if len(output["fixes"]) >= 2:
                break
            fix = simulate_text_equivalent(page, gap["intent_id"].replace("intent-", ""), gap["rendered_evidence"], gap_finding["id"])
            if fix:
                output["fixes"].append(fix)
    output["checks"].append(check("discoverability.rendered-comparison", "discoverability", "fail" if gap_pages else "pass" if rendered else "not_tested",
        f"Compared {len(rendered)}/{len(pages)} captured pages for task-bearing facts; {len(gap_pages)} meaningful representation gaps. Dynamic text volume alone is not a defect.", rendered,
        weight=0 if gap_pages else 1, coverage={"tested": len(rendered), "available": len(pages)}))
    malformed, markup_pages = [], []
    entities = []
    for page in pages:
        soup = BeautifulSoup(value(page, "raw_html", ""), "html.parser")
        for tag in soup.find_all("script", type=re.compile(r"application/ld\+json", re.I))[:20]:
            markup_pages.append(page)
            try:
                data = json.loads(tag.string or tag.get_text())
            except ValueError:
                malformed.append(page)
                continue
            # Syntax validity is separate from JSON-LD vocabulary/shape validity.
            # Unexpected @type values must not become a JSON parser finding.
            stack = data if isinstance(data, list) else [data]
            while stack:
                node = stack.pop()
                if not isinstance(node, dict):
                    continue
                stack.extend(node.get("@graph", []) if isinstance(node.get("@graph"), list) else [])
                kinds = node.get("@type", [])
                kinds = [kinds] if isinstance(kinds, str) else kinds
                kinds = [kind for kind in kinds if isinstance(kind, str)] if isinstance(kinds, list) else []
                if set(kinds) & {"Organization", "Corporation", "LocalBusiness", "EducationalOrganization", "CollegeOrUniversity", "NGO"} and isinstance(node.get("name"), str) and node["name"].strip():
                    entities.append({"name": node["name"], "url": value(page, "url"), "node_id": node.get("@id"), "evidence_refs": refs(page, "raw_html")})
    output["checks"].append(check("discoverability.structured-data-parse", "discoverability", "fail" if malformed else "pass" if markup_pages else "not_applicable",
        f"{len(malformed)} malformed JSON-LD block(s); {len(markup_pages)} blocks inspected. Optional markup absence is not penalized; syntactic validity does not establish truth.", markup_pages))
    if malformed:
        output["findings"].append(finding("discoverability.structured-data-parse", "discoverability", "A supplied JSON-LD block cannot be parsed",
            "The JSON parser rejected a captured application/ld+json block.", "Correct the supplied JSON syntax and confirm its facts match the visible content.", malformed, severity="low",
            evidence_refs=sorted({r for p in malformed for r in refs(p, "raw_html")})))
    title_pages = [p for p in pages if value(p, "title") or value(p, "headings")]
    unique_entities = sorted({item["name"].strip().casefold() for item in entities})
    output["checks"].append(check("discoverability.entity-context", "discoverability", "pass" if len(unique_entities) == 1 else "unknown",
        "One explicit organization name was found in markup; this is a context hint, not independent identity verification." if len(unique_entities) == 1 else
        "Entity identity requires review: multiple names may represent legitimate subsidiaries, or no explicit organization markup was provided.", pages, weight=1,
        counterevidence=["Multiple entities are not automatically a contradiction; absent optional schema is not a defect."]))
    output["metadata"].update({"entities": entities[:20], "site_type": inference, "raw_pages": len(pages), "rendered_pages": len(rendered), "title_or_heading_pages": len(title_pages),
        "citation_readiness": "Only retrieval and source clarity are assessed.", "observed_ai_citations": {"status": "not_assessed", "observations": [], "reason": "No configured provider citation collection method ran."},
        "llms_txt": "Optional ecosystem hint; no universal ranking requirement is assumed."})
    output["limitations"].append("Rendered comparison applies only to selected captured pages and tested retrieval profiles; screenshots alone do not verify factual support.")
    return output
