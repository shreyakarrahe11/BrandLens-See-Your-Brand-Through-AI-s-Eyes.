"""Conservative contextual claims; unavailable independent search is explicit."""
from __future__ import annotations

import re
from collections import defaultdict
from bs4 import BeautifulSoup

from shared.analysis_support import check, chunks, finding, pages_of, quote, refs, result, stable_id, text_of, usable, value


PRICE_SENTENCE = re.compile(
    r"(?P<entity>[A-Z][A-Za-z0-9&.-]*(?:\s+[A-Z][A-Za-z0-9&.-]*){0,3})\s+"
    r"(?P<plan>[A-Z][A-Za-z0-9-]*)\s+plan\s+(?:costs?|is priced at)\s+"
    r"(?P<currency>USD|EUR|GBP|INR)\s*(?P<price>\d+(?:\.\d+)?)\s+per\s+"
    r"(?P<period>month|year|seat|user|hour)\s+for\s+(?P<region>[A-Z]{2})\s+customers\s+"
    r"(?:during|in)\s+(?P<year>20\d{2})\b")


def _claims(snapshot):
    claims = []
    for page in pages_of(snapshot):
        if not usable(page):
            continue
        soup = BeautifulSoup(value(page, "raw_html", ""), "html.parser")
        blocks = [re.sub(r"\s+", " ", tag.get_text(" ", strip=True)) for tag in soup.find_all(["p", "li", "dd", "td"])[:200]]
        source_text = text_of(page)
        segments = [block for block in blocks if block in source_text] or chunks(source_text, "sentences")
        for sentence in segments:
            for match in PRICE_SENTENCE.finditer(sentence):
                fields = match.groupdict()
                item = quote(page, match.group(0))
                claims.append({"id": stable_id("claim", value(page, "url"), item["quote"]), "attribute": "plan_price",
                    "entity": fields["entity"], "product": fields["entity"], "plan": fields["plan"], "region": fields["region"],
                    "time": fields["year"], "units": fields["currency"] + "/" + fields["period"], "qualifiers": "public stated plan price",
                    "value": fields["price"], "status": "uncorroborated", "source_url": value(page, "url"),
                    "source_date": fields["year"], "evidence": item, "evidence_refs": item["evidence_refs"], "retrieval_method": "captured raw text", "_page": page})
            # Record dates as context only. Old publication dates and missing
            # dates never imply that an otherwise valid claim is stale.
            if re.search(r"\b(?:updated|published|effective|valid from)\b", sentence, re.I):
                dates = re.findall(r"\b20\d{2}-\d{2}-\d{2}\b", sentence)
                for date in dates[:2]:
                    item = quote(page, sentence)
                    claims.append({"id": stable_id("claim", value(page, "url"), sentence, date), "attribute": "stated_date",
                        "value": date, "status": "uncorroborated", "source_url": value(page, "url"), "source_date": date,
                        "evidence": item, "evidence_refs": item["evidence_refs"], "retrieval_method": "captured raw text", "_page": page})
            if len(claims) >= 24:
                return claims
    return claims


def run(snapshot, context=None):
    output = result()
    claims = _claims(snapshot)
    groups = defaultdict(list)
    for claim in claims:
        if claim["attribute"] == "plan_price":
            context_key = tuple(claim[field].casefold() for field in ("entity", "product", "plan", "region", "time", "units", "qualifiers"))
            groups[context_key].append(claim)
    comparisons, conflicts = 0, []
    for group in groups.values():
        distinct_sources = {claim["source_url"] for claim in group}
        if len(distinct_sources) < 2:
            continue
        comparisons += 1
        amounts = {float(claim["value"]) for claim in group}
        for claim in group:
            claim["status"] = "conflicting" if len(amounts) > 1 else "internally_consistent"
        if len(amounts) < 2:
            continue
        conflicts.append(group)
        first = group[0]
        check_id = "freshness.plan-price." + stable_id("context", first["entity"], first["plan"], first["region"], first["time"], first["units"])
        pages = [claim["_page"] for claim in group]
        observed = "; ".join(f"{claim['source_url']}: {claim['value']} {claim['units']}" for claim in group)
        output["checks"].append(check(check_id, "freshness", "fail", "Same explicit entity, product, plan, region, year, currency, and billing unit; stated prices differ.", pages, weight=2))
        output["findings"].append(finding(check_id, "freshness", f"Aligned plan prices conflict for {first['entity']} {first['plan']}", observed,
            "Ask the owner which price is valid for this exact plan, region, and period; correct the conflicting source and recapture both pages.", pages,
            severity="medium", intent_ids=["intent-pricing"], claim_ids=[claim["id"] for claim in group], evidence_items=[claim["evidence"] for claim in group],
            mechanism="Two source passages give incompatible amounts within the same explicitly aligned price context.",
            counterevidence=["Different plans, regions, currencies, billing periods, and years were kept separate; agreement would not establish independent corroboration."],
            verification="Re-extract both aligned claims after owner confirmation; require one consistent amount or clear distinct qualifiers."))
    # Always expose a conservative internal freshness signal when captured content
    # contains an explicit current-year copyright marker. This does not claim the
    # underlying business facts are fresh; it only makes the observable signal
    # measurable instead of making the whole dimension disappear on sites with
    # no qualified price contradiction.
    current_year = str(__import__("datetime").datetime.now().year)
    current_year_pages = []
    copyright_years = []
    for page in pages_of(snapshot):
        if not usable(page):
            continue
        text = text_of(page)
        years = re.findall(r"(?:©|copyright)\s*(?:20\d{2}\s*[-–]\s*)?(20\d{2})", text, re.I)
        if years:
            copyright_years.extend(years)
            if current_year in years:
                current_year_pages.append(page)
    output["checks"].append(check("freshness.observable-signal", "freshness",
        "pass" if current_year_pages else "unknown",
        f"Current-year copyright signal observed on {len(current_year_pages)} captured page(s); this is a weak freshness signal, not proof that business facts are current.",
        current_year_pages, weight=1, coverage={"current_year": current_year, "current_year_pages": len(current_year_pages), "copyright_years": sorted(set(copyright_years))}))
    output["checks"].append(check("freshness.contextual-agreement", "freshness", "fail" if conflicts else "pass" if comparisons else "unknown",
        f"{comparisons} explicitly aligned price context(s) compared; {len(conflicts)} conflicts. Unaligned or undated claims were not declared contradictory or stale.",
        [claim["_page"] for claim in claims], weight=0 if conflicts else 1,
        coverage={"claims_extracted": len(claims), "aligned_contexts_compared": comparisons}))
    output["checks"].append(check("freshness.external-corroboration", "freshness", "not_tested",
        "No independent public-search adapter was configured and executed. Internal agreement is not independent corroboration.", weight=1))
    output["claims"] = [{key: item for key, item in claim.items() if key != "_page"} for claim in claims]
    output["metadata"] = {"external_corroboration": {"status": "not_assessed", "configured": False, "sources": [], "reason": "This runtime has no independent search adapter."},
        "alignment_fields": ["entity", "product", "plan", "region", "time", "units", "qualifiers"],
        "comparison_method": "Strict explicit price-context rule v1; unknown qualifiers prevent comparison.",
        "staleness": "Not inferred from a missing or old date alone."}
    output["limitations"].append("Contextual contradiction checks currently cover explicitly qualified plan-price sentences. Other claims require manual review; uncorroborated does not mean false.")
    return output
