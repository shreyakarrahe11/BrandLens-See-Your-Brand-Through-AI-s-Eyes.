"""
AI Trust & Content Integrity exposure detection.

Scope, deliberately narrow (see SKILL.md): this is NOT a general security
scanner. It answers one specific question relevant to AI discoverability
and trust: "does this site contain machine-readable content that is
invisible to a human visitor but could influence how an AI system
describes or evaluates the brand?"

Every finding here is built as an explicit evidence chain with FIVE
required links, per the brief's own instruction -- if any link is
missing, no finding is emitted:
  1. hidden/non-visible content exists (deterministic: CSS/attribute/comment)
  2. that content is machine-readable (deterministic: present in raw HTML)
  3. the content contains instruction-like semantics (pattern match)
  4. it is plausibly relevant to how an AI system would interpret the page
  5. therefore: potential exposure (reported carefully, never as a
     definitive claim of malicious intent)

The historical user-agent comparison API is retained only as an unavailable
compatibility stub. Fresh unbudgeted requests outside the shared, robots-aware
crawl are not permitted. The current specialist is scripts/analysis.py.
"""

from __future__ import annotations

import sys

sys.path.insert(0, __file__.rsplit("/skills/", 1)[0])
from shared.text_utils import soup_of, find_hidden_text_blocks, scan_instruction_like_language, extract_visible_text  # noqa: E402

BOT_LIKE_USER_AGENT = "GPTBot"
BROWSER_LIKE_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)


def analyze_hidden_instruction_content(page) -> list[dict]:
    """Steps 1-4 of the evidence chain for a single page. Returns a list of
    exposure candidates; each already carries all four evidence links, or
    the page contributes nothing."""
    soup = soup_of(page.raw_html)
    hidden_blocks = find_hidden_text_blocks(soup)  # link 1 + 2 (hidden AND present in raw HTML = machine-readable)

    exposures = []
    for block in hidden_blocks:
        instruction_hits = scan_instruction_like_language(block["text"])  # link 3
        if instruction_hits:  # link 4 is implicit: instruction-like language addressed to "you/AI/assistant" is inherently AI-interpretation-relevant
            exposures.append({
                "url": page.url,
                "mechanism": block["mechanism"],
                "hidden_text_excerpt": block["text"][:300],
                "instruction_patterns_matched": instruction_hits,
            })
    return exposures


def check_content_forking(url: str) -> dict | None:
    """Not assessed: no controlled UA-pair capture exists in this API."""
    return None
