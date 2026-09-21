# Test BrandLens yourself

Use this checklist on the laptop you will present from. A completed local test is more useful than assuming another machine's results will transfer. Record failures; do not change expected results merely to make a test pass.

## 1. Start from the delivered ZIP

- [ ] Extract the whole ZIP to a new folder. Do not run files from inside the archive.
- [ ] Install Python 3.10+ with PATH enabled, then double-click `Start website.cmd` on Windows. On macOS/Linux run `python3 launch.py`.
- [ ] First-time dependency installation succeeds. It needs internet; later fixture runs do not need a model API key.
- [ ] The browser opens `http://127.0.0.1:8765`. Keep the terminal open. Do not double-click `index.html`.
- [ ] Install optional rendering with `Enable rendering.cmd`, or `python3 launch.py --render --setup-only`, and restart the app.

If port 8765 is busy, use `py -3 launch.py --port 8766` and substitute that port in every URL below. Stop the app with Ctrl+C.

## 2. Fresh demonstration: approximately five minutes

| Action | Expected observation |
| --- | --- |
| Open `/audit.html?demo=run`, click Run example audit | Progress appears; a report opens automatically. It is identified as a fixture/demo, not a live brand measurement. |
| Inspect Overview | Captured pages, findings and coverage are visible. Unknown dimensions may prevent an aggregate score. |
| With rendering enabled, inspect main fixture findings | Recorded baseline: 3 findings covering raw/rendered fact availability, incomplete pricing answer and an unnamed navigation link. A different runtime/profile should be investigated, not hidden. |
| Expand an issue and its evidence | Actual text references appear; captured screenshots display as images where rendering ran. |
| Open Customer questions / Intent Lab | Source-supported answer information and uncertainty are inspectable. No claim of a real model-provider response. |
| Inspect the recorded journey | The path is tied to captured navigation evidence; it is not a real customer session. |
| Open Your action plan and supported local verification | A diff and before/after check result appear. Supported fixture transformations should show improvement. |
| Download JSON and HTML | Both files download and open. JSON has `site`, `audited_at`, `summary`, `findings`; each finding has severity, evidence and an action with priority. |
| Refresh the report | The saved result remains accessible. |

Without rendering, do not require rendered screenshots or the same three findings. The report should explain unavailable coverage. A zero-finding report is not automatically a fault; findings depend on evidence and site content.

## 3. Interaction and resilience

- [ ] Open/close advanced settings with keyboard navigation; focus remains usable.
- [ ] Try an invalid URL. An understandable validation error appears and the form remains usable.
- [ ] Start an allowed public audit with a small page limit, then cancel if it is still running. It settles to an explicit status; do not expect a completed full report from a cancelled run.
- [ ] Return to a saved run from history.
- [ ] Toggle the motion control. Check reduced-motion settings if available on your OS.
- [ ] Use browser device emulation at 320, 390, 768 and 1440 px. Navigation, dialogs and the four report views remain usable without page-level horizontal overflow.
- [ ] Inspect browser DevTools Console for uncaught exceptions during these actions. Record screenshots and exact steps for any error.

## 4. Public-site validation: required before claiming real-world performance

Use a public site you own or are permitted to audit. Start with 10 pages and the relevant site type. `https://example.com` can check basic transport, but its minimal content makes it a poor feature demonstration.

- [ ] Record the URL, date, machine, network, page limit and rendering mode.
- [ ] Confirm the report contains genuinely captured public pages. A zero-page partial report is an access limitation, not a successful site assessment.
- [ ] Measure wall-clock time from submission to final status. Record how many completed runs meet Adobe's typical-site five-minute target.
- [ ] Manually open each claimed problem and compare its evidence, scope and suggested action with the source page.
- [ ] Label each finding confirmed, false positive or uncertain. Review a sample of passed checks and known seeded problems too, to find misses.
- [ ] Repeat on different permitted site types. Keep the failures and coverage limitations in your results.
- [ ] Export the JSON and HTML and complete `docs/FIELD_TEST_RECORD.md`.

Robots denial, network failures and unsupported external-script rendering must remain visible. Do not bypass restrictions or describe a partial audit as exhaustive. A script-heavy live page can differ from this tool's isolated inline-script capture.

## 5. Automated engineering checks

Run commands from the extracted project folder. These are engineering tests, separate from the browser demonstration. Installing test dependencies and Chromium requires internet and sufficient local disk space.

Windows Command Prompt:

```bat
py -3 launch.py --setup-only
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m playwright install chromium
.venv\Scripts\python.exe -m pytest -q
.venv\Scripts\python.exe tests\evaluate_specialists.py --output var\self-test-evaluation.json
.venv\Scripts\python.exe scripts\package_project.py
```

macOS/Linux:

```bash
python3 launch.py --setup-only
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m playwright install chromium
.venv/bin/python -m pytest -q
.venv/bin/python tests/evaluate_specialists.py --output var/self-test-evaluation.json
.venv/bin/python scripts/package_project.py
```

Read the pytest summary: failures need investigation; skipped browser tests do not verify browser behavior. The recorded environment passed 119 tests. Inspect evaluation JSON for per-case errors and false positives/misses; successful file creation alone is not an accuracy pass. Packaging validates sample schemas, manifest entrypoint count, ZIP integrity and size, not live-site quality.

## Ready-to-present checklist

- [ ] Fresh rendered demonstration works on the actual laptop.
- [ ] Backup HTML/JSON reports are saved outside temporary browser downloads.
- [ ] At least some permitted public-site results have been manually reviewed, with limitations recorded.
- [ ] Setup steps work from a fresh extraction.
- [ ] Presentation distinguishes implemented capabilities, profile limitations and future work.
- [ ] Final ZIP contains source, marketplace manifest, skills and guides, but no environment, browser binaries, personal runs or credentials.

See [repeatable real-site evaluation](docs/REAL_SITE_EVALUATION.md) for batch audits, runtime records, and manual false-positive/miss review.

Latest measured outcome: [12-site access-limited evaluation and verified local retests](evaluation/RESULTS.md). On Windows, run **Evaluate public sites.cmd** to repeat the selected batch on your computer; review `evaluation/public-sites.json` first.
