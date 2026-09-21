"""Sitemap discovery: try robots.txt-declared sitemaps first, then the
conventional /sitemap.xml path. Parses plain sitemaps and sitemap indexes
(one level of recursion, bounded) without treating a missing sitemap as an
error -- absence is itself a signal handed to the discoverability skill,
not a crash here."""

from __future__ import annotations

import sys
from pathlib import Path
from urllib.parse import urljoin
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from shared.http_client import SafeHttpClient  # noqa: E402

MAX_SITEMAP_INDEX_CHILDREN = 5
MAX_URLS_RETURNED = 200


def _parse_xml_urls(xml_text: str) -> tuple[list[str], list[str]]:
    """Returns (page_urls, child_sitemap_urls)."""
    page_urls, child_sitemaps = [], []
    try:
        root = ElementTree.fromstring(xml_text)
    except ElementTree.ParseError:
        return page_urls, child_sitemaps

    tag = root.tag.lower()
    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}

    if tag.endswith("sitemapindex"):
        for sm in root.findall("sm:sitemap", ns) or root.findall("sitemap"):
            loc = sm.find("sm:loc", ns) if sm.find("sm:loc", ns) is not None else sm.find("loc")
            if loc is not None and loc.text:
                child_sitemaps.append(loc.text.strip())
    else:
        for url_el in root.findall("sm:url", ns) or root.findall("url"):
            loc = url_el.find("sm:loc", ns) if url_el.find("sm:loc", ns) is not None else url_el.find("loc")
            if loc is not None and loc.text:
                page_urls.append(loc.text.strip())

    return page_urls, child_sitemaps


def discover_sitemap_urls(base_url: str, robots_sitemaps: list[str], client: SafeHttpClient) -> dict:
    candidates = list(robots_sitemaps)
    default_candidate = urljoin(base_url, "/sitemap.xml")
    if default_candidate not in candidates:
        candidates.append(default_candidate)

    discovered_urls: list[str] = []
    sitemap_found_at: str | None = None

    for candidate in candidates:
        result = client.get(candidate)
        if result.status_code != 200 or not result.text.strip():
            continue
        sitemap_found_at = candidate
        page_urls, child_sitemaps = _parse_xml_urls(result.text)
        discovered_urls.extend(page_urls)

        for child in child_sitemaps[:MAX_SITEMAP_INDEX_CHILDREN]:
            child_result = client.get(child)
            if child_result.status_code == 200:
                child_pages, _ = _parse_xml_urls(child_result.text)
                discovered_urls.extend(child_pages)

        if discovered_urls:
            break

    return {
        "sitemap_found": sitemap_found_at is not None,
        "sitemap_url": sitemap_found_at,
        "url_count": len(discovered_urls),
        "urls": discovered_urls[:MAX_URLS_RETURNED],
    }
