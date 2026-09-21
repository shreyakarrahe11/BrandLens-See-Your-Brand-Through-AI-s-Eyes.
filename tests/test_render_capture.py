"""Optional real-browser checks over captured fixtures, with no target requests."""
import importlib.util
import sys
import threading
from pathlib import Path
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills" / "crawl-render-audit" / "scripts"))
from dom_differential import render_page, render_captured_pages
from shared.budget import AuditBudget
from shared.models import Page

def test_url_only_browser_navigation_is_never_allowed():
    result = render_page("http://169.254.169.254/latest/meta-data/")
    assert not result["available"] and "stored HTML" in result["error"]

def test_offline_render_executes_inline_fact_and_blocks_network():
    if not importlib.util.find_spec("playwright"):
        pytest.skip("Optional Playwright is not installed")
    page = Page(url="https://fixture.test/", final_url="https://fixture.test/", status_code=200,
                raw_html='''<html><body><h1>Fixture</h1><div id="fact"></div>
                <a href="/pricing">Pricing</a><label for="q">Search</label><input id="q" required>
                <script>document.getElementById('fact').textContent='Pro support is available Monday to Friday.';
                fetch('http://169.254.169.254/latest/meta-data/').catch(()=>document.body.dataset.network='blocked');</script>
                <script src="http://127.0.0.1/danger.js"></script></body></html>''')
    info = render_captured_pages([page], budget=AuditBudget(seconds=30, report_reserve=0))
    if not info["available"] and "Executable doesn't exist" in info.get("error", ""):
        pytest.skip("Playwright installed but Chromium executable is not installed")
    assert info["available"], info
    assert page.rendering_available and "Pro support is available Monday to Friday." in page.visible_text_rendered
    assert 'data-network="blocked"' in page.rendered_html
    assert page.screenshot.startswith("data:image/jpeg;base64,")
    assert page.render_observations["mobile"]["width"] == 390
    assert len(page.render_observations["keyboard"]["steps"]) == 6
    assert page.render_observations["fields"][0]["label"] == "Search"
    assert info["profile"] == "offline-captured-html" and info["limitations"]

def test_renderer_cancelled_worker_is_cleaned_up():
    if not importlib.util.find_spec("playwright"):
        pytest.skip("Optional Playwright is not installed")
    page = Page(url="https://fixture.test/", final_url="https://fixture.test/", status_code=200, raw_html="<p>Fixture</p>")
    event = threading.Event()
    event.set()
    info = render_captured_pages([page], budget=AuditBudget(cancel_event=event))
    assert not info["available"] and "cancelled" in info["error"]
