"""
Entity clarity analysis: does the site consistently identify who/what the
brand actually is, across pages and across the structured-data layer?

Ambiguity is scored from *combined* signals, per the brief's instruction
not to treat a single missing field (e.g. missing `sameAs`) as automatically
severe on its own.
"""

from __future__ import annotations

import re
from collections import Counter


def analyze_entity_clarity(pages: list, structured_data_summary: dict) -> dict:
    org_names = structured_data_summary.get("distinct_organization_names", [])

    # Title-tag brand-name consistency: take the shortest trailing/leading
    # token sequence common across titles as a naive brand-name proxy.
    titles = [p.title for p in pages if getattr(p, "title", "")]
    title_tail_words = Counter()
    for t in titles:
        parts = re.split(r"[-|:\u2013\u2014]", t)
        if parts:
            candidate = parts[-1].strip()
            if 1 <= len(candidate.split()) <= 4 and candidate:
                title_tail_words[candidate] += 1

    dominant_brand_candidate, dominant_count = (None, 0)
    if title_tail_words:
        dominant_brand_candidate, dominant_count = title_tail_words.most_common(1)[0]

    consistency_ratio = (dominant_count / len(titles)) if titles else 0.0

    has_sameas = any(
        "sameAs" in (block or {})
        for page in pages
        for block in (getattr(page, "structured_data", []) or [])
    )

    signals = {
        "structured_org_name_count": len(org_names),
        "structured_org_names": org_names,
        "title_brand_consistency_ratio": round(consistency_ratio, 3),
        "dominant_title_brand_candidate": dominant_brand_candidate,
        "has_sameas_links": has_sameas,
        "pages_with_titles": len(titles),
    }

    # Combined-signal ambiguity heuristic: only flag if MULTIPLE weak
    # signals stack up, not any single one.
    weak_signal_count = 0
    if len(org_names) > 1:
        weak_signal_count += 1
    if titles and consistency_ratio < 0.5:
        weak_signal_count += 1
    if not has_sameas:
        weak_signal_count += 1
    if not org_names:
        weak_signal_count += 1

    signals["ambiguity_signal_count"] = weak_signal_count
    signals["likely_ambiguous_entity"] = weak_signal_count >= 3

    return signals
