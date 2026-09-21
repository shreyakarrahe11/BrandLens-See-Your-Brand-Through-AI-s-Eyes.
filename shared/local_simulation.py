"""Static, isolated local verification. No browser, execution, or network I/O.

Only supported link-label edits are modeled. A hash identifies captured bytes;
it is not a statement about the truth of a website's claims.
"""
from __future__ import annotations

import difflib
import hashlib
import html
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from shared.analysis_support import INTENT_RULES, refs, stable_id, supported_facts, value
from shared.text_utils import extract_visible_text


def accessible_name(tag, soup):
    if tag.get("aria-label", "").strip():
        return tag["aria-label"].strip()
    labelled = [soup.find(id=ident) for ident in tag.get("aria-labelledby", "").split()]
    labels = " ".join(node.get_text(" ", strip=True) for node in labelled if node)
    if labels:
        return labels
    text = tag.get_text(" ", strip=True)
    alt = " ".join(image.get("alt", "").strip() for image in tag.find_all("img"))
    return " ".join(item for item in (text, alt, tag.get("title", "").strip()) if item)


def _observe(fragment):
    soup = BeautifulSoup(fragment, "html.parser")
    links = soup.find_all("a", href=True)
    return {"check_id": "engagement.link-accessible-name", "status": "pass" if links and all(accessible_name(tag, soup) for tag in links) else "fail",
        "links_tested": len(links), "named_links": sum(bool(accessible_name(tag, soup)) for tag in links),
        "observed_names": [accessible_name(tag, soup) for tag in links], "hrefs": [tag.get("href") for tag in links],
        "forms": len(soup.find_all("form")), "scripts": [str(tag) for tag in soup.find_all("script")]}


def simulate_link_label(page, destination_url, destination_title, finding_id, intent_ids=()):
    """Use the already captured destination title; never invent business facts."""
    source = value(page, "raw_html", "")
    full_soup = BeautifulSoup(source, "html.parser")
    if not destination_title or len(destination_title) > 180:
        return None
    for match in re.finditer(r"<a\b[^>]*>.*?</a\s*>", source, re.I | re.S):
        before = match.group(0)
        soup = BeautifulSoup(before, "html.parser")
        tag = soup.find("a", href=True)
        if tag is None or urljoin(value(page, "url"), tag["href"]).split("#")[0] != destination_url.split("#")[0]:
            continue
        if accessible_name(tag, full_soup):
            continue
        # Do not replace an existing empty aria-label with a duplicate attribute.
        opening = before[:before.find(">") + 1]
        opening = re.sub(r"\s+aria-label\s*=\s*(?:\"[^\"]*\"|'[^']*'|[^\s>]+)", "", opening, flags=re.I)
        opening = opening[:-1] + ' aria-label="' + html.escape(destination_title, quote=True) + '">'
        after = opening + before[before.find(">") + 1:]
        before_observed, after_observed = _observe(before), _observe(after)
        regressions = []
        for field in ("hrefs", "forms", "scripts", "links_tested"):
            if before_observed[field] != after_observed[field]:
                regressions.append(field + " changed")
        fixture_before = '<!doctype html><html><head><meta http-equiv="Content-Security-Policy" content="default-src \'none\'"></head><body>' + before + '</body></html>'
        fixture_after = fixture_before.replace(before, after, 1)
        fix_id = stable_id("fix", finding_id, destination_url)
        return {"id": fix_id, "label": "Local simulation", "kind": "link_accessible_name", "status": "completed",
            "finding_ids": [finding_id], "intent_ids": list(intent_ids), "source_url": value(page, "url"),
            "evidence_refs": refs(page, "raw_html"), "summary": "Give the link an accessible name using its captured destination title.",
            "proposed_diff": "".join(difflib.unified_diff(before.splitlines(keepends=True), after.splitlines(keepends=True), fromfile="captured-link.html", tofile="proposed-link.html", lineterm="\n")),
            "source_offsets": {"start": match.start(), "end": match.end()}, "before": before, "after": after,
            "assumptions": ["The owner confirms the destination title accurately describes this link's purpose.", "The isolated fragment models this link's accessible name only."],
            "test": {"id": "engagement.link-accessible-name", "settings": {"parser": "BeautifulSoup html.parser", "network": "disabled; no networking API is called", "script_execution": "disabled", "scope": "captured anchor fragment"},
                "before": before_observed, "after": after_observed, "regressions": regressions,
                "outcome": "improved" if before_observed["status"] == "fail" and after_observed["status"] == "pass" and not regressions else "no_verified_improvement"},
            "fixtures": {"before_html": fixture_before, "after_html": fixture_after,
                "before_sha256": hashlib.sha256(fixture_before.encode()).hexdigest(), "after_sha256": hashlib.sha256(fixture_after.encode()).hexdigest()},
            "limitations": ["This does not test live navigation, assistive technology, CSS visibility, keyboard focus, server rendering, robots rules, or conversion behavior.",
                "No live-site edit, publish, form submission, or external request is performed."]}
    return None


def simulate_text_equivalent(page, intent_key, rendered_evidence, finding_id):
    """Test known rendered facts as text in a static copy, never live SSR."""
    source = value(page, "raw_html", "")
    if len(source.encode("utf-8")) > 400000 or not rendered_evidence:
        return None
    required = {label for label, _ in INTENT_RULES[intent_key]["facts"]}
    excerpts = list(dict.fromkeys(item["quote"] for item in rendered_evidence))[:2]
    rendered_text = value(page, "visible_text_rendered", "") or ""
    if any(excerpt not in rendered_text for excerpt in excerpts):
        return None
    # The copy contains only source facts. Escaping keeps any target-provided
    # markup or instruction-like text inert as visible data.
    addition = '\n<section aria-label="' + html.escape(intent_key.title() + " information", quote=True) + '">\n' + "\n".join("<p>" + html.escape(excerpt) + "</p>" for excerpt in excerpts) + "\n</section>\n"
    closing = re.search(r"</body\s*>", source, re.I)
    offset = closing.start() if closing else len(source)
    after = source[:offset] + addition + source[offset:]
    def observe(markup):
        soup = BeautifulSoup(markup, "html.parser")
        text = extract_visible_text(soup)
        facts = set(supported_facts(intent_key, text))
        return {"check_id": "answerability." + intent_key, "status": "pass" if required.issubset(facts) else "fail",
            "supported_facts": sorted(facts), "missing_facts": sorted(required - facts),
            "hrefs": [tag.get("href") for tag in soup.find_all("a", href=True)], "scripts": [str(tag) for tag in soup.find_all("script")],
            "forms": len(soup.find_all("form"))}
    before_observed, after_observed = observe(source), observe(after)
    regressions = [field + " changed" for field in ("hrefs", "scripts", "forms") if before_observed[field] != after_observed[field]]
    if not set(before_observed["supported_facts"]).issubset(after_observed["supported_facts"]):
        regressions.append("Previously supported intent facts were lost")
    before_snippet = source[max(0, offset - 90):min(len(source), offset + 50)]
    snippet_insert = min(90, offset)
    after_snippet = before_snippet[:snippet_insert] + addition + before_snippet[snippet_insert:]
    return {"id": stable_id("fix", finding_id, intent_key), "label": "Local simulation", "kind": "known_text_equivalent", "status": "completed",
        "finding_ids": [finding_id], "intent_ids": ["intent-" + intent_key], "source_url": value(page, "url"),
        "evidence_refs": sorted(set(refs(page, "raw_html") + refs(page, "rendered_text"))),
        "summary": "Expose the already captured rendered " + intent_key + " facts as an HTML text equivalent.",
        "proposed_diff": "".join(difflib.unified_diff(before_snippet.splitlines(keepends=True), after_snippet.splitlines(keepends=True), fromfile="captured-page.html", tofile="proposed-page.html", lineterm="\n")),
        "source_offsets": {"insertion": offset}, "before": before_snippet, "after": after_snippet, "known_source_evidence": rendered_evidence,
        "assumptions": ["The captured rendered facts are the owner-approved content; BrandLens has not verified their business truth.", "The owner chooses the correct live publishing/server implementation; this test only changes a static local copy."],
        "test": {"id": "answerability." + intent_key, "settings": {"parser": "BeautifulSoup html.parser + extract_visible_text", "support_rules": "shared.analysis_support.supported_facts v1", "network": "disabled; static parser only", "script_execution": "disabled", "scope": "isolated captured HTML copy"},
            "before": before_observed, "after": after_observed, "regressions": regressions,
            "outcome": "improved" if before_observed["status"] == "fail" and after_observed["status"] == "pass" and not regressions else "no_verified_improvement"},
        "fixtures": {"before_html": source, "after_html": after, "before_sha256": hashlib.sha256(source.encode()).hexdigest(), "after_sha256": hashlib.sha256(after.encode()).hexdigest()},
        "limitations": ["Only the recorded raw-text fact test was repeated on local HTML. This does not verify live server rendering, robots rules, navigation, styling, or infrastructure.", "No deployment, search ranking, AI citation, conversion, or live website change is claimed."]}
