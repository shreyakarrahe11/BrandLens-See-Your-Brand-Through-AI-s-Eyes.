"""
Detects genuine contradictions: two claims of the SAME attribute, from
DIFFERENT pages, with DIFFERENT normalized values. Deliberately strict --
only exact-attribute mismatches count, so this never accuses a site of
contradiction based on loose semantic similarity.
"""

from __future__ import annotations

from collections import defaultdict


def find_contradictions(claims: list) -> list[dict]:
    by_attribute: dict[str, list] = defaultdict(list)
    for c in claims:
        by_attribute[c.attribute].append(c)

    contradictions = []
    for attribute, claim_list in by_attribute.items():
        distinct_values = {}
        for c in claim_list:
            distinct_values.setdefault(c.value, []).append(c)
        if len(distinct_values) > 1:
            contradictions.append({
                "attribute": attribute,
                "conflicting_values": {
                    value: [{"url": c.source_url, "claim_id": c.claim_id} for c in cs]
                    for value, cs in distinct_values.items()
                },
            })
    return contradictions
