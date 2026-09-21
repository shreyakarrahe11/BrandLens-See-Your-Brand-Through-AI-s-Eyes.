#!/usr/bin/env python3
"""
CLI entrypoint for the Brand AI-Readiness Audit Marketplace.

Usage:
    python audit.py https://example.com
    python audit.py https://example.com --max-pages 25 --output report.json
    python audit.py https://example.com --no-render --no-cloaking-check --verbose

This script's only job is argument parsing and invoking the
audit-orchestrator entrypoint skill -- it contains no audit logic itself.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO_ROOT / "skills" / "audit-orchestrator" / "scripts"))

from orchestrator import run_audit  # noqa: E402
from html_report import render_html_report  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit a website for AI discoverability and on-site engagement.")
    parser.add_argument("url", nargs="?", help="Public website URL to audit, e.g. https://example.com")
    parser.add_argument("--max-pages", type=int, default=25, help="Maximum pages to crawl (default: 25)")
    parser.add_argument("--output", default="report.json", help="Output JSON path (default: report.json)")
    parser.add_argument("--no-render", action="store_true", help="Skip raw-vs-rendered DOM analysis")
    parser.add_argument("--max-seconds", type=int, default=180, help="Global budget, 15–240 seconds including reporting reserve")
    parser.add_argument("--max-depth", type=int, default=3, help="Crawl depth from entry page, 0–5")
    parser.add_argument("--site-type", default="auto", choices=["auto","saas","ecommerce","university","services","publishing","nonprofit","generic"])
    parser.add_argument("--replay", help="Validate and export a saved report without fetching its website")
    parser.add_argument("--no-cloaking-check", action="store_true", help="Skip the user-agent content-forking check")
    parser.add_argument("--json", action="store_true", help="Print the report JSON to stdout in addition to writing it")
    parser.add_argument("--html", action="store_true", help="Also write a human-readable HTML report next to the JSON output")
    parser.add_argument("--verbose", action="store_true", help="Enable verbose logging")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    log = logging.getLogger("audit-cli")

    if args.replay:
        from shared.reporting import validate_report
        data = json.loads(Path(args.replay).read_text(encoding="utf-8"))
        validate_report(data)
        Path(args.output).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        if args.html:
            Path(args.output).with_suffix(".html").write_text(render_html_report(data), encoding="utf-8")
        log.info("Validated stored replay; no network requests: %s", args.output)
        return 0
    if not args.url or not args.url.startswith(("http://", "https://")):
        log.error("URL must start with http:// or https://")
        return 1

    log.info("Starting audit of %s (max_pages=%d, render=%s)", args.url, args.max_pages, not args.no_render)

    try:
        import signal
        import threading
        from shared.run_store import atomic_json
        cancel_event = threading.Event()
        signal.signal(signal.SIGINT, lambda *_: cancel_event.set())
        result = run_audit(
            args.url,
            max_pages=args.max_pages,
            render=not args.no_render,
            run_cloaking_check=False,
            max_seconds=args.max_seconds, max_depth=args.max_depth, site_type=args.site_type,
            cancel_event=cancel_event,
            checkpoint=lambda data: atomic_json(Path(args.output), data),
        )
    except Exception:
        log.exception("Audit failed with an unhandled exception")
        return 2

    data = result.to_dict()
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, default=str)

    log.info(
        "Audit finished in %.2fs: %d findings (overall score: %s). Report written to %s",
        data["audit_metadata"].get("duration_seconds", 0),
        data["summary"]["total_findings"],
        data["overall_score"],
        args.output,
    )

    if args.html:
        html_path = str(Path(args.output).with_suffix(".html"))
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(render_html_report(data))
        log.info("Human-readable HTML report written to %s", html_path)

    if args.json:
        print(json.dumps(data, indent=2, default=str))

    return 0


if __name__ == "__main__":
    sys.exit(main())
