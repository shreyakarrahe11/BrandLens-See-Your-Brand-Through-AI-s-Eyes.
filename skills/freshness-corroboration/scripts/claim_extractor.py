"""
Deterministic extraction of a bounded set of factual claim types that are
common across most brand websites and where contradictions are both
meaningful and cheaply detectable: support hours, return/refund windows,
prices, and last-updated/copyright dates. This is intentionally NOT an
open-ended NLP claim extractor -- it targets a small, high-value set with
precise regexes so results are reproducible and explainable, per the
"deterministic where possible" rule.
"""

from __future__ import annotations

import re
import sys
from datetime import datetime

sys.path.insert(0, __file__.rsplit("/skills/", 1)[0])
from shared.models import Claim  # noqa: E402

SUPPORT_HOURS_PATTERNS = [
    (re.compile(r"24\s*/\s*7", re.I), "24/7"),
    (re.compile(r"24\s*hours?\s*(a\s*day)?", re.I), "24 hours"),
    (re.compile(r"monday\s*(-|to|through)\s*friday", re.I), "monday-friday"),
    (re.compile(r"(business|working)\s+hours", re.I), "business_hours"),
    (re.compile(r"\bmon[-\u2013]fri\b", re.I), "monday-friday"),
    (re.compile(r"\bweekdays?\s+only\b", re.I), "weekdays_only"),
]

RETURN_WINDOW_PATTERN = re.compile(r"(\d{1,3})\s*[-\u2013]?\s*day(s)?\b[^.]{0,40}(return|refund)", re.I)
RETURN_WINDOW_PATTERN_REVERSE = re.compile(r"(return|refund)[^.]{0,40}?(\d{1,3})\s*[-\u2013]?\s*day", re.I)

PRICE_PATTERN = re.compile(r"([$\u20b9\u20ac\u00a3])\s?(\d{1,3}(?:[,.]\d{3})*(?:\.\d{1,2})?)\s*(/\s*(mo|month|yr|year))?", re.I)

COPYRIGHT_YEAR_PATTERN = re.compile(r"(?:\u00a9|copyright)\s*(?:\d{4}\s*[-\u2013]\s*)?(\d{4})", re.I)


def extract_claims(pages: list) -> list[Claim]:
    claims: list[Claim] = []
    counter = 1

    for page in pages:
        text = getattr(page, "visible_text_raw", "") or ""
        if not text:
            continue

        for pattern, label in SUPPORT_HOURS_PATTERNS:
            m = pattern.search(text)
            if m:
                claims.append(Claim(
                    claim_id=f"CLAIM-{counter:04d}", entity="brand", attribute="support_hours",
                    value=label, source_url=page.url, location="visible_text",
                ))
                counter += 1
                break  # one support-hours claim per page is enough signal

        m = RETURN_WINDOW_PATTERN.search(text) or RETURN_WINDOW_PATTERN_REVERSE.search(text)
        if m:
            days = next((g for g in m.groups() if g and g.isdigit()), None)
            if days:
                claims.append(Claim(
                    claim_id=f"CLAIM-{counter:04d}", entity="brand", attribute="return_window_days",
                    value=days, source_url=page.url, location="visible_text",
                ))
                counter += 1

        m = COPYRIGHT_YEAR_PATTERN.search(text)
        if m:
            claims.append(Claim(
                claim_id=f"CLAIM-{counter:04d}", entity="brand", attribute="copyright_year",
                value=m.group(1), source_url=page.url, location="visible_text",
            ))
            counter += 1

    return claims


def freshness_signal(claims: list[Claim]) -> dict:
    """Diagnostic only -- flags a POSSIBLY stale-looking copyright year,
    never asserts staleness as fact (a site can be current with an old
    copyright notice, or vice versa)."""
    current_year = datetime.now().year
    copyright_claims = [c for c in claims if c.attribute == "copyright_year"]
    stale_candidates = [c for c in copyright_claims if c.value.isdigit() and current_year - int(c.value) >= 2]
    return {
        "copyright_years_found": sorted(set(c.value for c in copyright_claims)),
        "possible_stale_copyright_pages": [c.source_url for c in stale_candidates],
    }
