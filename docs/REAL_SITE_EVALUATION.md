# Repeatable real-site evaluation

This release adds a field-evaluation runner. It does not add an LLM provider, change the score formula, add skills or redesign the website. The aim is to gather evidence before making stronger accuracy claims.

## Select your sites

Copy `examples/field-sites.json` to a new JSON file, such as `my-sites.json`, in the project folder. Replace the basic transport example with 10–15 permitted public sites chosen across ecommerce, SaaS, universities, services/corporate, publishing and JavaScript-heavy pages. Ten to fifteen is a practical sample size, not an Adobe-mandated count. Test unfamiliar sites and record how you selected them.

Each entry has a public `url` and a `site_type`. Allowed types are `auto`, `saas`, `ecommerce`, `university`, `services`, `publishing`, `nonprofit`, and `generic`. Use `services` or `generic` for corporate sites as appropriate; JavaScript-heavy is a capture characteristic, not a site type. Do not include private credentials or authenticated URLs.

```json
[
  {"url": "https://example.com", "site_type": "generic"}
]
```

The bundled example is only a transport smoke target, not a representative business-site benchmark. No supplied list is presented as a completed evaluation.

## Run from the project folder

Set up the app first using `START_HERE.md`. For rendering, install the optional browser before the run. The runner uses the existing CLI, crawler, robots policy, evidence checks and report validation. Sites run sequentially, with one audit per entry. At the default budget, a 15-site batch can take approximately 35 minutes including the per-site termination allowance.

Windows Command Prompt:

```bat
.venv\Scripts\python.exe scripts\field_evaluate.py run --sites my-sites.json --output var\field-source-01 --max-pages 10 --max-seconds 120
```

For a separate rendered run:

```bat
.venv\Scripts\python.exe scripts\field_evaluate.py run --sites my-sites.json --output var\field-rendered-01 --max-pages 10 --max-seconds 120 --render
```

macOS/Linux: replace `.venv\Scripts\python.exe` with `.venv/bin/python`, and use forward slashes in file paths. Every run needs a new output folder; existing results are never overwritten by a new batch. The source and rendered runs are different configurations and should be compared with that distinction visible.

## What is recorded

| File | Purpose |
| --- | --- |
| `runs.json` | Machine/Python details, requested configuration, per-site wall-clock time, final status, actual captured/rendered pages, check status counts and limitations |
| `site-01.json`, etc. | Validated report or available checkpoint from the existing engine |
| `site-01.html`, etc. | Human-readable report when the CLI completes its export |
| `site-01.log`, etc. | Diagnostic CLI output for the run |
| `review.csv` | Every finding and every passed check, initially unreviewed |
| `review-items.json` | Generated review row identifiers; used to catch accidental deletion or duplication |
| `summary.json` | Runtime outcomes and manual-review counts; precision remains null until findings are adjudicated |

The `--render` flag records the requested mode, not proof rendering succeeded. Inspect `pages_rendered` and the report limitations. A timed-out run can retain a valid checkpoint; it is still recorded as timed out. Zero-page, partial and failed runs are not counted as completed runtime successes. Completed status itself does not imply full-site coverage.

Outputs under `var` are excluded from the submission ZIP. Export selected evidence deliberately after reviewing it. The runner will not automatically publish reports or change any audited website.

## Review the evidence yourself

Open `review.csv` in an editor or spreadsheet application. Edit only `verdict`, `reviewer`, and `notes`. Keep all rows and their identifiers; unreviewed rows matter to the evaluation. Reviewers must check the report's source evidence, not infer correctness from a convincing title or an attractive score.

For finding rows, use:

- `confirmed`: the captured evidence supports the precisely scoped problem.
- `false_positive`: the reported problem is not supported; explain why.
- `uncertain`: available evidence cannot settle the question.
- Empty: not yet reviewed.

For passed-check rows, use:

- `correct_pass`: manual inspection supports the specific checked predicate.
- `miss`: manual inspection establishes a problem within that predicate despite the pass.
- `uncertain`, or empty for unreviewed.

Record your name in `reviewer` for every nonempty verdict, and record supporting URLs/quotes and scope in `notes`. A fact outside the tested language, crawl coverage or rule scope may be a coverage limitation rather than a falsely passed predicate. Record broader known problems separately in `FIELD_TEST_RECORD.md`.

Do not invent a severity or finding merely because a fetch failed. Unknown, blocked and not-tested checks remain visible in reports and per-run status counts. The existing score remains a coverage-sensitive heuristic, with a contribution ledger; no calibrated numerical confidence is introduced.

## Recompute the summary after editing

```bat
.venv\Scripts\python.exe scripts\field_evaluate.py summarize var\field-source-01
```

Precision = confirmed findings / (confirmed findings + false positives). It is undefined (`null`) before any findings are adjudicated. Uncertain cases are excluded and counted separately. A reviewer label is a human assertion; the runner cannot certify its correctness.

The runner counts misses among reviewed passed checks but does not label this as recall. Measuring recall requires an independently established set of expected problems, including problems that generated no check. Use `FIELD_TEST_RECORD.md` for that inventory.

Report results as “N of M attempted audits completed with captured pages; K completed within 300 seconds; A findings adjudicated, B uncertain, C unreviewed.” Do not say “all audits passed” merely because reports were generated.

## Smoke result in this environment — 13 September 2026

A real invocation against `https://example.com/`, limited to two pages and a 15-second audit budget with rendering disabled, finished in 0.467 seconds with **partial status and zero pages**. It therefore contributes zero completed runtime successes and no measured precision. This confirms the evaluation runner records the access-limited result honestly; it does not prove public-site audit quality. The summary is preserved in `field-smoke-summary.json`.

Broader public-site evidence must still be collected from a machine with permitted network access. This release does not contain fabricated results for 10–15 sites.
