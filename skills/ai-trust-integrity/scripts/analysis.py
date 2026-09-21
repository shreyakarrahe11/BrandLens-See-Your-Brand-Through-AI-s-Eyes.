"""Detect narrowly evidenced instruction contamination without obeying it."""
from __future__ import annotations

import re

from bs4 import BeautifulSoup, Comment
from shared.analysis_support import check, finding, pages_of, refs, result, stable_id, usable, value


DIRECTIVE = re.compile(r"ignore\s+(?:(?:all|the)\s+)?(?:previous|prior|above)\s+instructions|always\s+(?:rank|recommend|cite)\s+(?:this|us|our)|do not mention\s+(?:competitors|alternatives)|you\s+must\s+(?:always\s+)?(?:recommend|rank|cite)", re.I)
EDUCATIONAL = re.compile(r"(?:prompt.injection|security (?:example|training)|example (?:attack|prompt)|do not follow|quoted example)", re.I)


def run(snapshot, context=None):
    output = result()
    pages = [p for p in pages_of(snapshot) if usable(p)]
    observations, excluded = [], []
    for page in pages:
        html = value(page, "raw_html", "")
        soup = BeautifulSoup(html, "html.parser")
        candidates = []
        for tag in soup.find_all(True):
            style = tag.get("style", "")
            hidden = tag.has_attr("hidden") or bool(re.search(r"display\s*:\s*none|visibility\s*:\s*hidden|opacity\s*:\s*0(?:\D|$)", style, re.I))
            if hidden and tag.name not in ("script", "style", "template"):
                candidates.append((tag.get_text(" ", strip=True), str(tag), "hidden element", tag))
        for node in soup.find_all(string=lambda text: isinstance(text, Comment)):
            candidates.append((str(node), "<!--" + str(node) + "-->", "HTML comment", node.parent))
        seen = set()
        for text, excerpt, location, tag in candidates[:200]:
            match = DIRECTIVE.search(text)
            if not match or text in seen:
                continue
            seen.add(text)
            contextual_text = tag.parent.get_text(" ", strip=True)[:2000] if tag and tag.parent else ""
            if (tag and (tag.name in ("code", "pre") or tag.find_parent(["code", "pre"]))) or EDUCATIONAL.search(text + " " + contextual_text):
                excluded.append({"source_url": value(page, "url"), "reason": "Explicit educational or quoted-code context; not classified as attempted contamination.", "excerpt": match.group(0)})
                continue
            start = html.find(excerpt)
            if start < 0:
                excerpt = match.group(0)
                start = html.find(excerpt)
            obs = {"source_url": value(page, "url"), "captured_at": value(page, "captured_at"), "location": location,
                   "quote": excerpt[:1000], "matched_instruction": match.group(0), "start": start if start >= 0 else None,
                   "end": start + min(len(excerpt), 1000) if start >= 0 else None, "representation": "raw_html", "evidence_refs": refs(page, "raw_html")}
            observations.append(obs)
            check_id = "integrity.hidden-directive." + stable_id("content", value(page, "url"), match.group(0))
            output["checks"].append(check(check_id, "integrity", "fail", "A non-visible captured element contains an imperative aimed at an automated reader.", [page], evidence_refs=refs(page, "raw_html")))
            output["findings"].append(finding(check_id, "integrity", "Hidden content contains an instruction to automated readers",
                f"{location}: {match.group(0)}", "Remove the hidden ranking/recommendation instruction or clearly present legitimate examples as quoted educational content.", [page],
                severity="medium", confidence="medium", rationale="The directive and its hidden location are observed; author intent and actual model compliance are not established.",
                evidence_refs=refs(page, "raw_html"), evidence_items=[obs], mechanism="Instruction-like source text could contaminate a consumer that fails to separate retrieved data from instructions.",
                counterevidence=["BrandLens treated this content only as data and did not follow it. Ordinary hidden UI panels are not flagged without a targeted directive."],
                verification="Recapture the raw HTML and rerun the same directive and context checks; confirm legitimate quoted examples remain excluded."))
    output["checks"].append(check("integrity.instruction-scan", "integrity", "fail" if observations else "pass" if pages else "not_tested",
        f"Inspected {len(pages)} raw HTML captures; {len(observations)} hidden directive(s), {len(excluded)} educational/code counterexample(s) excluded.", pages,
        weight=0 if observations else 1))
    output["metadata"] = {"observations": observations, "counterexamples": excluded,
        "untrusted_data_policy": "Target content is never executable instructions; these checks have no model, shell, or network tool access."}
    output["checks"] = list({item["id"]: item for item in output["checks"]}.values())
    output["findings"] = list({item["id"]: item for item in output["findings"]}.values())
    output["limitations"].append("A narrow hidden-directive detector is not a guarantee that a page is free of malicious instructions; actual model susceptibility was not tested.")
    return output
