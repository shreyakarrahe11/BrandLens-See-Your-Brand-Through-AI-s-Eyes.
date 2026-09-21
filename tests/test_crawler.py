import sys
import threading
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "crawl-render-audit" / "scripts"))
from crawler import crawl
from robots import fetch_and_analyze_robots, policy_allows
from shared.budget import AuditBudget
from fixture_client import FixtureClient

def test_crawl_discovers_linked_pages(good_site_url, good_site_client):
    result = crawl(good_site_url, max_pages=10, client=good_site_client)
    urls = {p.url for p in result["pages"]}
    assert good_site_url in urls
    assert any(u.endswith("pricing.html") for u in urls)
    assert any(u.endswith("about.html") for u in urls)
    assert result["pages_crawled"] >= 3

def test_crawl_extracts_structured_data_and_visible_text(good_site_url, good_site_client):
    result = crawl(good_site_url, max_pages=10, client=good_site_client)
    home = next(p for p in result["pages"] if p.url == good_site_url)
    assert home.title == "Acme Cloud - Home"
    assert home.structured_data[0]["@type"] == "Organization"
    assert "project management" in home.visible_text_raw.lower()
    assert home.capture_id == result["capture_id"] and len(home.content_hash) == 64

def test_robots_respected_and_cached(good_site_url, good_site_client):
    result = crawl(good_site_url, max_pages=10, client=good_site_client)
    assert result["robots"].fetched is True
    assert result["robots"].disallow_all_for_wildcard is False
    assert good_site_client.requests.count("https://fixture.test/robots.txt") == 1

def test_unknown_robots_never_becomes_site_defect():
    client = FixtureClient({"/robots.txt": (503, "unavailable", "text/plain"), "/": "private page"})
    result = crawl("https://fixture.test/", client=client)
    assert result["pages"] == []
    assert client.requests == ["https://fixture.test/robots.txt"]
    assert result["robots"].status == "unknown"

def test_robots_longest_allow_wins_and_query_rules_work():
    client = FixtureClient({"/robots.txt": "User-agent: *\nDisallow: /private\nAllow: /private/help\nDisallow: /*?secret=\nCrawl-delay: 2\n"})
    analysis = fetch_and_analyze_robots("https://fixture.test/", "BrandLens", client)
    assert not policy_allows(analysis, "https://fixture.test/private", "BrandLens")
    assert policy_allows(analysis, "https://fixture.test/private/help", "BrandLens")
    assert not policy_allows(analysis, "https://fixture.test/x?secret=y", "BrandLens")
    assert client.delays["fixture.test"] == 2

def test_queries_canonical_hints_depth_and_discovery_are_preserved():
    client = FixtureClient({"/": '<a href="/item?plan=a">A</a><a href="/item?plan=b">B</a>',
                           "/item?plan=a": '<link rel="canonical" href="/item"><p>A plan</p><a href="/deep">Next</a>',
                           "/item?plan=b": '<link rel="canonical" href="/item"><p>B plan</p>', "/deep": "deep"})
    result = crawl("https://fixture.test/", max_pages=10, max_depth=1, client=client)
    assert len(result["pages"]) == 3
    a, b = result["pages"][1:]
    assert a.canonical_url == b.canonical_url == "https://fixture.test/item"
    assert a.url != b.url and a.visible_text_raw != b.visible_text_raw
    assert a.crawl_depth == 1 and a.discovery_path == ["https://fixture.test/", a.url]
    assert "https://fixture.test/deep" not in client.requests

def test_auth_action_external_links_are_handoffs_never_fetched():
    client = FixtureClient({"/": '<a href="/logout">Exit</a><a href="/?action=delete">Delete</a><a href="https://other.test/apply">Apply</a><a href="/pricing">Pricing</a>', "/pricing": "Contact for pricing."})
    result = crawl("https://fixture.test/", client=client)
    assert len(result["pages"]) == 2
    assert any(edge["external"] for edge in result["link_graph"])
    assert not any("logout" in url or "action=delete" in url or "other.test" in url for url in client.requests)

def test_page_budget_counts_failed_attempts_and_retains_partial_capture():
    client = FixtureClient({"/": '<a href="/broken">Broken</a><a href="/more">More</a>', "/more": "Good"})
    result = crawl("https://fixture.test/", max_pages=2, client=client)
    assert result["coverage"]["attempted"] == 2
    assert result["coverage"]["remaining_frontier"] == 1
    assert result["pages"][1].status_code == 404
    assert result["pages"][1].extraction_status == "unknown"

def test_cancelled_run_retains_completed_pages():
    event = threading.Event()
    client = FixtureClient({"/": '<a href="/next">Next</a>', "/next": "More"})
    result = crawl("https://fixture.test/", client=client, cancel_event=event,
                   progress=lambda info: event.set())
    assert result["pages_crawled"] == 1
    assert result["coverage"]["stop_reason"] == "cancelled"

def test_zero_deadline_yields_bounded_empty_snapshot():
    budget = AuditBudget(seconds=.1, report_reserve=0)
    budget.deadline = 0
    result = crawl("https://fixture.test/", client=FixtureClient(), budget=budget)
    assert result["coverage"]["stop_reason"] == "deadline"
    assert result["pages_crawled"] == 0

def test_antibot_capture_stops_navigation():
    client = FixtureClient({"/": '<title>Just a moment</title><a href="/secret">Continue</a>'})
    result = crawl("https://fixture.test/", client=client)
    assert result["pages"][0].extraction_status == "blocked"
    assert not any(url.endswith("/secret") for url in client.requests)

def test_aggregate_raw_capture_budget_omits_excess_response():
    resources = {"/": "".join(f'<a href="/p{i}">Page {i}</a>' for i in range(20))}
    resources.update({f"/p{i}": (200, "x" * 1_048_576, "text/plain") for i in range(20)})
    result = crawl("https://fixture.test/", max_pages=100, client=FixtureClient(resources))
    assert result["coverage"]["captured_bytes"] <= 16 * 1024 * 1024
    assert len(result["pages"]) < 21
    assert any("Aggregate capture byte budget" in message for message in result["limitations"])
