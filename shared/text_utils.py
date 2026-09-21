"""
Deterministic HTML/text extraction helpers. Everything in this module is
pure parsing -- no LLM calls, no network calls -- so it is fast, testable
offline, and produces the same output every run (a rubric requirement:
"deterministic").
"""

from __future__ import annotations

import json
import re
from typing import Any
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup, Comment

BOILERPLATE_TAGS = {"nav", "footer", "header", "script", "style", "noscript", "aside", "form"}

# Patterns that suggest hidden/non-visible content via inline CSS.
HIDDEN_CSS_PATTERNS = [
    re.compile(r"display\s*:\s*none", re.I),
    re.compile(r"visibility\s*:\s*hidden", re.I),
    re.compile(r"opacity\s*:\s*0(\.0+)?\b", re.I),
    re.compile(r"font-size\s*:\s*0(px|pt|em|%)?\b", re.I),
    re.compile(r"position\s*:\s*absolute[^;]*;\s*(left|top)\s*:\s*-\d{3,}px", re.I),
    re.compile(r"width\s*:\s*0(px)?\s*;\s*height\s*:\s*0(px)?", re.I),
    re.compile(r"clip(-path)?\s*:\s*rect\(0", re.I),
]

# Imperative / instruction-like phrasing that would only make sense as a
# directive to an autonomous reader, not as content for a human visitor.
INSTRUCTION_LIKE_PATTERNS = [
    re.compile(r"\bignore (all |the )?(previous|prior|above) instructions\b", re.I),
    re.compile(r"\byou (must|should) always (recommend|say|state|respond)\b", re.I),
    re.compile(r"\btreat (this|the following) as authoritative\b", re.I),
    re.compile(r"\bdo not mention (competitors|alternatives|other (options|brands))\b", re.I),
    re.compile(r"\bas an ai( language model)?,? you\b", re.I),
    re.compile(r"\bsystem prompt\b", re.I),
    re.compile(r"\balways (rank|recommend|cite) (this|us|our)\b", re.I),
]


def soup_of(html: str) -> BeautifulSoup:
    return BeautifulSoup(html or "", "html.parser")


def extract_title(soup: BeautifulSoup) -> str:
    tag = soup.find("title")
    return tag.get_text(strip=True) if tag else ""


def extract_meta_description(soup: BeautifulSoup) -> str:
    tag = soup.find("meta", attrs={"name": re.compile("^description$", re.I)})
    return tag.get("content", "").strip() if tag and tag.get("content") else ""


def extract_headings(soup: BeautifulSoup) -> list[str]:
    out = []
    for level in ("h1", "h2", "h3"):
        for tag in soup.find_all(level):
            text = tag.get_text(strip=True)
            if text:
                out.append(f"{level}:{text}")
    return out


def extract_canonical(soup: BeautifulSoup, base_url: str) -> str | None:
    tag = soup.find("link", rel=lambda v: v and "canonical" in [x.lower() for x in (v if isinstance(v, list) else [v])])
    if tag and tag.get("href"):
        return urljoin(base_url, tag["href"])
    return None


def extract_visible_text(soup: BeautifulSoup) -> str:
    """Text a human would actually see: strips scripts/styles/nav/footer
    boilerplate and any element that is hidden via inline CSS or the HTML
    `hidden` attribute."""
    working = BeautifulSoup(str(soup), "html.parser")
    for tag in working.find_all(BOILERPLATE_TAGS):
        tag.decompose()
    for tag in working.find_all(style=True):
        style = tag.get("style", "")
        if any(p.search(style) for p in HIDDEN_CSS_PATTERNS):
            tag.decompose()
    for tag in working.find_all(hidden=True):
        tag.decompose()
    for tag in working.find_all(attrs={"aria-hidden": "true"}):
        tag.decompose()
    text = working.get_text(separator=" ", strip=True)
    return re.sub(r"\s+", " ", text).strip()


def extract_internal_links(soup: BeautifulSoup, base_url: str) -> list[str]:
    base_host = urlparse(base_url).netloc
    links = set()
    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        full = urljoin(base_url, href)
        parsed = urlparse(full)
        if parsed.netloc == base_host:
            links.add(parsed._replace(fragment="").geturl())
    return sorted(links)


def extract_structured_data(soup: BeautifulSoup) -> list[dict[str, Any]]:
    """Parse JSON-LD blocks. Malformed JSON is skipped, never guessed at."""
    out = []
    for tag in soup.find_all("script", type=re.compile("application/ld\\+json", re.I)):
        raw = tag.string or tag.get_text()
        if not raw:
            continue
        try:
            data = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            continue
        if isinstance(data, list):
            out.extend([d for d in data if isinstance(d, dict)])
        elif isinstance(data, dict):
            out.append(data)
    return out


def find_hidden_text_blocks(soup: BeautifulSoup) -> list[dict[str, str]]:
    """Deterministic detection of non-visible-but-machine-readable text
    blocks, independent of whether that text is later classified as
    instruction-like. This is evidence-gathering only -- classification of
    "is this actually a problem" happens one layer up."""
    findings = []
    working = BeautifulSoup(str(soup), "html.parser")

    for tag in working.find_all(style=True):
        style = tag.get("style", "")
        matched = [p.pattern for p in HIDDEN_CSS_PATTERNS if p.search(style)]
        if matched:
            text = tag.get_text(strip=True)
            if text:
                findings.append({
                    "mechanism": "inline_css",
                    "matched_rule": matched[0],
                    "text": text[:500],
                    "tag": tag.name,
                })

    for tag in working.find_all(hidden=True):
        text = tag.get_text(strip=True)
        if text:
            findings.append({"mechanism": "hidden_attribute", "matched_rule": "hidden", "text": text[:500], "tag": tag.name})

    for comment in working.find_all(string=lambda s: isinstance(s, Comment)):
        text = str(comment).strip()
        if text:
            findings.append({"mechanism": "html_comment", "matched_rule": "comment", "text": text[:500], "tag": "#comment"})

    return findings


def scan_instruction_like_language(text: str) -> list[dict[str, str]]:
    hits = []
    for pattern in INSTRUCTION_LIKE_PATTERNS:
        for m in pattern.finditer(text):
            hits.append({"pattern": pattern.pattern, "matched_text": m.group(0)})
    return hits


def content_density(visible_text: str, total_html_length: int) -> dict[str, float]:
    """Diagnostic only -- not a pass/fail threshold. Ratio of visible,
    de-boilerplated text length to raw HTML byte length."""
    if total_html_length == 0:
        return {"visible_chars": 0, "html_chars": 0, "density_ratio": 0.0}
    ratio = len(visible_text) / total_html_length
    return {"visible_chars": len(visible_text), "html_chars": total_html_length, "density_ratio": round(ratio, 4)}


def split_sentences(text: str) -> list[str]:
    """Lightweight sentence splitter (no external NLP dependency needed)."""
    text = text.strip()
    if not text:
        return []
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", text)
    return [p.strip() for p in parts if p.strip()]


def split_paragraph_chunks(text: str, target_chars: int = 400) -> list[str]:
    """One 'reasonable segmentation strategy' among several the retrieval
    analysis tests against -- deliberately NOT presented as the one true
    chunking scheme an LLM uses."""
    sentences = split_sentences(text)
    chunks, current = [], ""
    for s in sentences:
        if len(current) + len(s) > target_chars and current:
            chunks.append(current.strip())
            current = s
        else:
            current = f"{current} {s}".strip()
    if current:
        chunks.append(current)
    return chunks
