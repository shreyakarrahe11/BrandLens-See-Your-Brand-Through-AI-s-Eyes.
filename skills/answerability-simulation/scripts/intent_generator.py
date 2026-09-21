"""
Classifies the site's likely type (deterministic keyword heuristic, with
an optional LLM refinement when available) and generates a small set of
realistic questions a real visitor/AI assistant user would ask about a
site of that type. Question sets are hand-authored per type (not invented
per-site), which keeps this deterministic and auditable rather than
depending on an LLM to freely hallucinate "realistic" questions.
"""

from __future__ import annotations

SITE_TYPE_KEYWORDS = {
    "ecommerce": ["add to cart", "shipping", "checkout", "in stock", "product", "shop"],
    "saas": ["free trial", "pricing", "plan", "integration", "api", "dashboard", "sign up"],
    "education": ["admission", "tuition", "course", "program", "faculty", "campus", "apply"],
    "healthcare": ["appointment", "patient", "clinic", "doctor", "treatment", "insurance"],
    "local_business": ["hours", "location", "directions", "menu", "book now", "reservation"],
    "news_media": ["subscribe", "article", "breaking news", "editor", "newsletter"],
    "nonprofit": ["donate", "volunteer", "mission", "nonprofit", "charity"],
    "documentation": ["docs", "documentation", "api reference", "getting started", "sdk"],
}

QUESTION_SETS = {
    "ecommerce": [
        "What products or services does this business sell?",
        "What is the return or refund policy?",
        "Is a specific product currently in stock?",
        "How can I contact customer support?",
        "What are the shipping options and costs?",
    ],
    "saas": [
        "What does this product do?",
        "How much does it cost?",
        "Is there a free trial, and how long is it?",
        "What plans or pricing tiers are available?",
        "How do I contact sales or support?",
    ],
    "education": [
        "What programs or courses are offered?",
        "What are the admission/eligibility requirements?",
        "What is the tuition or cost?",
        "How do I apply, and what is the deadline?",
        "How can I contact admissions?",
    ],
    "healthcare": [
        "What services or treatments are offered?",
        "How do I book an appointment?",
        "What insurance is accepted?",
        "What are the hours of operation?",
        "How do I contact the practice?",
    ],
    "local_business": [
        "What are the hours of operation?",
        "Where is this business located?",
        "How do I make a reservation or booking?",
        "What products or services are offered?",
        "How do I contact this business?",
    ],
    "news_media": [
        "What is this publication about?",
        "How do I subscribe?",
        "How can I contact the editorial team?",
    ],
    "nonprofit": [
        "What is this organization's mission?",
        "How can I donate?",
        "How can I volunteer?",
        "How do I contact this organization?",
    ],
    "documentation": [
        "How do I get started with this product/API?",
        "Where is the API reference?",
        "How do I get support if something doesn't work?",
    ],
    "general": [
        "What does this organization do?",
        "How can I contact this organization?",
        "Where is this organization located?",
        "What makes this organization different from alternatives?",
    ],
}


def classify_site_type(combined_visible_text: str) -> dict:
    lower = combined_visible_text.lower()
    scores = {}
    for site_type, keywords in SITE_TYPE_KEYWORDS.items():
        scores[site_type] = sum(1 for kw in keywords if kw in lower)

    best_type = max(scores, key=scores.get)
    best_score = scores[best_type]

    if best_score == 0:
        return {"site_type": "general", "confidence": 0.3, "scores": scores}

    total_hits = sum(scores.values())
    confidence = round(best_score / total_hits, 2) if total_hits else 0.3
    return {"site_type": best_type, "confidence": confidence, "scores": scores}


def generate_questions(site_type: str) -> list[str]:
    return QUESTION_SETS.get(site_type, QUESTION_SETS["general"])
