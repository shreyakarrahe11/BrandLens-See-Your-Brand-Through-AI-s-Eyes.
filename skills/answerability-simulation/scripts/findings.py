from __future__ import annotations

import sys

sys.path.insert(0, __file__.rsplit("/skills/", 1)[0])
from shared.models import Finding, EvidenceItem, Severity, Provenance, Recommendation  # noqa: E402
from shared.llm_provider import LLMProvider  # noqa: E402

from intent_generator import classify_site_type, generate_questions  # noqa: E402
from answerability import run_answerability_simulation  # noqa: E402


def build_answerability_findings(crawl_result: dict) -> tuple[list[Finding], list, dict]:
    pages = [p for p in crawl_result["pages"] if p.status_code < 400 and p.visible_text_raw]
    combined_text = " ".join(p.visible_text_raw for p in pages)[:20000]

    classification = classify_site_type(combined_text)
    questions = generate_questions(classification["site_type"])

    llm = LLMProvider()
    sim_results = run_answerability_simulation(classification["site_type"], questions, pages, llm)

    findings: list[Finding] = []
    counter = 1
    failures = [r for r in sim_results if r.result == "failure"]
    partials = [r for r in sim_results if r.result == "partial"]

    if failures:
        questions_list = "; ".join(f'"{r.prompt}"' for r in failures)
        findings.append(Finding(
            id=f"ANSW-{counter:03d}",
            title=f"{len(failures)} realistic visitor question(s) could not be answered from site evidence",
            severity=Severity.HIGH if len(failures) >= 2 else Severity.MEDIUM,
            confidence=0.7,
            category="answerability",
            evidence=f"For a site classified as '{classification['site_type']}' (confidence {classification['confidence']}), no supporting text was found for: {questions_list}.",
            evidence_items=[EvidenceItem(
                source_url=crawl_result["base_url"], evidence_type="answerability_failure",
                location="site-wide", observed_value=questions_list,
                provenance=Provenance.SIMULATION, confidence=0.7,
            )],
            impact="An AI assistant retrieving from this site would be unable to answer these realistic user questions, reducing the chance the brand is cited as a useful source.",
            affected_pages=[crawl_result["base_url"]],
            suggested_action=Recommendation(
                summary="Add clear, self-contained, plain-text content directly answering each of these unanswered questions.",
                priority="high",
                why="These are realistic questions for this site type; failing to answer them means missed AI-assistant citations and missed visitor conversions alike.",
                implementation_guidance="Add or expand FAQ/policy/about content with direct, concrete answers (specific numbers, dates, contact details) rather than vague marketing language.",
                verification="Re-run the answerability simulation and confirm these questions now resolve to 'success' or at least 'partial'.",
            ),
        ))
        counter += 1

    if partials:
        questions_list = "; ".join(f'"{r.prompt}"' for r in partials)
        findings.append(Finding(
            id=f"ANSW-{counter:03d}",
            title=f"{len(partials)} question(s) have related content but lack a concrete, quotable answer",
            severity=Severity.MEDIUM,
            confidence=0.55,
            category="answerability",
            evidence=f"Related text was found but without a concrete value (number/date/contact) for: {questions_list}.",
            evidence_items=[EvidenceItem(
                source_url=crawl_result["base_url"], evidence_type="answerability_partial",
                location="site-wide", observed_value=questions_list,
                provenance=Provenance.SIMULATION, confidence=0.55,
            )],
            impact="Vague coverage of a topic increases the chance an AI assistant paraphrases imprecisely or omits the detail rather than citing it confidently.",
            affected_pages=[crawl_result["base_url"]],
            suggested_action=Recommendation(
                summary="Make existing content on these topics more concrete and quotable (add exact numbers, dates, or contact details).",
                priority="medium",
                why="Concrete, self-contained facts are more likely to be extracted and cited accurately than vague prose.",
                implementation_guidance="Rewrite ambiguous statements (e.g. 'reasonable return window') as concrete ones (e.g. '30-day return window').",
                verification="Re-run the answerability simulation and confirm these questions move to 'success'.",
            ),
        ))
        counter += 1

    dimension_meta = {
        "site_type_classification": classification,
        "questions_asked": len(sim_results),
        "success_count": len([r for r in sim_results if r.result == "success"]),
        "partial_count": len(partials),
        "failure_count": len(failures),
    }
    return findings, sim_results, dimension_meta
