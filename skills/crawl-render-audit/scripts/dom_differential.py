"""
Raw HTML vs. rendered DOM differential.

Rendering requires a real browser engine (Playwright/Chromium). We treat
this as an OPTIONAL capability with an honest, explicit fallback: if
Playwright (or its browser binary) isn't installed in the current
environment, we say so in the output (`rendering_available: False`) and
skip rendering-dependent findings entirely rather than guessing or
fabricating a "rendered" result. This matches the brief's explicit
instruction: "when something cannot be implemented reliably, create a
graceful fallback instead of pretending it works."

To enable rendering:
    pip install playwright
    playwright install chromium
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from shared.text_utils import soup_of, extract_visible_text  # noqa: E402

try:
    from playwright.sync_api import sync_playwright
    _PLAYWRIGHT_IMPORT_OK = True
except ImportError:
    _PLAYWRIGHT_IMPORT_OK = False


def render_page(url: str, timeout_ms: int = 15000, *, raw_html=None) -> dict:
    """Returns {"available": bool, "html": str, "error": str|None}."""
    if raw_html is None:
        return {"available": False, "html": "", "error": "Rendering requires stored HTML; live browser navigation is disabled"}
    if not _PLAYWRIGHT_IMPORT_OK:
        return {"available": False, "html": "", "error": "playwright not installed"}

    from shared.models import Page
    from shared.budget import AuditBudget
    page = Page(url=url, final_url=url, status_code=200, raw_html=raw_html)
    info = render_captured_pages([page], budget=AuditBudget(seconds=timeout_ms / 1000, report_reserve=0))
    return {"available": page.rendering_available, "html": page.rendered_html or "", "error": info.get("error")}


def render_captured_pages(pages, *, budget, progress=None):
    from offline_renderer import render_captured_pages as run
    return run(pages, budget=budget, progress=progress)


def diff_raw_vs_rendered(raw_html: str, rendered_html: str) -> dict:
    """Deterministic comparison. Produces measured facts only -- no claims
    about *why* content differs or which crawlers would be affected; that
    interpretation belongs to the discoverability skill, one layer up."""
    raw_soup = soup_of(raw_html)
    rendered_soup = soup_of(rendered_html)

    raw_text = extract_visible_text(raw_soup)
    rendered_text = extract_visible_text(rendered_soup)

    raw_words = set(w.lower() for w in raw_text.split() if len(w) > 3)
    rendered_words = set(w.lower() for w in rendered_text.split() if len(w) > 3)

    only_in_rendered = rendered_words - raw_words
    only_in_raw = raw_words - rendered_words

    raw_len = len(raw_text)
    rendered_len = len(rendered_text)
    growth_ratio = (rendered_len / raw_len) if raw_len > 0 else (float("inf") if rendered_len > 0 else 1.0)

    raw_structured = len(soup_of(raw_html).find_all("script", type=lambda t: t and "ld+json" in t.lower()))
    rendered_structured = len(soup_of(rendered_html).find_all("script", type=lambda t: t and "ld+json" in t.lower()))

    return {
        "raw_visible_text_chars": raw_len,
        "rendered_visible_text_chars": rendered_len,
        "text_growth_ratio": round(growth_ratio, 3) if growth_ratio != float("inf") else None,
        "words_only_in_rendered_count": len(only_in_rendered),
        "words_only_in_rendered_sample": sorted(list(only_in_rendered))[:25],
        "structured_data_blocks_raw": raw_structured,
        "structured_data_blocks_rendered": rendered_structured,
        "raw_text_sample": raw_text[:300],
        "rendered_text_sample": rendered_text[:300],
    }
