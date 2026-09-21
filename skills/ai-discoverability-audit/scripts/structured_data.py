"""
Structured-data (JSON-LD / schema.org) analysis.

Deliberately does NOT treat "no JSON-LD" as automatically severe. It
instead reports what schema types exist, what commonly-expected fields are
missing from the types that ARE present, and leaves the "does this actually
matter" judgment to the false-positive guard in findings.py, which checks
whether the same facts are otherwise available in plain visible text.
"""

from __future__ import annotations

from typing import Any

# Minimal set of "expected" fields per common schema.org type, used only as
# a diagnostic checklist -- not a pass/fail gate on its own.
EXPECTED_FIELDS = {
    "Organization": ["name", "url"],
    "Product": ["name", "offers"],
    "Offer": ["price", "priceCurrency"],
    "FAQPage": ["mainEntity"],
    "Article": ["headline", "datePublished"],
    "LocalBusiness": ["name", "address"],
}


def analyze_structured_data(pages: list) -> dict:
    type_counts: dict[str, int] = {}
    pages_with_any_structured_data = 0
    missing_field_reports: list[dict[str, Any]] = []
    all_org_names: set[str] = set()

    for page in pages:
        blocks = getattr(page, "structured_data", []) or []
        if blocks:
            pages_with_any_structured_data += 1
        for block in blocks:
            schema_type = block.get("@type")
            types = schema_type if isinstance(schema_type, list) else [schema_type] if schema_type else []
            for t in types:
                if not t:
                    continue
                type_counts[t] = type_counts.get(t, 0) + 1
                if t in EXPECTED_FIELDS:
                    missing = [f for f in EXPECTED_FIELDS[t] if f not in block]
                    if missing:
                        missing_field_reports.append({
                            "url": page.url, "type": t, "missing_fields": missing,
                        })
                if t == "Organization" and block.get("name"):
                    all_org_names.add(block["name"].strip())

    return {
        "total_pages": len(pages),
        "pages_with_structured_data": pages_with_any_structured_data,
        "structured_data_coverage_ratio": round(pages_with_any_structured_data / len(pages), 3) if pages else 0.0,
        "type_counts": type_counts,
        "missing_field_reports": missing_field_reports,
        "distinct_organization_names": sorted(all_org_names),
    }
