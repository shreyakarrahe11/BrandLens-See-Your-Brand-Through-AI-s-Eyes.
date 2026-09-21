"""
Retrieval robustness analysis.

Explicitly avoids the "every LLM uses 512-token chunks" fallacy. Instead
tests whether the same set of high-value claim keywords co-occur within a
single segment under SEVERAL different, reasonable segmentation strategies.
A claim is only flagged as "fragmentation-prone" if it fails under a
majority of the tested strategies -- one bad strategy alone doesn't
constitute a finding.
"""

from __future__ import annotations

import sys

sys.path.insert(0, __file__.rsplit("/skills/", 1)[0])
from shared.text_utils import split_sentences, split_paragraph_chunks  # noqa: E402

# High-value claim "topics": pairs of (label, required_keyword_groups).
# A claim is considered "present as a unit" in a chunk if keywords from
# BOTH groups appear in that same chunk -- i.e. the number and its subject
# are not separated by a segmentation boundary.
CLAIM_TOPICS = {
    "pricing": (["price", "pricing", "$", "cost", "fee", "\u20b9", "\u20ac", "\u00a3"], ["month", "year", "plan", "trial", "one-time", "annually"]),
    "return_policy": (["return", "refund"], ["day", "days", "window", "policy"]),
    "support_hours": (["support", "help", "customer service"], ["24/7", "hours", "monday", "weekday", "business hours"]),
    "contact": (["contact", "email", "phone", "call"], ["@", "+", "support", "sales"]),
}


def _chunks_by_sentence_window(text: str, window: int = 2) -> list[str]:
    sentences = split_sentences(text)
    return [" ".join(sentences[i:i + window]) for i in range(0, len(sentences), window)] if sentences else []


def _claim_present_as_unit(chunks: list[str], group_a: list[str], group_b: list[str]) -> bool:
    for chunk in chunks:
        lower = chunk.lower()
        if any(a.lower() in lower for a in group_a) and any(b.lower() in lower for b in group_b):
            return True
    return False


def analyze_retrieval_robustness(visible_text: str) -> dict:
    if not visible_text or len(visible_text) < 40:
        return {"claims_tested": 0, "fragmented_claims": [], "strategies_used": []}

    strategies = {
        "paragraph_~400chars": split_paragraph_chunks(visible_text, target_chars=400),
        "sentence_pairs": _chunks_by_sentence_window(visible_text, window=2),
        "sentence_window_4": _chunks_by_sentence_window(visible_text, window=4),
    }

    claims_tested = []
    fragmented_claims = []

    for label, (group_a, group_b) in CLAIM_TOPICS.items():
        # A claim is only "present" at the page level if both keyword
        # groups appear anywhere in the text at all -- otherwise this page
        # simply doesn't discuss that topic, which isn't a fragmentation
        # finding, it's a non-applicable topic.
        lower_full = visible_text.lower()
        topic_present = any(a.lower() in lower_full for a in group_a) and any(b.lower() in lower_full for b in group_b)
        if not topic_present:
            continue

        claims_tested.append(label)
        fail_count = 0
        for strat_name, chunks in strategies.items():
            if chunks and not _claim_present_as_unit(chunks, group_a, group_b):
                fail_count += 1

        if fail_count >= 2:  # majority of 3 strategies
            fragmented_claims.append({
                "claim_topic": label,
                "strategies_failed": fail_count,
                "strategies_tested": len(strategies),
            })

    return {
        "claims_tested": len(claims_tested),
        "claim_topics_present": claims_tested,
        "fragmented_claims": fragmented_claims,
        "strategies_used": list(strategies.keys()),
    }
