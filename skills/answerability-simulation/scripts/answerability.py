"""
For each generated question, attempt to answer it using ONLY the site's
extracted visible text -- simulating what a retrieval-grounded AI assistant
would have to work with.

Two-tier approach:
1. Deterministic baseline (always runs): keyword-overlap retrieval finds
   the best-matching sentence(s) per page; a question is SUCCESS if a
   sentence contains strong keyword overlap with the question AND a
   concrete answer-shaped token (number, price, day name, email, etc.);
   PARTIAL if related sentences exist but lack a concrete answer token;
   FAILURE if no related sentence is found at all.
2. Optional LLM refinement: if an LLM provider is configured, ask it to
   judge answerability given the SAME retrieved evidence (never given the
   raw question alone) and prefer its judgment, but always keep the
   deterministic result as a fallback and record which one was used.
"""

from __future__ import annotations

import re
import sys

sys.path.insert(0, __file__.rsplit("/skills/", 1)[0])
from shared.models import SimulationResult, AnswerResult  # noqa: E402
from shared.text_utils import split_sentences  # noqa: E402
from shared.llm_provider import LLMProvider  # noqa: E402

STOPWORDS = {
    "what", "is", "the", "does", "this", "are", "how", "can", "i", "a", "an", "to", "for",
    "of", "and", "or", "do", "you", "your", "on", "in", "with", "there", "it", "if",
}

CONCRETE_ANSWER_PATTERN = re.compile(
    r"(\$|\u20b9|\u20ac|\u00a3|\d{1,4}\s*(day|days|hour|hours|%)|@[\w.-]+\.\w+|\+?\d[\d\-\s]{6,}\d|"
    r"monday|tuesday|wednesday|thursday|friday|saturday|sunday|24/7)",
    re.I,
)


def _stem(word: str) -> str:
    """Very small, deliberately crude suffix trim -- not a real stemmer.
    Only exists to close trivial mismatches like cost/costs, plan/plans,
    offer/offers, so the deterministic baseline isn't penalized for
    surface morphology it was never trying to model semantically."""
    for suffix in ("ing", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[: -len(suffix)]
    return word


def _keywords(text: str) -> set[str]:
    words = re.findall(r"[a-zA-Z']{3,}", text.lower())
    return {_stem(w) for w in words if w not in STOPWORDS}


def _best_matching_sentences(question: str, pages: list, top_n: int = 3) -> list[dict]:
    q_keywords = _keywords(question)
    scored = []
    for page in pages:
        text = getattr(page, "visible_text_raw", "") or ""
        for sentence in split_sentences(text):
            s_keywords = _keywords(sentence)
            overlap = q_keywords & s_keywords
            if overlap:
                scored.append({
                    "url": page.url,
                    "sentence": sentence,
                    "overlap_count": len(overlap),
                    "has_concrete_answer": bool(CONCRETE_ANSWER_PATTERN.search(sentence)),
                })
    scored.sort(key=lambda x: (x["has_concrete_answer"], x["overlap_count"]), reverse=True)
    return scored[:top_n]


def _deterministic_answer(question: str, pages: list) -> dict:
    matches = _best_matching_sentences(question, pages)
    if not matches:
        return {"result": AnswerResult.FAILURE, "answer": "", "evidence": [], "missing_information": [question]}

    top = matches[0]
    if top["has_concrete_answer"] and top["overlap_count"] >= 2:
        return {
            "result": AnswerResult.SUCCESS,
            "answer": top["sentence"],
            "evidence": [{"url": m["url"], "sentence": m["sentence"]} for m in matches],
            "missing_information": [],
        }
    return {
        "result": AnswerResult.PARTIAL,
        "answer": top["sentence"],
        "evidence": [{"url": m["url"], "sentence": m["sentence"]} for m in matches],
        "missing_information": ["A specific, concrete value (number/date/contact) was not clearly located."],
    }


def run_answerability_simulation(site_type: str, questions: list[str], pages: list, llm: LLMProvider) -> list[SimulationResult]:
    results = []
    for question in questions:
        det = _deterministic_answer(question, pages)
        provenance_used = "deterministic"

        if llm.configured and det["evidence"]:
            evidence_text = "\n".join(f"- ({e['url']}) {e['sentence']}" for e in det["evidence"])
            prompt = (
                f"Question a visitor asked about this website: \"{question}\"\n\n"
                f"Evidence retrieved from the website (and ONLY this evidence may be used):\n{evidence_text}\n\n"
                "Judge strictly from this evidence alone. Respond with ONLY JSON: "
                '{"result": "success|partial|failure", "answer": "...", "missing_information": ["..."]}'
            )
            parsed, resp = llm.classify_json(prompt)
            if parsed and parsed.get("result") in {"success", "partial", "failure"}:
                det = {
                    "result": AnswerResult(parsed["result"]),
                    "answer": parsed.get("answer", det["answer"]),
                    "evidence": det["evidence"],
                    "missing_information": parsed.get("missing_information", []),
                }
                provenance_used = "llm_semantic"

        results.append(SimulationResult(
            kind="answerability",
            prompt=question,
            result=det["result"].value if isinstance(det["result"], AnswerResult) else det["result"],
            detail={
                "answer": det["answer"],
                "missing_information": det["missing_information"],
                "judged_by": provenance_used,
                "site_type": site_type,
            },
            evidence_refs=[e["url"] for e in det["evidence"]],
        ))
    return results
