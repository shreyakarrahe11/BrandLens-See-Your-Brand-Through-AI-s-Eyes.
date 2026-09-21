## BrandLens 1.2.0

Includes robust report-detail interactions and provisional score disclosure.

# Run BrandLens on your computer

BrandLens — See Your Brand Through AI’s Eyes.

## Windows: easiest start

1. Extract the entire ZIP. Open `brand-ai-readiness-marketplace`.
2. Install Python 3.10 or newer if it is not already installed. Select **Add Python to PATH** in the installer.
3. Double-click **Start website.cmd**. On the first run, it creates a local environment and installs the core dependencies. Internet is required for that installation.
4. Your browser opens at **http://127.0.0.1:8765**. Keep the command window open.
5. Optional but recommended for the full demonstration: double-click **Enable rendering.cmd** once. This downloads Chromium. Restart the website afterward.

If double-clicking is restricted, open Command Prompt in the extracted folder and run:

```bat
py -3 launch.py
```

This is a local app. The localhost address works after you start it on your own computer; it is not a hosted public website.

## First example: reliable hackathon demonstration

Open **http://127.0.0.1:8765/audit.html?demo=run** and click **Run example audit**.

The engine processes three bundled pages using an in-memory transport. It does not contact the example domain. With rendering enabled, the example demonstrates three findings: task-relevant facts available only in the captured inline JavaScript profile, incomplete pricing answers in the raw-text profile, and an unnamed navigation link. Actual outputs and wording are available in the saved report.

Follow this route:

1. **Overview**: check pages, finding counts, and coverage. An unavailable aggregate score is intentional when important dimensions are unassessed.
2. **Issues explained**: expand an issue → technical evidence → evidence replay. Inspect exact text and captured screenshots where rendering ran.
3. **Customer questions**: open Intent Lab and the recorded task journey.
4. **Your action plan**: open local verification. Inspect the proposed diff and the same before/after check.
5. Download the HTML action plan and JSON report. Refresh the page to demonstrate persisted results.

These are clearly labeled fixture results, not live brand measurements. Without Chromium, rendering-dependent findings differ; the core audit still works.

## Second example: audit a public website

Choose **Audit website**, enter a public URL, choose 10 pages for an initial run, and click **Find my next move**. The progress is real and the report opens automatically.

For a minimal transport check use `https://example.com`. It is intentionally tiny and is not a showcase of rich business content. For a meaningful assessment, use a public website you own or are permitted to audit and select the correct site type under advanced settings.

Robots restrictions, inaccessible pages, partial rendering, and time budgets appear in coverage. They do not imply the website is broken. No login, purchases, messages, or target-site edits are performed.

## Command-line usage

After first-run setup, in Command Prompt:

```bat
.venv\Scripts\python.exe audit.py https://example.com --max-pages 10 --no-render --max-seconds 120 --output report.json --html
.venv\Scripts\python.exe scripts\demo_audit.py --all
```

The first command writes `report.json` and `report.html`. The second refreshes the bundled demo reports. To enable rendering in a real audit, omit `--no-render` after installing the optional browser.

macOS/Linux:

```bash
python3 launch.py
# Optional rendering setup:
python3 launch.py --render --setup-only
# CLI after setup:
.venv/bin/python audit.py https://example.com --max-pages 10 --no-render --output report.json --html
```

## Troubleshooting

| What you see | What to do |
| --- | --- |
| Python not found | Install Python 3.10+ and enable PATH, then reopen Command Prompt. |
| A dependency installation fails | Check internet/package-registry access, then run the launcher again. |
| Chromium unavailable | Run Enable rendering.cmd; use the source-only audit meanwhile. |
| Port already in use | Close the other BrandLens window or run `py -3 launch.py --port 8766`. |
| Network/robots-limited report | Read the coverage notes. Try an allowed public site; do not bypass restrictions. |
| Site opened as a file | Start the server. Live audits and history need the local API. |
| Blank aggregate score | Open coverage. BrandLens does not invent scores for unassessed dimensions. |

Run data lives under `var/runs` and is excluded from the submission archive. Preserve that directory if you want to keep your local history. You can export each report through the dashboard.

See `docs/project-review.md` for the exact comparison with the proposed idea and `docs/verification.md` for measured results and limitations.

## Submission and self-test guides

- [PS alignment, working process, novelty, honest scope and demo script](HACKATHON_GUIDE.md)
- [Step-by-step self-test checklist](SELF_TEST_CHECKLIST.md)
- [Public-site evaluation record template](docs/FIELD_TEST_RECORD.md)

See [repeatable real-site evaluation](docs/REAL_SITE_EVALUATION.md) for batch audits, runtime records, and manual false-positive/miss review.

Latest measured outcome: [12-site access-limited evaluation and verified local retests](evaluation/RESULTS.md). On Windows, run **Evaluate public sites.cmd** to repeat the selected batch on your computer; review `evaluation/public-sites.json` first.
