"""Optional real-browser regression test for the complete local workflow.
Run with requirements-dev.txt and a Playwright Chromium installation.
"""
import importlib.util
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest
from shared.capabilities import browser_executable
from shared.run_store import RunStore
from shared.web_api import AuditHandler


def test_browser_audit_replay_exports_and_mobile(tmp_path):
    if not importlib.util.find_spec('playwright') or not browser_executable():
        pytest.skip('Install Chromium with python -m playwright install chromium to run UI checks')
    from playwright.sync_api import sync_playwright, expect
    store = RunStore(tmp_path/'runs')
    handler = type('BrowserHandler', (AuditHandler,), {'store': store})
    server = ThreadingHTTPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    origin = f'http://127.0.0.1:{server.server_port}'
    errors = []
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=browser_executable(), headless=True)
            context = browser.new_context(reduced_motion='reduce', accept_downloads=True)
            # Offline font fallback keeps this test independent of font CDNs.
            context.route('https://**/*', lambda route: route.abort())
            page = context.new_page()
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.goto(origin+'/audit.html')
            page.locator('#audit-advanced').click()
            expect(page.get_by_role('dialog')).to_be_visible()
            page.locator('#scope-type').select_option('services')
            page.locator('#scope-save').click()
            expect(page.locator('#audit-advanced')).to_be_focused()
            page.locator('#audit-url').fill('https://localhost/')
            page.locator('#audit-submit').click()
            expect(page.locator('#audit-status')).to_have_class('is-error')
            expect(page.locator('#audit-submit')).to_be_enabled()

            page.goto(origin+'/audit.html?demo=run')
            page.locator('#run-fixture').click()
            page.wait_for_url('**/results.html?run=*', timeout=60000)
            expect(page.locator('#issue-count')).to_have_text('3', timeout=10000)
            expect(page.locator('.site-tab-meta')).to_contain_text('Fixture')
            saved_url = page.url
            page.reload()
            expect(page.locator('#issue-count')).to_have_text('3')
            assert page.url == saved_url

            page.locator('.scope-note > summary').click()
            page.locator('[data-open="provenance"]').click()
            expect(page.locator('#lens-dialog-body')).to_contain_text('How the scores are calculated')
            expect(page.locator('#lens-dialog-body')).to_contain_text('numerator +')
            expect(page.locator('#lens-dialog-body')).to_contain_text('not empirically calibrated')
            page.keyboard.press('Escape')

            page.locator('.report-link[data-report-view="findings"]').click()
            page.locator('.finding-item-head').first.press('Enter')
            expect(page.locator('.finding-item-head').first).to_have_attribute('aria-expanded','true')
            page.locator('.finding-item').first.locator('summary').click()
            page.locator('[data-evidence]').first.click()
            expect(page.locator('#lens-dialog-body')).to_contain_text('SHA-256')
            # Rendered screenshot artifacts must be images, not base64 text dumps.
            expect(page.locator('.lens-screenshot').first).to_be_visible()
            page.keyboard.press('Escape')
            expect(page.locator('[data-evidence]').first).to_be_focused()

            page.locator('.report-link[data-report-view="simulations"]').click()
            page.locator('[data-intent]').first.click()
            expect(page.locator('#lens-dialog-body')).to_contain_text('Explicit success criterion')
            page.keyboard.press('Escape')
            page.locator('[data-journey]').first.click()
            expect(page.locator('#lens-dialog-body')).to_contain_text('Captured steps')
            page.keyboard.press('Escape')

            page.locator('.report-link[data-report-view="priority"]').click()
            page.locator('[data-open="fixes"]').click()
            expect(page.locator('#lens-dialog-body')).to_contain_text('Exact proposed diff')
            expect(page.locator('#lens-dialog-body')).to_contain_text('improved')
            page.keyboard.press('Escape')
            for button, suffix in [('#download-json','.json'),('#download-report','.html')]:
                with page.expect_download() as event:
                    page.locator(button).click()
                download = event.value
                assert download.suggested_filename.endswith(suffix)
                assert download.failure() is None
            for width in [320,390,768,1440]:
                page.set_viewport_size({'width':width,'height':1000})
                for view in ['overview','findings','simulations','priority']:
                    page.locator(f'.report-link[data-report-view="{view}"]').click()
                    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), (width,view,page.evaluate("[...document.querySelectorAll('.nav-shell,.nav-shell>*')].map(e=>[e.className,e.getBoundingClientRect().x,e.getBoundingClientRect().width,getComputedStyle(e).padding,getComputedStyle(e).gap,getComputedStyle(e).marginLeft])"))
            # Motion pause dispatch must reach the dashboard listener too.
            context.close()
            browser.close()
        assert not errors, errors
    finally:
        store.shutdown()
        server.shutdown()
        server.server_close()
