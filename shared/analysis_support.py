"""Network-free specialist contracts and conservative, disclosed fact rules.

These rules establish narrow extractive support; they are not general natural
language entailment or observations of an external AI provider.
"""
from __future__ import annotations

import hashlib
import re
from urllib.parse import urlparse


def value(obj, key, default=None):
    return obj.get(key, default) if isinstance(obj, dict) else getattr(obj, key, default)


def pages_of(snapshot):
    return snapshot.get("pages", [])


def usable(page):
    return 200 <= value(page, "status_code", 0) < 400 and not value(page, "fetch_error") and value(page, "extraction_status", "observed") == "observed"


def stable_id(prefix, *parts):
    return prefix + "-" + hashlib.sha256("\n".join(map(str, parts)).encode()).hexdigest()[:16]


def text_of(page, rendered=False):
    return value(page, "visible_text_rendered" if rendered else "visible_text_raw", "") or ""


def refs(page, representation="raw_text"):
    artifact = value(page, representation + "_id")
    if not artifact:
        artifact = value(page, "capture_id")
    return [artifact] if artifact else []


def quote(page, excerpt, rendered=False):
    source = text_of(page, rendered)
    offset = source.find(excerpt)
    if offset < 0:
        raise ValueError("Evidence quote is not in captured source")
    return {"source_url": value(page, "url"), "captured_at": value(page, "captured_at"),
            "representation": "rendered_text" if rendered else "raw_text", "quote": excerpt,
            "start": offset, "end": offset + len(excerpt), "evidence_refs": refs(page, "rendered_text" if rendered else "raw_text"),
            "quote_validated": True}


def result():
    return {key: [] for key in ("findings", "checks", "intents", "journeys", "claims", "recommendations", "fixes", "limitations")} | {"metadata": {}}


def check(check_id, category, status, rationale, pages=(), weight=1, **extra):
    return {"id": check_id, "check_id": check_id, "category": category, "status": status,
            "weight": weight, "evidence_refs": sorted({r for p in pages for r in refs(p)}),
            "rationale": rationale, **extra}


def finding(check_id, category, title, evidence, action, pages, severity="medium", confidence="high", rationale="Direct observation in captured content.", **extra):
    urls = sorted({value(p, "url") for p in pages})
    ident = stable_id("finding", check_id, *urls)
    return {"id": ident, "title": title, "severity": severity, "category": category,
            "check_id": check_id, "evidence": evidence, "suggested_action": {"summary": action, "priority": severity},
            "confidence": confidence, "confidence_rationale": rationale,
            "evidence_refs": sorted({r for p in pages for r in refs(p)}), "affected_pages": urls,
            "mechanism": evidence, "root_cause_group": stable_id("cause", category, check_id, *urls),
            "effort": "small", "effort_estimate": "small; owner estimate required",
            "verification": "Repeat this check with the same capture scope and compare the source evidence.",
            "counterevidence": [], "coverage_limits": ["Only the bounded captured snapshot was inspected."],
            **extra}


TYPE_SIGNALS = {
    "saas": ("software", "integrations", "api", "subscription", "workspace"),
    "ecommerce": ("add to cart", "shipping", "returns", "checkout", "shop"),
    "university": ("admissions", "university", "degree", "tuition", "campus"),
    "services": ("consulting", "services", "book a consultation", "appointment", "our clients"),
    "publishing": ("editorial", "journalist", "articles", "newsroom", "author"),
    "nonprofit": ("nonprofit", "non-profit", "donate", "charity", "volunteer"),
}


def infer_site_type(snapshot, override=None):
    combined = " ".join(text_of(p)[:15000] for p in pages_of(snapshot) if usable(p)).lower()
    matched = {name: [term for term in terms if term in combined] for name, terms in TYPE_SIGNALS.items()}
    ranked = sorted(matched, key=lambda name: (-len(matched[name]), name))
    strongest = ranked[0]
    inferred = strongest if len(matched[strongest]) >= 2 and len(matched[strongest]) > len(matched[ranked[1]]) else "generic"
    selected = override if override in TYPE_SIGNALS or override == "generic" else inferred
    return {"value": selected, "inferred": inferred, "override": selected != inferred or override == inferred,
            "confidence": "medium" if inferred != "generic" else "low",
            "reasons": matched.get(inferred, []), "method": "Disclosed phrase evidence; ambiguous ties use generic."}


# Every support expression includes an answer-bearing relationship, not merely
# topic overlap and a number. Missing details remain explicit required facts.
INTENT_RULES = {
    "pricing": {"question": "What does the service cost, or how can I obtain a quote?", "paraphrases": ["What are the plan prices or quote options?", "How can a new customer learn the cost?"],
        "topic": r"\b(pric(?:e|es|ing)|costs?|plans?|quote)\b", "facts": [("a price and billing period, or an explicit route to a quote", r"(?:[$€£₹]\s*\d[\d,.]*|(?:USD|EUR|GBP|INR)\s*\d[\d,.]*)[^.!?]{0,65}(?:per|/|a |each )\s*(?:month|year|seat|user|project|hour|mo\b)|(?:contact|talk to|request|ask|call|get in touch)[^.!?]{0,65}(?:sales|us|team|quote)[^.!?]{0,65}(?:pric|quote|cost)|(?:pric|quote|cost)[^.!?]{0,65}(?:contact sales|contact us|request a quote|talk to sales)|(?:free plan|free of charge|no charge)")], "roles": ["pricing", "contact"], "importance": "high"},
    "integrations": {"question": "Which named tools can this service integrate with?", "paraphrases": ["Which applications connect to the software?", "What tools are supported integrations?"],
        "topic": r"\b(integrat\w*|connect\w*|compatible)\b", "facts": [("an explicit integration relationship and a named tool", r"(?:integrates? with|connects? to|integration with|compatible with|supports? integrations? with)\s+(?:[A-Z][\w.+-]*(?:\s+(?:and|[A-Z][\w.+-]*)){0,4})")], "case_sensitive": True, "roles": ["product", "other"], "importance": "medium"},
    "delivery": {"question": "How long does delivery take and where is delivery available?", "paraphrases": ["When will shipping arrive and which locations are served?", "What are the delivery time and destination limits?"],
        "topic": r"\b(delivery|deliver|shipping|ship)\b", "facts": [("a delivery timeframe", r"(?:delivery|deliveries|shipping)\s+(?:usually |typically )?(?:takes?|within|in|is available within|arrives? in)\s*\d+(?:\s*[-–]\s*\d+)?\s*(?:business |working )?(?:days?|weeks?|hours?)|(?:deliver|ship)(?:(?!returns)[^.!?]){0,40}(?:within|in)\s*\d+(?:\s*[-–]\s*\d+)?\s*(?:business |working )?(?:days?|weeks?|hours?)"), ("a stated delivery destination", r"(?:deliver\w*|ship\w*)\s+(?:only )?(?:to|within|across|throughout)\s+[A-Z][A-Za-z ]{1,45}|(?:worldwide|international)\s*(?:delivery|shipping)|(?:delivery|shipping)\s+(?:worldwide|internationally)")], "roles": ["policy", "product"], "importance": "high"},
    "returns": {"question": "What is the return window and which conditions apply?", "paraphrases": ["How many days do I have to return an item and in what condition?", "What are the return deadline and eligibility terms?"],
        "topic": r"\b(return\w*|refund\w*)\b", "facts": [("a return window or explicit no-returns policy", r"(?:return\w*|refund\w*)[^.!?]{0,65}\b\d+\s*days?|\b\d+[- ]day\s+(?:return|refund)|(?:no returns|returns are not accepted|all sales (?:are )?final)"), ("return eligibility or conditions", r"(?:unopened|unused|original packaging|proof of purchase|receipt required|all sales (?:are )?final|returns are not accepted)")], "roles": ["policy", "faq"], "importance": "high"},
    "eligibility": {"question": "Who is eligible to apply and what qualifications are required?", "paraphrases": ["What are the admission eligibility requirements?", "Which qualifications must an applicant have?"],
        "topic": r"\b(eligib\w*|admission\w*|applicant\w*|require\w*|qualification\w*)\b", "facts": [("a stated applicant requirement", r"(?:applicants?|candidates?|students?)[^.!?]{0,45}(?:must|need to|required to)[^.!?]{0,80}(?:degree|diploma|certificate|grade|GPA|score|years?|complete|submit)|(?:minimum|require[ds]?)[^.!?]{0,45}(?:GPA\s*\d|\d[^.!?]{0,30}(?:grade|score|years?|percent)|bachelor|diploma)|(?:open to|eligible for)[^.!?]{0,55}(?:students|graduates|residents|applicants)")], "roles": ["other", "faq"], "importance": "high"},
    "application": {"question": "What are the steps to submit an application?", "paraphrases": ["How do I apply and which materials should I prepare?", "Where does an applicant start and what must be submitted?"],
        "topic": r"\b(appl\w*|submit\w*|documents?|transcript\w*)\b", "facts": [("a specific application starting step", r"(?:apply|application|submit)[^.!?]{0,65}(?:online|portal|form|email|office)|(?:complete|fill out|start)[^.!?]{0,40}(?:application|form)"), ("required application materials", r"(?:submit|upload|attach|provide|require\w*)[^.!?]{0,70}(?:transcript|document|certificate|statement|reference|portfolio|resume|CV)|(?:no documents|no supporting materials)\s+(?:are )?required")], "roles": ["other", "faq"], "importance": "high"},
    "contact": {"question": "How can I contact the organization for help?", "paraphrases": ["Where can a visitor reach support?", "Which contact method is available for assistance?"],
        "topic": r"\b(contact|support|help|email|phone|call|reach)\b|[\w.+-]+@[\w.-]+", "facts": [("an explicit usable contact method", r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}|(?:call|phone|telephone|tel)\s*[:+]?\s*\+?\d[\d ()-]{6,}\d|(?:contact|support)[^.!?]{0,35}form|(?:visit|write to)[^.!?]{0,60}\b\d+\s+[A-Za-z ]+(?:Street|Road|Avenue|Lane|St\b|Rd\b)")], "roles": ["contact"], "importance": "high"},
    "offering": {"question": "What does this organization offer and who is it for?", "paraphrases": ["Which service or product is offered to which audience?", "Who can use this organization's offering?"],
        "topic": r"\b(offer\w*|provide\w*|build\w*|help\w*|service\w*|product\w*|platform|software|mission)\b", "facts": [("a stated offering", r"(?:we|[A-Z][\w -]{1,35})\s+(?:offer|offers|provide|provides|build|builds|deliver|delivers|is a|is an)\s+[^.!?]{8,100}"), ("a stated audience or purpose", r"\b(?:for|helps?|enables?)\s+(?:small |large |local |independent |global )?(?:businesses|teams|companies|students|customers|developers|designers|people|families|organizations|creators|researchers|residents)\b")], "roles": ["homepage", "about", "product"], "importance": "high"},
    "appointment": {"question": "How can a prospective client request an appointment or consultation?", "paraphrases": ["What is the next step to arrange a consultation?", "How does a new client book a service appointment?"],
        "topic": r"\b(book\w*|appointment\w*|consultation\w*|schedule\w*)\b", "facts": [("a stated appointment request method", r"(?:book|request|schedule)[^.!?]{0,50}(?:appointment|consultation)[^.!?]{0,65}(?:online|form|call|email|calendar)|(?:call|email|complete|fill)[^.!?]{0,75}(?:appointment|consultation)")], "roles": ["contact", "other"], "importance": "high"},
    "mission": {"question": "What is the organization's mission and who benefits?", "paraphrases": ["Which people does the mission serve?", "What cause does the organization support and for whom?"],
        "topic": r"\b(mission|support|serve|help|charity|purpose)\b", "facts": [("a stated mission and beneficiary", r"(?:mission|we (?:help|support|serve)|purpose)[^.!?]{0,100}(?:children|families|communities|people|students|residents|animals|environment|patients)")], "roles": ["about", "homepage"], "importance": "high"},
    "donation": {"question": "How can I contribute or volunteer?", "paraphrases": ["What is the next step to donate or offer time?", "How does a supporter make a contribution?"],
        "topic": r"\b(donat\w*|volunteer\w*|contribut\w*)\b", "facts": [("a specific contribution route", r"(?:donate|donation|volunteer|contribute)[^.!?]{0,65}(?:online|form|portal|email|call|bank|contact|button|link)|(?:complete|fill|email|call)[^.!?]{0,65}(?:volunteer|donation)")], "roles": ["other", "contact"], "importance": "high"},
    "authorship": {"question": "Who is responsible for this publication and how can I contact them?", "paraphrases": ["Who publishes these articles and where is their contact information?", "How can I identify and reach the editorial team?"],
        "topic": r"\b(editor\w*|publish\w*|author\w*|contact)\b", "facts": [("a named editorial or publishing responsibility", r"(?:editor(?:[- ]in[- ]chief)?|published by|publisher|written by|author)\s*[:\-]?\s*[A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,4}"), ("an explicit editorial contact method", r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}|(?:contact|editorial)\s+form")], "roles": ["about", "contact"], "importance": "high"},
}

SITE_INTENTS = {"saas": ["pricing", "integrations", "contact"], "ecommerce": ["delivery", "returns", "contact"],
                "university": ["eligibility", "application", "contact"], "services": ["offering", "appointment", "contact"],
                "publishing": ["authorship", "offering", "contact"], "nonprofit": ["mission", "donation", "contact"],
                "generic": ["offering", "contact"]}


def chunks(text, strategy):
    if strategy == "sentences":
        return [piece.strip() for piece in re.split(r"(?<=[.!?])\s+", text) if piece.strip()]
    # Overlapping fixed windows deliberately expose segmentation sensitivity.
    return [text[start:start + 480].strip() for start in range(0, len(text), 360) if text[start:start + 480].strip()]


def supported_facts(intent_key, excerpt):
    rule = INTENT_RULES[intent_key]
    flags = 0 if rule.get("case_sensitive") else re.I
    return [label for label, expression in rule["facts"] if re.search(expression, excerpt, flags)]


def scope_limited(snapshot):
    return bool(snapshot.get("skipped_by_robots") or snapshot.get("fetch_errors") or snapshot.get("cancelled") or snapshot.get("timed_out") or snapshot.get("budget_exhausted"))


def safe_link(url):
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        return False
    return not re.search(r"(?:^|[/=?&_-])(?:logout|signout|delete|remove|unsubscribe|purchase|buy|submit|login|signin|register|create-account)(?:$|[/=?&_-])", parsed.path + "?" + parsed.query, re.I)
