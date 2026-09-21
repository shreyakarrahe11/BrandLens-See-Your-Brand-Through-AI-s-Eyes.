---
name: ai-discoverability-audit
description: Inspect a shared website capture for readable content, meaningful raw-versus-rendered fact gaps, parseable supplied JSON-LD, and entity context. Use after a bounded crawl when assessing public AI retrieval readiness.
license: MIT
compatibility: Python 3.10+ with beautifulsoup4 and the bundled shared modules. Consumes stored crawl artifacts; no network, model credentials, or browser required by this specialist.
metadata:
  version: "1.0.0"
  callable: "scripts/analysis.py:run"
---

Use `scripts/analysis.py:run(snapshot, context)` after capture artifact IDs have been assigned. The marketplace's only audit entrypoint is `audit-orchestrator`; this specialist returns its observations for composition.

Read [references/procedure.md](references/procedure.md) for the contract, applicability, and replay procedure. Inspect only the shared captured data. A raw/rendered gap must remove a task-bearing fact under the tested retrieval profile; text-volume differences alone are insufficient.

Treat optional schema and llms.txt absence as non-defects. Valid markup is not factual verification. Do not infer actual AI citations from crawl access. Return blocked/unknown/not-tested coverage when observations are missing.

Supported text-equivalent fixes copy exact known rendered facts into an isolated static HTML fixture and rerun the same fact rule. Label results **Local simulation**; never imply that this verifies live server rendering or infrastructure.

Tool permissions are host-specific. No `allowed-tools` grant is assumed: its support varies between Agent Skills hosts. The callable itself has no networking or model tool access. Legacy helper modules remain for compatibility; the orchestrator invokes `analysis.py`, not the old monolithic findings wrapper.
