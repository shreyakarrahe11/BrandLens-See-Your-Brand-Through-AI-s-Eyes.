#!/usr/bin/env python3
"""Generate clearly labeled fixture reports through the real marketplace composition."""
import argparse
import json
import time
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "skills/audit-orchestrator/scripts"))
from composition import analyze_snapshot, load_skill, validate_request
from shared.budget import AuditBudget
from shared.run_store import atomic_json
from fixture_client import FixtureClient
from html_report import render_html_report


def generate(name="brandlens_demo", render=True, *, cancel_event=None, progress=None, checkpoint=None):
    if name not in {"brandlens_demo", "site_good", "site_weak"}:
        raise ValueError("Unknown bundled demonstration")
    started = time.monotonic()
    config = validate_request("https://fixture.test/index.html", max_pages=10, render=render, max_seconds=60, max_depth=3, site_type="saas" if name=="brandlens_demo" else "auto")
    client = FixtureClient.from_directory(ROOT / "tests/fixtures" / name)
    budget = AuditBudget(seconds=60, cancel_event=cancel_event)
    snapshot = load_skill("crawl-render-audit", "crawler.py").crawl(config["url"], max_pages=10, render=render, budget=budget, client=client, progress=progress)
    snapshot["mode"] = "fixture_replay"
    snapshot["limitations"].append("Synthetic local fixture, never a live brand measurement. The in-memory test transport cannot access the network.")
    report = analyze_snapshot(snapshot, config, budget=budget, progress=progress, checkpoint=checkpoint, started=started,
        crawl_run={"skill":"crawl-render-audit", "status":"completed", "method":"in-memory fixture capture"}).to_dict()
    report["provenance"]["fixture"] = name
    if checkpoint:
        checkpoint(report)
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-render", action="store_true")
    parser.add_argument("--all", action="store_true", help="Also refresh existing good/weak fixture reports")
    args = parser.parse_args()
    for source, filename in [("brandlens_demo", "brandlens-demo")] + ([("site_good","sample-audit-good"),("site_weak","sample-audit-weak")] if args.all else []):
        report = generate(source, not args.no_render)
        atomic_json(ROOT / "examples" / (filename + ".json"), report)
        (ROOT / "examples" / (filename + ".html")).write_text(render_html_report(report), encoding="utf-8")
        print(json.dumps({"file": filename, "status": report["audit_status"], "findings":len(report["findings"]), "rendered":report["coverage"]["pages_rendered"], "skills": report["provenance"]["skill_runs"], "limitations": [s for s in report["limitations"] if "unavailable:" in s]}))


if __name__ == "__main__":
    main()
