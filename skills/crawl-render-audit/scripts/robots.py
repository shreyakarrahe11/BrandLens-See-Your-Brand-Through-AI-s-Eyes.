"""Cached robots policy: absent (404/410) permits, unknown/error fails closed."""
from __future__ import annotations
import re
from dataclasses import dataclass, field
from urllib.parse import urlsplit

AI_CRAWLER_USER_AGENTS = ["GPTBot", "ChatGPT-User", "ClaudeBot", "anthropic-ai", "PerplexityBot", "Google-Extended", "CCBot", "Bytespider"]

@dataclass
class RobotsAnalysis:
    robots_url: str
    fetched: bool
    disallow_all_for_wildcard: bool = False
    ai_crawler_specifically_blocked: list[str] = field(default_factory=list)
    ai_crawler_allowed_but_wildcard_would_block: list[str] = field(default_factory=list)
    sitemap_urls: list[str] = field(default_factory=list)
    raw_excerpt: str = ""
    status: str = "unknown"
    status_code: int = 0
    error: str | None = None
    crawl_delay: float = 0
    groups: list[dict] = field(default_factory=list, repr=False)

def _parse(text):
    groups, sitemaps, agents, rules, delay = [], [], [], [], 0
    def finish():
        if agents:
            groups.append({"agents": list(agents), "rules": list(rules), "delay": delay})
    seen_directive = False
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if ":" not in line:
            continue
        key, value = (part.strip() for part in line.split(":", 1))
        key = key.lower()
        if key == "sitemap":
            sitemaps.append(value)
        elif key == "user-agent":
            if seen_directive:
                finish()
                agents, rules, delay, seen_directive = [], [], 0, False
            agents.append(value.lower())
        elif key in {"allow", "disallow"} and agents:
            rules.append((key, value))
            seen_directive = True
        elif key == "crawl-delay" and agents:
            try:
                delay = max(delay, min(float(value), 3600))
            except ValueError:
                pass
            seen_directive = True
    finish()
    return groups, sitemaps[:5]

def _selected(groups, ua):
    matches = [(max((len(a) for a in group["agents"] if a != "*" and a in ua.lower()), default=0), group) for group in groups]
    specificity = max((length for length, _ in matches), default=0)
    return [g for length, g in matches if (length == specificity if specificity else "*" in g["agents"])]

def policy_allows(analysis, url, ua):
    if analysis.status == "absent":
        return True
    if analysis.status != "observed":
        return False
    p = urlsplit(url)
    target = (p.path or "/") + ("?" + p.query if p.query else "")
    matched = []
    for group in _selected(analysis.groups, ua):
        for kind, path in group["rules"]:
            if not path:
                continue
            end = path.endswith("$")
            pattern = re.escape(path[:-1] if end else path).replace(r"\*", ".*")
            if re.match("^" + pattern + ("$" if end else ""), target):
                matched.append((len(path.replace("*", "").rstrip("$")), kind == "allow"))
    # Most specific match wins; allow wins ties.
    return max(matched)[1] if matched else True

def fetch_and_analyze_robots(base_url, our_user_agent, client):
    p = urlsplit(base_url)
    robots_url = f"{p.scheme}://{p.netloc}/robots.txt"
    cache = getattr(client, "_brandlens_robots", None)
    if cache is None:
        cache = {}
        client._brandlens_robots = cache
    if robots_url in cache:
        return cache[robots_url]
    result = client.get(robots_url)
    analysis = RobotsAnalysis(robots_url, result.status_code == 200,
                              status_code=result.status_code, error=result.error)
    if result.status_code in (404, 410) and not result.error:
        analysis.status = "absent"
    elif result.status_code in (401, 403):
        analysis.status = "blocked"
    elif result.status_code == 200 and not result.error:
        if "<html" in result.text[:2000].lower() or len(result.text) > 524288:
            analysis.error = "Robots response is HTML or exceeds policy size budget"
        else:
            analysis.status = "observed"
            analysis.raw_excerpt = result.text[:8000]
            analysis.groups, analysis.sitemap_urls = _parse(result.text)
            analysis.disallow_all_for_wildcard = not policy_allows(analysis, base_url, "*")
            for ua in AI_CRAWLER_USER_AGENTS:
                if policy_allows(analysis, base_url, "*") and not policy_allows(analysis, base_url, ua):
                    analysis.ai_crawler_specifically_blocked.append(ua)
            analysis.crawl_delay = max((g["delay"] for g in _selected(analysis.groups, our_user_agent)), default=0)
            if hasattr(client, "set_host_delay"):
                client.set_host_delay(p.hostname, analysis.crawl_delay)
    cache[robots_url] = analysis
    return analysis

def can_fetch(base_url, path_url, our_user_agent, client):
    analysis = fetch_and_analyze_robots(path_url, our_user_agent, client)
    return policy_allows(analysis, path_url, our_user_agent)
