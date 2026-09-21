"""Optional isolated captured-HTML renderer. No live target navigation.

One disposable browser worker, all requests aborted, offline browser contexts,
CSP denies external content, WebSockets and forms. Captured inline scripts can
execute; external JS/CSS cannot, so this is explicitly a partial render profile.
"""
from __future__ import annotations
import base64
import importlib.util
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

PROFILE = "offline-captured-html"
LIMITATION = "Offline capture rendering executes captured inline scripts only; external scripts, styles, fonts, media, frames and network APIs are blocked. This is not a full live browser visit."

def _kill_worker(worker):
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(worker.pid), "/T", "/F"], capture_output=True,
                       creationflags=subprocess.CREATE_NO_WINDOW, timeout=5)
    else:
        try:
            os.killpg(worker.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    try:
        worker.kill()
    except OSError:
        pass

def render_captured_pages(pages, *, budget, progress=None):
    info = {"requested": True, "available": False, "profile": PROFILE, "pages_rendered": 0, "limitations": [LIMITATION]}
    if not importlib.util.find_spec("playwright"):
        info["error"] = "Optional Playwright package unavailable; rendered observations not assessed"
        return info
    eligible = pages[:3]
    request = json.dumps({"pages": [{"url": p.url, "html": p.raw_html[:1_048_576]} for p in eligible]})
    kwargs = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {"start_new_session": True}
    worker = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "--offline-worker"],
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              text=True, encoding="utf-8", **kwargs)
    # communicate with short timeouts checks cancellation without abandoning a process tree.
    deadline = time.monotonic() + min(25, budget.remaining())
    first = True
    try:
        while True:
            budget.check()
            if time.monotonic() >= deadline:
                raise TimeoutError("Offline renderer reached its 25-second worker budget")
            try:
                output, error = worker.communicate(input=request if first else None, timeout=.25)
                break
            except subprocess.TimeoutExpired:
                first = False
        if worker.returncode:
            info["error"] = "Offline browser worker unavailable: " + error[-300:]
            return info
        payload = json.loads(output)
        info.update({k: payload[k] for k in ("browser_version", "error") if k in payload})
        for page, result in zip(eligible, payload.get("pages", [])):
            page.render_observations = {k: v for k, v in result.items() if k not in {"html", "text", "screenshot"}}
            page.render_observations["profile"] = PROFILE
            page.render_observations["limitations"] = [LIMITATION]
            if not result.get("available"):
                continue
            page.rendering_available = True
            page.rendered_html, page.visible_text_rendered = result["html"], result["text"]
            page.screenshot = result.get("screenshot")
            page.representation_profile = "raw-http+offline-captured-html"
            info["pages_rendered"] += 1
            if progress:
                progress({"phase": "render", "pages_captured": len(pages), "message": f"Rendered {info['pages_rendered']} stored page(s) with external network disabled"})
        info["available"] = bool(info["pages_rendered"])
        if not info["available"] and not info.get("error"):
            info["error"] = "No captured page could be rendered within the restricted profile"
        return info
    except Exception as exc:
        _kill_worker(worker)
        info["error"] = str(exc)
        return info
    finally:
        if worker.poll() is None:
            _kill_worker(worker)
        for stream in (worker.stdin, worker.stdout, worker.stderr):
            if stream:
                stream.close()

def _worker(payload):
    from playwright.sync_api import sync_playwright
    # Host resolver and proxy restrictions supplement Playwright routing. This
    # is defense in depth, not a claim of OS/network namespace isolation.
    args = ["--disable-background-networking", "--disable-component-update", "--disable-sync", "--no-first-run",
            "--disable-extensions", "--disable-default-apps", "--disable-features=MediaRouter", "--metrics-recording-only",
            "--host-resolver-rules=MAP * ~NOTFOUND", "--proxy-server=http://127.0.0.1:9",
            "--force-webrtc-ip-handling-policy=disable_non_proxied_udp", "--js-flags=--max-old-space-size=96"]
    configured = os.environ.get("BRANDLENS_BROWSER_PATH", "")
    chrome = Path("C:/Program Files/Google/Chrome/Application/chrome.exe")
    options = {"headless": True, "args": args, "timeout": 8000}
    if configured:
        options["executable_path"] = configured
    elif chrome.is_file():
        options["executable_path"] = str(chrome)
    results = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(**options)
        try:
            version = browser.version
            for captured in payload.get("pages", [])[:3]:
                context = browser.new_context(viewport={"width": 1280, "height": 800}, offline=True,
                                              service_workers="block", accept_downloads=False, java_script_enabled=True)
                context.route("**/*", lambda route: route.abort())
                if hasattr(context, "route_web_socket"):
                    context.route_web_socket("**/*", lambda websocket: websocket.close())
                page = context.new_page()
                page.set_default_timeout(2000)
                page.on("dialog", lambda dialog: dialog.dismiss())
                context.on("page", lambda popup: popup.close() if popup != page else None)
                try:
                    # Put CSP before any target bytes. The original HTML remains
                    # separately captured; this policy wrapper is disclosed.
                    csp = "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; connect-src 'none'; form-action 'none'; frame-src 'none'; base-uri 'none'; object-src 'none'"
                    html = '<meta http-equiv="Content-Security-Policy" content="' + csp + '">' + captured["html"]
                    page.set_content(html, wait_until="domcontentloaded", timeout=3000)
                    page.wait_for_timeout(120)
                    observations = page.evaluate("""() => {
                      const visible = e => !!(e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden');
                      const fields = [...document.querySelectorAll('input:not([type=hidden]),textarea,select')].slice(0,40).map(e => ({tag:e.tagName.toLowerCase(),type:e.type||'',required:e.required,label:e.getAttribute('aria-label')||[...e.labels||[]].map(l=>l.innerText).join(' '),id:e.id}));
                      const fixed = [...document.querySelectorAll('body *')].slice(0,2000).filter(e=>visible(e)&&getComputedStyle(e).position==='fixed').map(e=>({text:e.innerText.slice(0,150),width:Math.round(e.getBoundingClientRect().width),height:Math.round(e.getBoundingClientRect().height)})).slice(0,10);
                      return {html:document.documentElement.outerHTML.slice(0,1048576),text:(document.body?.innerText||'').slice(0,200000),fields,overlays:fixed,viewport:{width:innerWidth,height:innerHeight},horizontal_overflow:document.documentElement.scrollWidth>innerWidth+2};
                    }""")
                    path = []
                    for _ in range(6):
                        page.keyboard.press("Tab")
                        path.append(page.evaluate("""() => {const e=document.activeElement;return {tag:e.tagName.toLowerCase(),label:(e.getAttribute('aria-label')||e.innerText||'').slice(0,100),href:e.getAttribute('href'),visible:!!e.getClientRects().length}}"""))
                    observations["keyboard"] = {"status": "observed", "steps": path, "scope": "First six Tab stops; no activation or form submission"}
                    observations["screenshot"] = "data:image/jpeg;base64," + base64.b64encode(page.screenshot(type="jpeg", quality=45, timeout=2000)).decode()
                    page.set_viewport_size({"width": 390, "height": 844})
                    observations["mobile"] = page.evaluate("""() => ({width:innerWidth,horizontal_overflow:document.documentElement.scrollWidth>innerWidth+2,scope:'390px offline capture; external CSS unavailable'})""")
                    observations["available"] = True
                    results.append(observations)
                except Exception as exc:
                    results.append({"available": False, "error": str(exc)[:300]})
                finally:
                    context.close()
            return {"pages": results, "browser_version": version}
        finally:
            browser.close()

if __name__ == "__main__" and "--offline-worker" in sys.argv:
    try:
        print(json.dumps(_worker(json.loads(sys.stdin.read()))))
    except Exception as exc:
        print(json.dumps({"pages": [], "error": "Optional browser unavailable: " + str(exc)[:400]}))
