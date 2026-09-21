"""Run labeled offline cases through the real composed engine.

Usage: python tests/evaluate_specialists.py --output examples/evaluation.json
The output reports observed case-level check decisions; it is not a population
estimate and never claims general benchmark accuracy.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import platform
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from shared.models import Page
from shared.text_utils import (extract_headings, extract_internal_links, extract_structured_data,
    extract_title, extract_visible_text, soup_of)


def engine():
    spec = importlib.util.spec_from_file_location("brandlens_composition_eval", ROOT / "skills/audit-orchestrator/scripts/composition.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_cases(split):
    return json.loads((ROOT / f"tests/fixtures/analysis_{split}.json").read_text(encoding="utf-8"))["cases"]


def make_snapshot(case):
    captured_at = "2026-09-11T12:00:00+00:00"
    pages = []
    for source in case["pages"]:
        url = "https://fixture.example" + source["path"]
        soup = soup_of(source["html"])
        page = Page(url=url, final_url=url, status_code=source.get("status", 200), content_type="text/html",
            raw_html=source["html"], page_role=source.get("role", "other"), title=extract_title(soup),
            visible_text_raw=extract_visible_text(soup), headings=extract_headings(soup), internal_links=extract_internal_links(soup, url),
            structured_data=extract_structured_data(soup), captured_at=captured_at, capture_id="fixture-" + case["id"])
        if source.get("rendered_html"):
            page.rendered_html = source["rendered_html"]
            page.visible_text_rendered = extract_visible_text(soup_of(page.rendered_html))
            page.rendering_available = True
            page.representation_profile = "synthetic-declared-rendered-fixture"
        pages.append(page)
    return {"base_url": "https://fixture.example/", "pages": pages, "captured_at": captured_at, "capture_id": "fixture-" + case["id"],
        "skipped_by_robots": case.get("skipped_by_robots", []), "fetch_errors": case.get("fetch_errors", []), "mode": "fixture",
        "limitations": ["Synthetic labeled fixture; no public network requests or actual browser captures."]}


def evaluate_case(case, composition=None):
    composition = composition or engine()
    config = composition.validate_request("https://fixture.example/", max_pages=10, render=False, site_type=case["site_type"])
    report = composition.analyze_snapshot(make_snapshot(case), config).to_dict()
    ids = [item["check_id"] for item in report["findings"]]
    decisions = []
    for prefix in case["expected"].get("finding_prefixes", []):
        decisions.append({"check": prefix, "expected": "finding", "observed": "finding" if any(i.startswith(prefix) for i in ids) else "none"})
    for prefix in case["expected"].get("absent_prefixes", []):
        decisions.append({"check": prefix, "expected": "none", "observed": "finding" if any(i.startswith(prefix) for i in ids) else "none"})
    intents = {item["key"]: item for item in report["intents"]}
    task_results = [{"intent": key, "expected": status, "observed": intents.get(key, {}).get("status", "missing")} for key, status in case["expected"].get("intents", {}).items()]
    errors = []
    for kind in case["expected"].get("local_improvements", []):
        if not any(fix["kind"] == kind and fix["test"]["outcome"] == "improved" for fix in report["local_simulations"]):
            errors.append("No improved local simulation for " + kind)
    if case["expected"].get("handoff") and not any(journey["handoffs"] for journey in report["journeys"]):
        errors.append("Expected an external handoff observation")
    failed_skills = [run for run in report["provenance"]["skill_runs"] if run["status"] != "completed"]
    if failed_skills:
        errors.append("Specialist failure: " + repr(failed_skills))
    return {"case": case["id"], "check_decisions": decisions, "intent_results": task_results, "errors": errors,
        "duration_seconds": report["provenance"]["timings"]["duration_seconds"], "report": report}


def evaluate():
    started = time.monotonic()
    composition = engine()
    results = {}
    for split in ("development", "heldout"):
        cases = [evaluate_case(case, composition) for case in load_cases(split)]
        by_check = {}
        for case in cases:
            for decision in case["check_decisions"]:
                row = by_check.setdefault(decision["check"], {"true_positive": 0, "true_negative": 0, "false_positive": 0, "miss": 0})
                row["true_positive" if decision["expected"] == decision["observed"] == "finding" else "true_negative" if decision["expected"] == decision["observed"] == "none" else "false_positive" if decision["observed"] == "finding" else "miss"] += 1
        task_results = [item for case in cases for item in case["intent_results"]]
        results[split] = {"cases": [{k: v for k, v in case.items() if k != "report"} for case in cases], "per_check": by_check,
            "task_label_agreement": {"correct": sum(item["expected"] == item["observed"] for item in task_results), "tested": len(task_results)},
            "observed_supported_tasks": {"supported": sum(item["observed"] == "supported" for item in task_results), "tested": len(task_results)}}
    return {"kind": "synthetic_fixture_evaluation", "configuration": {"python": platform.python_version(), "machine": platform.platform(), "processor": platform.processor(), "network": "none", "max_pages": 10, "rendering": "declared fixture pair only", "models": "none"},
        "duration_seconds": round(time.monotonic() - started, 3), "splits": results,
        "limitations": ["Small, intentionally narrow synthetic fixtures; no estimate of real-world accuracy or external AI behavior.", "Held-out content is stored separately; labels are human-authored test expectations, not model judgments."]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    results = evaluate()
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(json.dumps(results, indent=2))
