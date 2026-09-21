---
name: engagement-audit
description: Replay bounded visitor paths over a stored link graph, inspect task-relevant link/form labels, identify observed broken destinations, and locally verify supported link-label changes. Use after intent simulation.
license: MIT
compatibility: Python 3.10+ with beautifulsoup4 and bundled shared modules. Receives captured pages plus orchestrator intent records; no live clicks, browser, or network access in this callable.
metadata:
  version: "1.0.0"
  callable: "scripts/analysis.py:run"
---

Invoke `scripts/analysis.py:run(snapshot, context)` with `context.intents` from answerability. Read [references/procedure.md](references/procedure.md) for graph limits, observations, output fields, and local verification.

Replay entry-to-evidence paths and direct deep-link arrivals using at most four captured link steps. Distinguish an information destination, an incomplete answer, a bounded-graph limit, and an external handoff. Never present a static path as an observed human click journey or completed application/transaction.

Inspect control associations without entering data or submitting forms. Only known task-relevant HTTP 404/410 destinations are broken-link defects. Unknown/unfetched links, blocked pages, and legitimate terminal destinations are coverage limits. Report keyboard/mobile/overlay checks as not tested unless corresponding controlled observations were captured.

A supported link-label fix uses the already captured destination title, applies only to an isolated anchor copy, and reruns the identical name check. Preserve assumptions, exact proposed diff, before/after observations, and regressions; label **Local simulation**. Never publish or apply to the live site.

Do not invent analytics, conversion impact, backtracking, or personal history. Automated label checks are partial observations, not accessibility certification. `allowed-tools` varies by host and is not a security boundary; this callable has no networking tool access. Legacy link-depth helpers remain for compatibility; current composition uses `analysis.py`.
