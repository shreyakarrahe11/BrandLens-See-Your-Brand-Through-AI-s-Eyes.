# Implementation map

See `project-review.md` for the requirement-by-requirement status and `verification.md` for measured checks. The authoritative Adobe brief was available during this review.

- Marketplace: `marketplace.json`, `skills/*/SKILL.md`, executable specialist scripts.
- Composition and contract: `skills/audit-orchestrator/scripts/composition.py`, `shared/reporting.py`, output JSON Schema.
- Network/capture/budget: `shared/network_policy.py`, `shared/http_client.py`, `shared/budget.py`, crawl-render skill.
- Local simulation: `shared/local_simulation.py`.
- API/persistence: `shared/web_api.py`, `shared/run_store.py`, `shared/audit_worker.py`.
- Website: existing `website/*.html`, `audit.js`, `dashboard.js`, evidence dialogs, and existing CSS.
- Fresh demo: `POST /api/demo/run`, `scripts/demo_audit.py`, fixed in-memory fixtures.
- Setup: `launch.py`, Windows launchers, `start.sh`, separated requirements.
- Reproducible packaging: `scripts/package_project.py`.
- Regression checks: existing engine tests plus `tests/test_ui_browser.py` and fresh-fixture API tests.
