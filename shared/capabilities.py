"""Capability reporting never treats installed dependencies as observed provider answers."""
import importlib.util
import os
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def browser_executable():
    configured = os.environ.get("BRANDLENS_BROWSER_PATH")
    if configured:
        return configured if Path(configured).is_file() else None
    chrome = Path("C:/Program Files/Google/Chrome/Application/chrome.exe")
    if chrome.is_file():
        return str(chrome)
    # Inspect install locations without starting an event loop/browser on every report.
    import sys
    custom = os.environ.get("PLAYWRIGHT_BROWSERS_PATH")
    if custom and custom != "0":
        cache = Path(custom)
    elif sys.platform == "win32":
        cache = Path(os.environ.get("LOCALAPPDATA", str(Path.home()/"AppData/Local"))) / "ms-playwright"
    elif sys.platform == "darwin":
        cache = Path.home()/"Library/Caches/ms-playwright"
    else:
        cache = Path(os.environ.get("XDG_CACHE_HOME", str(Path.home()/".cache"))) / "ms-playwright"
    for pattern in ("chromium-*/chrome-linux*/chrome", "chromium-*/chrome-win*/chrome.exe", "chromium-*/chrome-mac*/Chromium.app/Contents/MacOS/Chromium"):
        candidates = sorted(cache.glob(pattern), reverse=True)
        if candidates:
            return str(candidates[0])
    return None


def capabilities():
    playwright = importlib.util.find_spec("playwright") is not None
    browser = browser_executable()
    chrome = Path("C:/Program Files/Google/Chrome/Application/chrome.exe")
    return {
        "deterministic_audit": {"status": "available", "method": "Shared capture with deterministic specialist checks"},
        "rendering": {"status": "available" if playwright and bool(browser) else "optional",
            "method": "Isolated captured HTML; external network blocked",
            "detail": "Actual launch and page coverage are reported per run; external JavaScript apps may remain untested."},
        "external_corroboration": {"status": "unavailable", "reason": "No independent public search adapter is configured in this release."},
        "model_answers": {"status": "unavailable", "reason": "Grounded extractive simulation is used; no model provider is invoked."},
        "observed_ai_citations": {"status": "not_assessed", "reason": "No real provider citation collection method is configured."},
        "network_isolation": {"status": "application_enforced", "reason": "Pinned public destinations for HTTP; browser capture replay blocks all network. OS/container egress policy is deployment-specific."},
    }
