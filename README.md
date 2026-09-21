# BrandLens — Evidence-First Behavioral AI Readiness Auditor

## What it does

BrandLens audits a public website to answer four practical questions:

**Can an AI agent find it? Understand it? Trust it? Can a visitor successfully use it?**

It combines deterministic website evidence with behavioral simulations and produces one evidence-backed report containing findings, severity, suggested actions, and verification guidance.

> **Evidence first. Behavior second. Score last.**

## Skills

| Skill | Role |
|---|---|
| `audit-orchestrator` | Entrypoint. Coordinates the audit and combines outputs into one report. |
| `crawl-render-audit` | Safely discovers and fetches pages, including rendered-page evidence when enabled. |
| `ai-discoverability-audit` | Checks whether important information is machine-readable, reachable, and extractable. |
| `freshness-corroboration` | Evaluates freshness and whether important claims have supporting/corroborating evidence. |
| `answerability-simulation` | Tests realistic questions using only evidence extracted from the audited site. |
| `engagement-audit` | Evaluates realistic visitor intents, paths, dead ends, and task completion signals. |
| `ai-trust-integrity` | Looks for trust/integrity exposure such as hidden or instruction-like machine-readable content. |

## How the entrypoint composes them

```text
Public URL
   ↓
audit-orchestrator
   ├── crawl-render-audit
   ├── ai-discoverability-audit
   ├── freshness-corroboration
   ├── answerability-simulation
   ├── engagement-audit
   └── ai-trust-integrity
   ↓
Evidence-backed findings
   ↓
Severity + prioritized actions + verification
   ↓
One audit report
```

The orchestrator is the **single designated marketplace entrypoint**. The focused skills provide independent evidence and analysis that the orchestrator composes into the final report.

## Quick start

From the marketplace root:

```bat
python launch.py
```

For a direct CLI audit:

```bat
python audit.py https://example.com
```

The web interface accepts a public URL and runs the audit in read-only mode.

## Report

The report includes the audited site, audit timestamp, summary/severity counts, findings, evidence, suggested actions, and supporting audit information.

BrandLens is deliberately **recommend-only**: it does not log into sites, modify live content, submit forms that change state, or perform destructive actions.

## Detailed briefing

For the complete problem framing, architecture, methodology, novelty, scoring rationale, examples, engineering approach, limitations, and judge-oriented explanation, see:

**`BRIEFING.md`**

## Design principle

**FIND → UNDERSTAND → TEST → PROVE → PRIORITIZE → FIX → VERIFY**

BrandLens is designed to make website AI-readiness actionable rather than turning a checklist into a score.

### Final validation evidence
- Engineering suite: **131 passed, 2 skipped** (optional browser/Chromium coverage).
- Synthetic development + held-out specialist evaluation: **26/26 task labels correct; 0 false positives; 0 misses** across the labeled check decisions.
- These are internal fixture results, not a claim of real-world accuracy or AI-provider citation performance.
- A live Buffer run on a Windows environment previously completed with 24 pages reviewed in about 59 seconds and a provisional 90/100 report.
