"""Reusable bounded answerability specialist; no network or model dependency."""
from __future__ import annotations

import re

from shared.analysis_support import (INTENT_RULES, SITE_INTENTS, check, chunks, finding, infer_site_type,
    pages_of, quote, result, scope_limited, stable_id, supported_facts, text_of, usable, value)


def _retrieve(key, pages, strategy, variant, rendered=False):
    rule = INTENT_RULES[key]
    candidates = []
    # Two paraphrases are actually searched, using their own lexical terms.
    terms = {term.lower() for term in re.findall(r"[A-Za-z]{4,}", variant)} - {"what", "which", "does", "this", "with", "from", "have", "where", "visitor", "their"}
    for page in pages:
        for excerpt in chunks(text_of(page, rendered), strategy):
            if not re.search(rule["topic"], excerpt, re.I):
                continue
            lexical = sum(term in excerpt.lower() for term in terms)
            facts = supported_facts(key, excerpt)
            candidates.append((len(facts), lexical, page, excerpt, facts))
    candidates.sort(key=lambda item: (-item[0], -item[1], value(item[2], "url"), item[3]))
    retrieved = candidates[:3]
    all_facts = {fact for item in retrieved for fact in item[4]}
    required = [label for label, _ in rule["facts"]]
    status = "supported" if set(required).issubset(all_facts) else "partially_supported" if all_facts else "insufficient_evidence"
    evidence = []
    for _, _, page, excerpt, facts in retrieved:
        if facts:
            evidence.append(quote(page, excerpt, rendered) | {"supports": facts, "support_method": "explicit relationship rule v1; extractive answer only"})
    return {"status": status, "supported_facts": sorted(all_facts), "missing_facts": [fact for fact in required if fact not in all_facts],
            "evidence": evidence, "answer": " ".join(dict.fromkeys(item["quote"] for item in evidence)),
            "candidate_count": len(candidates), "retrieved_count": len(retrieved)}



def _recommendation(key, missing, pages, failure_reason):
    if failure_reason == "retrieval_failure":
        return "Review the auditor's retrieval ranking: the exhaustive rule scan found support that the selected excerpts missed. Retest retrieval before recommending website changes."
    destinations = ", ".join(sorted({value(page, "url") for page in pages})[:3]) or "an owner-confirmed authoritative page"
    required = "; ".join(missing) or "the conflicting facts after owner review"
    guidance = ("For public plans, state the verified plan name, amount, currency and billing interval together; if quote-based, give the actual route to request a quote. "
                if key == "pricing" else "Keep each verified answer and its applicable conditions together as extractable text. ")
    return (f"Review {destinations}. Confirm with the owner: {required}. " + guidance +
            f"Link the authoritative answer from relevant navigation and rerun the {key} intent with the same capture scope. Do not invent missing business facts.")


def run(snapshot, context=None):
    context = context or {}
    output = result()
    inference = infer_site_type(snapshot, context.get("site_type"))
    output["metadata"]["site_type"] = inference
    output["metadata"]["method"] = "Deterministic extractive simulation, narrow disclosed support rules v1; no AI provider was queried."
    all_pages = pages_of(snapshot)
    pages = [page for page in all_pages if usable(page)]
    entry = snapshot.get("base_url") or snapshot.get("site") or (value(all_pages[0], "url") if all_pages else "")
    for key in SITE_INTENTS[inference["value"]][:3]:
        rule = INTENT_RULES[key]
        configurations = []
        for paraphrase_index, paraphrase in enumerate(rule["paraphrases"]):
            for strategy in ("sentences", "overlapping_480_chars"):
                observed = _retrieve(key, pages, strategy, paraphrase)
                configurations.append({"id": f"p{paraphrase_index + 1}-{strategy}", "question": paraphrase,
                    "segmentation": strategy, "retrieval_profile": "raw_html_text", "status": observed["status"],
                    "supported_facts": observed["supported_facts"], "missing_facts": observed["missing_facts"],
                    "retrieved_count": observed["retrieved_count"], "evidence": observed["evidence"]})
        primary = _retrieve(key, pages, "sentences", rule["question"])
        related_pages = [p for p in pages if value(p, "page_role") in rule["roles"] or re.search(rule["topic"], text_of(p), re.I)]
        status = primary["status"]
        failure_reason = None
        conflicting_claims = [claim for claim in context.get("claims", []) if claim.get("status") == "conflicting" and key == "pricing" and claim.get("source_url") in {item["source_url"] for item in primary["evidence"]}]
        if conflicting_claims:
            status = "conflicting"
            failure_reason = "conflicting_evidence"
        if not pages:
            status = "blocked" if snapshot.get("skipped_by_robots") or snapshot.get("fetch_errors") else "not_tested"
            failure_reason = "access_failure" if status == "blocked" else "no_capture"
        elif status not in ("supported", "conflicting"):
            if not related_pages:
                failure_reason = "coverage_limited" if scope_limited(snapshot) else "not_found_in_snapshot"
            elif primary["candidate_count"] and not primary["supported_facts"]:
                failure_reason = "required_fact_not_established"
            else:
                failure_reason = "partial_fact_support"
        # An exhaustive rule scan distinguishes a candidate ranking miss from
        # rule-limited missing support. It cannot prove absence on the live site.
        exhaustive = {fact for p in pages for excerpt in chunks(text_of(p), "sentences") for fact in supported_facts(key, excerpt)}
        if set(label for label, _ in rule["facts"]).issubset(exhaustive) and status not in ("supported", "conflicting"):
            failure_reason = "retrieval_failure"
        intent_id = "intent-" + key
        success_count = sum(c["status"] == "supported" for c in configurations)
        limits = ["Answers are verbatim excerpts passing disclosed relationship rules; broad semantic entailment is not claimed.",
                  "An unanswered question establishes a tested retrieval limit, not that the fact is absent from the entire site."]
        if scope_limited(snapshot):
            limits.append("Robots, access, cancellation, or budget limits constrained this snapshot.")
        intent = {"id": intent_id, "key": key, "question": rule["question"], "entry_page": entry,
            "success_criterion": "Locate " + "; and ".join(label for label, _ in rule["facts"]),
            "required_facts": [label for label, _ in rule["facts"]], "importance": rule["importance"],
            "persona": "first-time visitor", "context": {"device": "desktop", "history": "none; explicit simulation input", "language": "English rule coverage"},
            "status": status, "answer": primary["answer"] if status in ("supported", "partially_supported") else "",
            "evidence": primary["evidence"], "evidence_refs": sorted({ref for item in primary["evidence"] for ref in item["evidence_refs"]}),
            "missing_facts": primary["missing_facts"], "missing_information": primary["missing_facts"],
            "failure_reason": failure_reason, "recommendation": _recommendation(key, primary["missing_facts"], related_pages, failure_reason) if status != "supported" else "Keep the supported facts and reachable source available.",
            "sensitivity": {"supported": success_count, "tested": len(configurations), "numerator": success_count, "denominator": len(configurations), "configurations": configurations},
            "context_variants": [{"persona": "first-time visitor", "device": "desktop", "status": status, "method": "raw text retrieval"},
                {"persona": "returning visitor", "device": "desktop", "status": status, "method": "same public evidence; no private visitor history"}],
            "coverage_limits": limits}
        rendered_pages = [p for p in pages if value(p, "rendering_available") and text_of(p, True)]
        rendered_observed = _retrieve(key, rendered_pages, "sentences", rule["question"], rendered=True) if rendered_pages else None
        intent["rendered_profile"] = ({"status": rendered_observed["status"], "evidence": rendered_observed["evidence"], "pages_tested": len(rendered_pages)} if rendered_observed else {"status": "not_tested", "pages_tested": 0})
        output["intents"].append(intent)
        check_status = "pass" if status == "supported" else "blocked" if status == "blocked" else "not_tested" if status == "not_tested" else "fail" if related_pages else "unknown"
        if failure_reason == "retrieval_failure":
            check_status = "unknown"
            limits.append("The auditor missed support present in its own exhaustive rule scan; no website defect is established.")
        check_id = "answerability." + key
        output["checks"].append(check(check_id, "answerability", check_status,
            f"{success_count}/{len(configurations)} raw-text paraphrase/segmentation configurations supported all required facts. {failure_reason or 'Exact source excerpts support the extractive answer.'}", related_pages, weight=2 if rule["importance"] == "high" else 1,
            intent_ids=[intent_id], applicability="Selected for the observed or user-selected site type.", coverage_limits=limits))
        if check_status == "fail" and status != "conflicting":
            output["findings"].append(finding(check_id, "answerability", "Tested answer is incomplete: " + key,
                f"On the {len(related_pages)} relevant captured page(s), the raw-text retrieval profile did not establish: {'; '.join(primary['missing_facts'])}. The entire live website was not exhaustively inspected.",
                intent["recommendation"], related_pages, confidence="medium", rationale="Missing support is established for this finite retrieval suite; website-wide absence is not established.",
                intent_ids=[intent_id], evidence_items=primary["evidence"], mechanism="The tested evidence cannot supply all facts required for this task.",
                root_cause_group=stable_id("cause", "answer-facts", key, *(value(p, "url") for p in related_pages)),
                verification="Re-run this intent with the same two paraphrases, two segmentation strategies, page budget, and extraction profile."))
        if primary["missing_facts"] and failure_reason != "retrieval_failure":
            output["recommendations"].append({"id": "recommendation-" + intent_id, "intent_ids": [intent_id], "kind": "owner_input",
                "summary": "Make the " + key + " answer explicit where appropriate to this site's business model.",
                "priority": "medium", "mechanism": "A concise source passage can supply the facts the tested intent could not retrieve.",
                "evidence_refs": intent["evidence_refs"], "assumptions": ["The owner confirms this intent is relevant.", "Missing business facts require owner input; no prices, policies, or eligibility rules are invented."],
                "implementation": intent["recommendation"], "verification": "Repeat the recorded configurations; inspect exact supporting quotes.",
                "simulation_status": "not_simulated", "reason": "Unknown business facts cannot be credibly synthesized into a fix."})
    output["limitations"].extend(["English, rule-based extractive intent tests; unsupported phrasing can be a rule miss. No AI-provider citation or personalized behavior was measured."])
    return output
