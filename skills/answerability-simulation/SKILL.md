---
name: answerability-simulation
description: Test a small site-appropriate intent suite against captured source text, emit grounded extractive answers or abstentions, and record paraphrase/segmentation sensitivity. Use after crawl and contextual claim extraction.
license: MIT
compatibility: Python 3.10+ and the bundled shared modules. Uses stored captures only; deterministic English relationship rules, no external AI provider or credentials.
metadata:
  version: "1.0.0"
  callable: "scripts/analysis.py:run"
---

Invoke `scripts/analysis.py:run(snapshot, context)` from the audit orchestrator. Read [references/procedure.md](references/procedure.md) for inputs, support rules, failure taxonomy, and configuration meanings.

Infer a site type from observed phrases, show the inference, and honor an explicit supported override. Choose at most three relevant questions with explicit required facts, success criteria, entry page, and persona assumptions. Missing public pricing is not a defect when a quote route is supported.

Return only extractive answers grounded in exact stored quotes. Support requires an explicit answer-bearing relationship, not keyword overlap or an unrelated number. Preserve source offsets, artifact IDs, missing facts, and abstentions. A failed retrieval suite does not prove the entire site's content is absent. Aligned contradictory claims require abstention.

Run both recorded paraphrases under sentence and overlapping-window segmentation. Report the tested numerator/denominator and exact configurations. Controlled returning-visitor context reuses the same public evidence and has no private history.

This is a deterministic simulator, not an actual AI-provider answer or citation measurement. English rule coverage and semantic limitations must remain visible. No `allowed-tools` grant is assumed; support varies by host. The current orchestrator calls `analysis.py`; historical LLM helper modules are not invoked.
