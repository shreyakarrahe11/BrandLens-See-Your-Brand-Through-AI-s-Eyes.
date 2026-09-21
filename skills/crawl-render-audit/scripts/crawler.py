"""Shared bounded crawl snapshot. Specialists consume this once-captured data."""
from __future__ import annotations
import hashlib
import sys
import uuid
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from shared.budget import AuditBudget, BudgetExceeded
from shared.http_client import SafeHttpClient, DEFAULT_USER_AGENT, FetchResult
from shared.models import Page
from shared.network_policy import DestinationBlocked, normalize_url, safe_navigation
from shared.text_utils import soup_of, extract_title, extract_meta_description, extract_headings, extract_canonical, extract_visible_text, extract_structured_data
from robots import fetch_and_analyze_robots, can_fetch
from sitemap import discover_sitemap_urls

DEFAULT_MAX_PAGES = 25
ROLE_KEYWORDS = {"pricing": ["pricing", "plans", "price"], "about": ["about", "company"],
                 "contact": ["contact", "support", "help"], "faq": ["faq", "frequently-asked"],
                 "policy": ["policy", "terms", "privacy", "returns", "refund", "shipping"],
                 "product": ["product", "products", "shop", "store", "catalog", "services"],
                 "application": ["admission", "apply", "eligibility"]}

def infer_page_role(url, is_homepage):
    if is_homepage:
        return "homepage"
    for role, terms in ROLE_KEYWORDS.items():
        if any(term in urlsplit(url).path.lower() for term in terms):
            return role
    return "other"

def _priority_key(url):
    return {"pricing": 0, "product": 1, "faq": 1, "policy": 1, "application": 1, "about": 2, "contact": 2}.get(infer_page_role(url, False), 3)

def _links(soup, base):
    records, seen = [], set()
    for i, a in enumerate(soup.find_all("a", href=True)[:500]):
        href = a.get("href", "").strip()
        if not href or href.startswith(("#", "mailto:", "tel:", "javascript:", "data:")):
            continue
        try:
            full = normalize_url(urljoin(base, href))
        except DestinationBlocked:
            continue
        if (full, a.get_text(" ", strip=True)) in seen:
            continue
        seen.add((full, a.get_text(" ", strip=True)))
        records.append({"url": full, "label": a.get_text(" ", strip=True) or a.get("aria-label", ""),
                        "selector": None, "link_index": i,
                        "external": urlsplit(full).netloc != urlsplit(base).netloc,
                        "safe_to_follow": safe_navigation(full)})
    return records

def crawl(base_url, max_pages=DEFAULT_MAX_PAGES, user_agent=DEFAULT_USER_AGENT, *,
          budget=None, cancel_event=None, progress=None, render=False, max_depth=3, client=None):
    base_url = normalize_url(base_url)
    budget = budget or AuditBudget(cancel_event=cancel_event)
    client = client or SafeHttpClient(user_agent=user_agent, budget=budget)
    max_pages, max_depth = min(max(1, int(max_pages)), 100), min(max(0, int(max_depth)), 5)
    capture_id = "capture-" + uuid.uuid4().hex
    captured_at = datetime.now(timezone.utc).isoformat()
    pages, skipped, errors, excluded, graph, limitations = [], [], [], [], [], []
    render_diffs, render_info = {}, {"requested": bool(render), "available": False, "profile": "offline-captured-html", "pages_rendered": 0}
    robots = fetch_and_analyze_robots(base_url, user_agent, client)
    def allowed(url):
        return safe_navigation(url) and can_fetch(url, url, user_agent, client)
    class GuardedClient:
        def get(self, url):
            if not allowed(url):
                return FetchResult(url, url, 0, "", "", error="Excluded by robots or safe navigation policy")
            return client.get(url, redirect_policy=allowed)
    sitemap = {"sitemap_found": False, "sitemap_url": None, "url_count": 0, "urls": []}
    if allowed(base_url) and budget.remaining() > 1:
        sitemap = discover_sitemap_urls(base_url, robots.sitemap_urls, GuardedClient())
    frontier = deque([(base_url, 0, None, [base_url])])
    enqueued = {base_url}
    for url in sorted(sitemap["urls"], key=_priority_key):
        try:
            url = normalize_url(url)
        except DestinationBlocked:
            continue
        if urlsplit(url).netloc == urlsplit(base_url).netloc and url not in enqueued:
            frontier.append((url, 1, sitemap["sitemap_url"], [base_url, url]))
            enqueued.add(url)
    attempts, captured_bytes = 0, 0
    while frontier and attempts < max_pages:
        try:
            budget.check()
        except BudgetExceeded as exc:
            limitations.append(str(exc))
            break
        url, depth, source, path = frontier.popleft()
        attempts += 1
        if not safe_navigation(url):
            excluded.append({"url": url, "reason": "Authentication, action or handoff boundary"})
            continue
        if not allowed(url):
            skipped.append(url)
            continue
        result = client.get(url, redirect_policy=allowed)
        response_bytes = result.bytes_received or len(result.text.encode("utf-8"))
        if captured_bytes + response_bytes > 16 * 1024 * 1024:
            limitations.append("Aggregate capture byte budget reached (16 MiB); last response omitted and remaining pages unknown")
            break
        captured_bytes += response_bytes
        if result.error:
            errors.append({"url": url, "error": result.error, "status_code": result.status_code})
        if result.status_code == 0 or (result.error and not result.text):
            continue
        timestamp = datetime.now(timezone.utc).isoformat()
        page = Page(url=url, final_url=result.final_url, status_code=result.status_code,
                    content_type=result.content_type, raw_html=result.text, fetch_error=result.error,
                    page_role=infer_page_role(url, url == base_url), captured_at=timestamp,
                    capture_id=capture_id, raw_content_hash=result.content_hash or hashlib.sha256(result.text.encode()).hexdigest(),
                    content_hash=hashlib.sha256(result.text.encode()).hexdigest(), crawl_depth=depth,
                    discovered_from=source, discovery_path=path, redirects=result.redirects,
                    extraction_status="unknown" if result.error else "observed")
        if result.status_code >= 400:
            page.extraction_status = "blocked" if result.status_code in (401, 403, 429) else "unknown"
        elif "html" in result.content_type.lower():
            soup = soup_of(result.text)
            page.title, page.meta_description = extract_title(soup), extract_meta_description(soup)
            page.headings, page.canonical_url = extract_headings(soup), extract_canonical(soup, result.final_url)
            page.visible_text_raw, page.structured_data = extract_visible_text(soup), extract_structured_data(soup)
            page.links = _links(soup, result.final_url)
            page.internal_links = list(dict.fromkeys(link["url"] for link in page.links if not link["external"]))
            if any(marker in page.title.lower() for marker in ("just a moment", "verify you are human", "access denied", "security challenge", "sign in", "log in")):
                page.extraction_status = "blocked"
                page.fetch_error = "Authentication or anti-bot challenge; exploration stopped"
                errors.append({"url": url, "error": page.fetch_error, "status_code": result.status_code})
            for link in page.links:
                graph.append({"from": url, "to": link["url"], "label": link["label"],
                              "external": link["external"], "followed": False, "safe_to_follow": link["safe_to_follow"]})
            if page.extraction_status == "observed" and depth < max_depth:
                for link in sorted(page.links, key=lambda item: _priority_key(item["url"])):
                    if link["external"] or link["url"] in enqueued or len(enqueued) >= 500:
                        continue
                    enqueued.add(link["url"])
                    if not link["safe_to_follow"]:
                        excluded.append({"url": link["url"], "reason": "Authentication, action or handoff boundary"})
                    else:
                        frontier.append((link["url"], depth + 1, url, path + [link["url"]]))
        else:
            page.extraction_status = "not_tested"
        pages.append(page)
        if progress:
            progress({"phase": "crawl", "pages_captured": len(pages), "message": f"Captured {len(pages)} page(s); {len(skipped)} blocked by crawl policy"})
        if captured_bytes >= 16 * 1024 * 1024:
            limitations.append("Aggregate capture byte budget reached (16 MiB); remaining pages unknown")
            break
    if render and pages and budget.remaining() > 2:
        from dom_differential import render_captured_pages, diff_raw_vs_rendered
        candidates = sorted([p for p in pages if p.extraction_status == "observed" and "html" in p.content_type.lower()],
                            key=lambda p: (0 if p.url == base_url else 1 if len(p.visible_text_raw) < 200 else 2, _priority_key(p.url)))[:3]
        render_info = render_captured_pages(candidates, budget=budget, progress=progress)
        for page in candidates:
            if page.rendering_available:
                render_diffs[page.url] = diff_raw_vs_rendered(page.raw_html, page.rendered_html)
        if render_info.get("error"):
            limitations.append(render_info["error"])
    elif render:
        render_info["error"] = "No eligible capture or insufficient rendering budget"
    crawled_urls = {p.url for p in pages}
    for edge in graph:
        edge["followed"] = edge["to"] in crawled_urls
    if robots.status in {"unknown", "blocked"}:
        limitations.append(f"Robots policy {robots.status}; target content was not inspected")
    if frontier:
        limitations.append("Crawl page/depth/time scope is bounded; unvisited content is unknown")
    limitations.append("Raw text is an HTML extraction profile; external CSS visibility is not fully known")
    return {"base_url": base_url, "robots": robots, "sitemap": sitemap, "pages": pages,
            "pages_crawled": len(pages), "skipped_by_robots": skipped, "fetch_errors": errors,
            "excluded_urls": excluded, "link_graph": graph, "capture_id": capture_id, "captured_at": captured_at,
            "render_diffs": render_diffs, "rendering": render_info, "limitations": limitations,
            "coverage": {"attempted": attempts, "captured": len(pages), "observed": sum(p.extraction_status == "observed" for p in pages),
                         "blocked": len(skipped), "errors": len(errors), "page_budget": max_pages, "max_depth": max_depth,
                         "remaining_frontier": len(frontier), "captured_bytes": captured_bytes,
                         "byte_budget": 16 * 1024 * 1024, "stop_reason": budget.stop_reason}}
