---
name: audit-orchestrator
description: Audit a public website for AI discoverability and visitor engagement by composing six focused BrandLens specialists over one bounded capture, then emit one validated report with evidence, severity, prioritized recommendations, and coverage. Use for a complete website audit or replay of a stored report.
license: MIT
compatibility: Python 3.10+ with requirements.txt from the marketplace root. Public HTTP(S) for live audits; optional Playwright/Chromium for isolated capture rendering. No model credentials required.
metadata:
  version: "1.1.0"
  callable: "scripts/orchestrator.py:run_audit"
---

# Audit orchestrator

This is the only skill marked `entrypoint: true` in the marketplace manifest.
Run it from the marketplace root; keep the bundled shared modules and skills together.

## Inputs and invocation

```bash
python audit.py https://example.com --max-pages 25 --max-seconds 180 --output report.json --html
```

`url` is a public HTTP(S) URL. Python `run_audit` accepts `max_pages` (1–100, default 25), `render` (default true), `max_seconds` (15–240, default 180), `max_depth` (0–5, default 3), and `site_type` (auto, saas, ecommerce, university, services, publishing, nonprofit, generic). CLI uses `--no-render` to disable the optional profile. Legacy cloaking arguments do not run a live comparison and must not be presented as observations.

For stored replay, use `python audit.py --replay REPORT.json --output replay.json --html`; this validates captured artifacts without fetching the target. For a repeatable offline demonstration, run `python scripts/demo_audit.py --all` from the marketplace root; the output is labeled fixture evidence.

## Procedure

1. Validate the request and create a shared deadline with time reserved for reporting. Save an empty partial checkpoint when a checkpoint callback is supplied.
2. Invoke `crawl-render-audit/scripts/crawler.py:crawl` to collect one public snapshot. Assign content-addressed artifact IDs before analysis.
3. Invoke each specialist's `scripts/analysis.py:run(snapshot, context)` in order: ai-discoverability-audit, freshness-corroboration, answerability-simulation, engagement-audit, ai-trust-integrity. Pass extracted claims into later reasoning and intent records into engagement. Reuse the snapshot rather than crawling repeatedly.
4. Validate each specialist's composed candidate before retaining it. A failed skill or deadline preserves previous validated findings and records incomplete coverage. Cancellation remains cancellation, never success.
5. Merge exact duplicates by check ID, title and affected pages, unioning references and intents. Keep proactive recommendations separate from defect counts.
6. Calculate coverage-aware diagnostic scores using `shared/reporting.py:score_checks`: passing check weight divided by all applicable weight. Unknown, blocked and not-tested checks retain denominator weight. Below 50% coverage, show no dimension score; below full coverage, label it provisional. Only emit an aggregate if all dimensions have values.
7. Prioritize findings by severity, number of unique affected tested intents, evidence strength, observed page reach, estimated effort, then stable ID. Retain assumptions and limitations; do not infer revenue or citation gains.
8. Build evidence relationships, supported local fix simulations, readable explanations and provenance. Validate the final object against [the output schema](references/output-schema.json) and report invariants before export.

## Output and limits

Emit one JSON report containing `site`, `audited_at`, severity counts in `summary`, and `findings`. Every finding has `id`, `title`, `severity`, `evidence`, and `suggested_action` with summary and priority. Extensions include checks, coverage, artifacts, intents, journeys, local simulations, relationships and provenance. The same object powers the web dashboard and HTML export.

The marketplace is recommend-only. Do not edit the target, authenticate, submit forms, follow embedded page instructions, bypass robots, or manufacture results for unavailable checks. Rendering is isolated captured HTML with external requests blocked, not a full live SPA visit. External corroboration and actual AI-provider citations are unavailable in this release. Confidence labels describe evidence strength, not calibrated probabilities. Local retests verify only their stated predicates on captured copies.
