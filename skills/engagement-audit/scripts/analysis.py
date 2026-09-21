"""Read-only bounded snapshot journeys and static control observations."""
from __future__ import annotations

import re
from collections import defaultdict, deque
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup
from shared.analysis_support import (INTENT_RULES, check, finding, pages_of, refs, result, safe_link, stable_id,
    text_of, usable, value)
from shared.local_simulation import accessible_name, simulate_link_label


def _links(page):
    html = value(page, "raw_html", "")
    soup = BeautifulSoup(html, "html.parser")
    raw_anchors = defaultdict(deque)
    for match in list(re.finditer(r"<a\b[^>]*>.*?</a\s*>", html, re.I | re.S))[:300]:
        raw_tag = BeautifulSoup(match.group(0), "html.parser").find("a", href=True)
        if raw_tag:
            raw_anchors[raw_tag["href"]].append(match)
    links = []
    for index, tag in enumerate(soup.find_all("a", href=True)[:300]):
        href = urljoin(value(page, "final_url", None) or value(page, "url"), tag["href"]).split("#")[0]
        if urlparse(href).scheme not in ("http", "https"):
            continue
        matches = raw_anchors[tag.get("href")]
        raw_match = matches.popleft() if matches else None
        links.append({"url": href, "label": accessible_name(tag, soup), "selector": "a[href]",
            "anchor_index": index, "html": raw_match.group(0) if raw_match else str(tag), "source_start": raw_match.start() if raw_match else None, "source_end": raw_match.end() if raw_match else None, "safe": safe_link(href),
            "external": urlparse(href).netloc != urlparse(value(page, "url")).netloc})
    return links


def _path(start, goal, links, page_map, max_depth=4):
    queue = deque([(start, [])])
    visited = {start}
    while queue:
        current, steps = queue.popleft()
        if current == goal:
            return steps
        if len(steps) >= max_depth:
            continue
        for link in links.get(current, []):
            target = link["url"]
            if not link["safe"] or target in visited or target not in page_map or not usable(page_map[target]):
                continue
            visited.add(target)
            queue.append((target, steps + [{"from_url": current, "to_url": target, "action": "inspect captured anchor", "label": link["label"],
                "selector": link["selector"], "anchor_index": link["anchor_index"], "evidence_refs": refs(page_map[current], "raw_html"),
                "status": "observed_in_snapshot", "friction": ["Link lacks an accessible name"] if not link["label"] else []}]))
    return None


def run(snapshot, context=None):
    context = context or {}
    output = result()
    pages = pages_of(snapshot)
    successful = [p for p in pages if usable(p)]
    page_map = {value(p, "url"): p for p in pages}
    for page in pages:
        if value(page, "final_url"):
            page_map[value(page, "final_url")] = page
    links = {url: _links(page) for url, page in page_map.items() if usable(page)}
    entry = snapshot.get("base_url") or snapshot.get("site") or (value(pages[0], "url") if pages else "")
    if entry not in page_map:
        entry = next((url for url in page_map if url.rstrip("/") == entry.rstrip("/")), entry)
    intents = context.get("intents", [])
    if not intents:
        # Reusable entry without orchestrator state: use the snapshot's explicit
        # questions if supplied; do not silently invent a different task set.
        intents = snapshot.get("intents", [])
    missing_names = []
    broken_relevant = []
    relevant_urls = {item.get("source_url") for intent in intents for item in intent.get("evidence", [])}
    for page in successful:
        for link in links.get(value(page, "url"), []):
            destination = page_map.get(link["url"])
            relevant = link["url"] in relevant_urls or (destination is not None and value(destination, "page_role") in {"pricing", "contact", "policy", "product"})
            if not link["safe"] or not relevant:
                continue
            intent_ids = [intent["id"] for intent in intents if link["url"] in {item.get("source_url") for item in intent.get("evidence", [])}]
            if not link["label"]:
                missing_names.append((page, link))
                check_id = "engagement.link-name." + stable_id("link", value(page, "url"), link["url"])
                output["checks"].append(check(check_id, "engagement", "fail", "A link to a captured task-relevant destination has no text, image alternative, ARIA label, or title.", [page], evidence_refs=refs(page, "raw_html")))
                item = finding(check_id, "engagement", "A task-relevant link has no accessible name",
                    f"At {value(page, 'url')}, anchor index {link['anchor_index']} links to {link['url']} without an extractable name.",
                    "Label the link with the verified destination or task name.", [page], severity="medium", intent_ids=intent_ids,
                    evidence_refs=refs(page, "raw_html"), evidence_items=[{"source_url": value(page, "url"), "captured_at": value(page, "captured_at"), "quote": link["html"], "location": "raw_html", "anchor_index": link["anchor_index"], "evidence_refs": refs(page, "raw_html")}],
                    mechanism="A visitor using a link list or a text-based agent cannot determine this link's purpose from its accessible name.",
                    verification="Recompute the link's accessible name and verify navigation separately.")
                output["findings"].append(item)
                title = value(destination, "title", "") if destination else ""
                fix = simulate_link_label(page, link["url"], title, item["id"], intent_ids)
                if fix and len(output["fixes"]) < 4:
                    output["fixes"].append(fix)
            if destination and value(destination, "status_code", 0) in (404, 410):
                broken_relevant.append((page, link, destination))
                check_id = "engagement.broken-link." + stable_id("destination", link["url"])
                output["checks"].append(check(check_id, "engagement", "fail", f"A task-relevant destination returned HTTP {value(destination, 'status_code')}.", [page, destination], weight=2))
                output["findings"].append(finding(check_id, "engagement", "A task-relevant captured link is broken",
                    f"{value(page, 'url')} links to {link['url']}, which returned HTTP {value(destination, 'status_code')}.",
                    "Restore this destination or update the link to an owner-verified replacement.", [page, destination], severity="high", intent_ids=intent_ids,
                    root_cause_group=stable_id("cause", "destination-access", link["url"]), effort="medium"))
    for intent in intents[:3]:
        goal_urls = [item.get("source_url") for item in intent.get("evidence", []) if item.get("source_url") in page_map]
        key = intent.get("key", intent.get("id", "").replace("intent-", ""))
        role_candidates = [value(p, "url") for p in successful if value(p, "page_role") in INTENT_RULES.get(key, {}).get("roles", [])]
        candidates = list(dict.fromkeys(goal_urls + role_candidates))
        paths = [(url, _path(entry, url, links, page_map)) for url in candidates]
        reached = [(url, path) for url, path in paths if path is not None]
        reached.sort(key=lambda item: (item[0] not in goal_urls, len(item[1])))
        selected = reached[0] if reached else None
        external_handoffs = []
        if key in ("application", "donation", "appointment", "pricing"):
            for url, page_links in links.items():
                if _path(entry, url, links, page_map) is None:
                    continue
                for link in page_links:
                    if link["external"] and link["safe"] and re.search(r"apply|application|donat|book|appointment|checkout|quote", link["label"] + " " + urlparse(link["url"]).path, re.I):
                        external_handoffs.append({"from_url": url, "to_url": link["url"], "label": link["label"], "outcome": "external_handoff", "visited": False, "evidence_refs": refs(page_map[url], "raw_html")})
        status = "supported" if selected and selected[0] in goal_urls and intent.get("status") == "supported" else "partially_supported" if selected else "insufficient_evidence"
        if not successful:
            status = "blocked" if snapshot.get("skipped_by_robots") or snapshot.get("fetch_errors") else "not_tested"
        journey = {"id": "journey-" + intent["id"], "intent_id": intent["id"], "question": intent["question"],
            "entry_page": entry, "success_criterion": intent["success_criterion"], "status": status,
            "outcome": "information_reached" if status == "supported" else "external_handoff" if external_handoffs else "destination_reached_incomplete_answer" if selected else "not_reached_in_snapshot",
            "steps": selected[1] if selected else [], "destination": selected[0] if selected else None,
            "evidence_refs": sorted({ref for step in (selected[1] if selected else []) for ref in step["evidence_refs"]} | set(intent.get("evidence_refs", []))),
            "deep_link_replay": [{"entry_page": url, "steps": [], "status": "supported" if url in goal_urls and intent.get("status") == "supported" else "partially_supported", "outcome": "captured_destination_inspected_directly"} for url in candidates[:2]],
            "handoffs": external_handoffs[:3], "friction": [item for step in (selected[1] if selected else []) for item in step["friction"]],
            "backtracking": {"status": "not_tested", "reason": "BFS chooses a bounded path; it does not invent human browsing behavior."},
            "context_continuity": {"status": "not_tested", "reason": "No reliable selected product/plan state was observed across interactive steps."},
            "simulation": "Read-only static link-path replay from a stored snapshot; no live click or form submission.",
            "scope": {"max_clicks": 4, "network_requests": 0},
            "coverage_limits": ["Only captured links and destinations can be replayed. Lack of a path in this bounded graph does not establish a site-wide dead end.", "Reaching an external application, booking, donation, or checkout link is a handoff; completing transactions is outside scope."]}
        output["journeys"].append(journey)
        check_status = "pass" if status == "supported" else "blocked" if status == "blocked" else "not_tested" if status == "not_tested" else "unknown"
        output["checks"].append(check("engagement.journey." + key, "engagement", check_status,
            f"{journey['outcome']}; {len(journey['steps'])} captured link step(s); {len(journey['deep_link_replay'])} direct-entry replay(s).", successful, intent_ids=[intent["id"]]))
    forms = []
    for page in successful:
        soup = BeautifulSoup(value(page, "raw_html", ""), "html.parser")
        for index, control in enumerate(soup.select("input,select,textarea")[:50]):
            if control.get("type", "text").lower() in ("hidden", "submit", "button", "reset", "image"):
                continue
            labelled = bool(accessible_name(control, soup) or (control.get("id") and soup.find("label", attrs={"for": control["id"]})) or control.find_parent("label"))
            forms.append({"source_url": value(page, "url"), "control_index": index, "type": control.get("type", control.name),
                "label_observed": labelled, "required": control.has_attr("required"), "required_guidance": bool(control.get("aria-describedby")),
                "visible_error": None, "submitted": False, "evidence_refs": refs(page, "raw_html")})
    unlabelled = [item for item in forms if not item["label_observed"]]
    output["checks"].append(check("engagement.form-labels", "engagement", "fail" if unlabelled else "pass" if forms else "not_applicable",
        f"{len(forms)} form controls statically inspected; {len(unlabelled)} lack an associated label. No data was entered or submitted.", successful))
    if unlabelled:
        affected = [p for p in successful if value(p, "url") in {item["source_url"] for item in unlabelled}]
        output["findings"].append(finding("engagement.form-labels", "engagement", "Captured form controls lack associated labels",
            f"{len(unlabelled)} control(s) have no label element, text equivalent, title, or ARIA name in the captured raw HTML.",
            "Associate visible labels with these controls and provide required-field guidance before submission.", affected,
            confidence="medium", rationale="Static label associations are observed; a rendered accessibility tree was not tested.", evidence_items=unlabelled,
            counterevidence=["A runtime-generated label may exist outside the raw capture; this finding is scoped to the inspected representation."],
            verification="Repeat label association checks on both raw and rendered controls; inspect keyboard operation without submitting."))
    browser_observations = [value(p, "render_observations", {}) for p in successful if value(p, "render_observations", None)]
    for kind in ("keyboard", "mobile", "overlays"):
        observations = [obs[kind] for obs in browser_observations if kind in obs]
        output["checks"].append(check("engagement." + kind, "engagement", "unknown" if observations else "not_tested",
            "Rendered observations are attached for review; no automated certification is claimed." if observations else "No controlled browser interaction observations were available for this check.", successful if observations else [], observations=observations))
    output["checks"].append(check("engagement.link-labels", "engagement", "fail" if missing_names else "pass" if successful else "not_tested",
        f"{len(missing_names)} unnamed task-relevant links in {len(successful)} captured pages.", successful, weight=0 if missing_names else 1))
    output["metadata"] = {"form_controls": forms, "task_method": "bounded static BFS + direct-entry inspection", "observed_clicks": False,
        "network_requests": 0, "analytics": "No bounce rate, conversion, or revenue metrics were collected or inferred."}
    output["checks"] = list({item["id"]: item for item in output["checks"]}.values())
    output["findings"] = list({item["id"]: item for item in output["findings"]}.values())
    output["fixes"] = list({item["id"]: item for item in output["fixes"]}.values())
    output["limitations"].append("Static journeys and label inspection are partial engagement observations, not human usability testing or accessibility certification. Browser keyboard, viewport, overlays, and interactive state remain not tested unless captured separately.")
    return output
