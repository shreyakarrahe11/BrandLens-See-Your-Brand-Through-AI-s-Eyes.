"""
Lightweight, static engagement analysis: builds the site's internal link
graph from already-crawled pages and computes click-depth from the
homepage to each high-value page role (pricing, contact, FAQ, policy,
product). This deliberately does NOT drive a full headless browser through
multi-step "visitor tasks" (that is flagged as a stretch-goal extension in
the README) -- it tests a real, cheap, and still meaningful proxy: how
many clicks/pages does a visitor (or an agent) need to traverse to reach
each important piece of information, and does that page exist at all.
"""

from __future__ import annotations

from collections import deque


def compute_click_depths(base_url: str, pages: list) -> dict[str, int | None]:
    """BFS over the internal link graph built from crawled pages."""
    url_to_page = {p.url: p for p in pages}
    graph = {p.url: set(p.internal_links) & set(url_to_page.keys()) for p in pages}

    depths: dict[str, int | None] = {url: None for url in url_to_page}
    start = base_url.rstrip("/")
    start_candidates = [u for u in url_to_page if u.rstrip("/") == start]
    if not start_candidates:
        return depths
    start_url = start_candidates[0]

    depths[start_url] = 0
    queue = deque([start_url])
    while queue:
        current = queue.popleft()
        for neighbor in graph.get(current, []):
            if depths.get(neighbor) is None:
                depths[neighbor] = depths[current] + 1
                queue.append(neighbor)
    return depths


def analyze_key_info_reachability(base_url: str, pages: list) -> dict:
    depths = compute_click_depths(base_url, pages)
    url_to_page = {p.url: p for p in pages}

    roles_of_interest = ["pricing", "contact", "faq", "policy", "product"]
    role_report = {}
    for role in roles_of_interest:
        role_pages = [p for p in pages if p.page_role == role]
        if not role_pages:
            role_report[role] = {"page_found": False, "min_click_depth": None, "url": None}
            continue
        best = min(role_pages, key=lambda p: depths.get(p.url) if depths.get(p.url) is not None else 999)
        role_report[role] = {
            "page_found": True,
            "min_click_depth": depths.get(best.url),
            "url": best.url,
        }

    # Dead-end detection: pages with zero internal outbound links (excluding
    # the homepage, which legitimately might just be a hub) -- a real
    # structural signal of a navigational dead end, not a heuristic guess.
    dead_ends = [
        p.url for p in pages
        if p.page_role != "homepage" and len(set(p.internal_links) & set(url_to_page.keys())) == 0
        and depths.get(p.url) is not None
    ]

    unreachable_pages = [url for url, d in depths.items() if d is None]

    return {
        "click_depths_by_role": role_report,
        "dead_end_pages": dead_ends,
        "unreachable_from_homepage": unreachable_pages,
        "total_pages_analyzed": len(pages),
    }
