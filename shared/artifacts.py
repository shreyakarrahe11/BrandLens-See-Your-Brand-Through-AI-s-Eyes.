"""Content-addressed captured data. A hash identifies bytes; it does not establish truth."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def add_artifact(registry, *, kind, content, source_url, captured_at, capture_id="", **details):
    if not isinstance(content, str):
        content = json.dumps(content, ensure_ascii=False, sort_keys=True)
    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
    identity = hashlib.sha256(f"{source_url}\n{kind}\n{digest}".encode()).hexdigest()[:24]
    artifact_id = f"ev-{identity}"
    registry[artifact_id] = dict(id=artifact_id, kind=kind, content=content,
        source_url=source_url, captured_at=captured_at, capture_id=capture_id,
        sha256=digest, encoding="utf-8", **details)
    return artifact_id


def capture_snapshot(snapshot):
    """Assign evidence IDs once, before specialist work. No network calls."""
    registry = snapshot.setdefault("artifacts", {})
    snapshot.setdefault("captured_at", utc_now())
    for page in snapshot.get("pages", []):
        captured_at = getattr(page, "captured_at", "") or snapshot["captured_at"]
        capture_id = getattr(page, "capture_id", "") or snapshot.get("capture_id", "")
        def record(kind, content, **kwargs):
            return add_artifact(registry, kind=kind, content=content,
                source_url=page.final_url or page.url, captured_at=captured_at,
                capture_id=capture_id, **kwargs)
        page.raw_html_id = record("raw_html", page.raw_html, selector="document")
        page.raw_text_id = record("raw_text", page.visible_text_raw, selector="body", representation="raw-http")
        page.rendered_text_id = ""
        page.rendered_html_id = ""
        if page.rendered_html is not None:
            page.rendered_html_id = record("rendered_html", page.rendered_html, selector="document")
            page.rendered_text_id = record("rendered_text", page.visible_text_rendered or "", selector="body",
                representation=getattr(page, "representation_profile", "isolated-captured-html"))
        page.observation_id = record("page_observation", dict(status_code=page.status_code,
            final_url=page.final_url, requested_url=page.url, content_type=page.content_type,
            canonical_hint=page.canonical_url, redirects=getattr(page, "redirects", []),
            crawl_depth=getattr(page, "crawl_depth", 0), discovery_path=getattr(page, "discovery_path", []),
            links=getattr(page, "links", []), headings=page.headings, structured_data=page.structured_data,
            render_observations=getattr(page, "render_observations", {})))
        screenshot = getattr(page, "screenshot", None)
        if screenshot:
            page.screenshot_id = record("screenshot", screenshot, media_type="image/jpeg" if screenshot.startswith("data:image/jpeg") else "image/png", content_encoding="data-url" if screenshot.startswith("data:") else "base64")
    return registry


def verify_artifacts(artifacts):
    for key, artifact in artifacts.items():
        if key != artifact["id"]:
            raise ValueError("Artifact ID mismatch")
        if hashlib.sha256(artifact["content"].encode("utf-8")).hexdigest() != artifact["sha256"]:
            raise ValueError(f"Captured bytes changed for {key}")


def validate_quote(quote, artifacts):
    ref = quote.get("evidence_ref") or quote.get("artifact_id") or quote.get("evidence_id") or next(iter(quote.get("evidence_refs", [])), None)
    if ref not in artifacts:
        raise ValueError(f"Quote references missing artifact: {ref}")
    text = artifacts[ref]["content"]
    excerpt = quote.get("quote", quote.get("text", ""))
    if not excerpt or excerpt not in text:
        raise ValueError("Quoted evidence is not in its captured source")
    start, end = quote.get("start"), quote.get("end")
    if start is not None and (not isinstance(start, int) or not isinstance(end, int) or text[start:end] != excerpt):
        raise ValueError("Quote offsets do not match captured source")
