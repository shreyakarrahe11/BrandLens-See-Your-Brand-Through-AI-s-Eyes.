# Measured verification — 12 September 2026

## Reliability update

The subsequent reliability release passed 127 tests in 20.00 seconds, adding eight counterexamples and a score contribution ledger. See `RELIABILITY_REVIEW.md`. The details below record the earlier baseline; its fixture timings should not be treated as new measurements.

## Previous baseline run

- Full suite: **119 passed in 20.95 seconds**, using Python 3.12 in Linux and a local Chromium 153 executable for optional rendering/browser checks.
- Browser regression covers advanced settings and focus restoration; invalid destination recovery; fresh fixture run through API and isolated worker; report persistence across refresh; fixture labeling; evidence screenshot rendering; Intent Lab; journey replay; local fix outcomes; JSON and HTML downloads; all four dashboard views at 320, 390, 768 and 1440 pixels; and no uncaught browser exceptions.
- Existing engine tests cover extraction, crawling, robots/network policy, bounded rendering, partial reports, cancellation, schema validation, evidence integrity, specialist contracts and readable reports.
- `launch.py --setup-only` completed successfully in the local environment. Windows command files were inspected, not executed on Windows in this run.
- Seven skill frontmatters were parsed and checked for official field/naming/length constraints, with exactly one manifest entrypoint. See `frontmatter-validation.json`. The installed generic skill validator has an older allowlist that rejects `compatibility`; the official optional field is retained.

## Design preservation

`geometry-comparison.json` compares the uploaded website with the fixed website at 1440px and 390px for the home, audit and demo pages. Checked element bounding boxes, backgrounds and corner radii are unchanged; no page overflow was observed. Two uncaught missing-element errors appeared in the original audit pages, and none in the fixed captures.

The base design styles are preserved; added styles cover workflow states and overlays. On narrower phones, header gutters adapt and the existing motion control moves into the existing menu only when needed. No feature is removed. Font-network requests were disabled consistently in both visual comparison runs, so these captures verify the same local font fallback, not remote font delivery.

Representative captures are in `preview/`. Redundant historical screenshots and browser profiles were removed from the deliverable.

## Deterministic evaluation and demonstration

The retained `examples/evaluation.json` records 12 development fixtures and 6 separately stored held-out fixtures. Intent-label agreement is 17/17 development observations and 9/9 held-out observations, with no errors among the narrow labeled checks. This small synthetic evaluation does **not** establish real-world accuracy.

Fresh generated examples, including crawl, three isolated rendered pages and specialist composition:

| Fixture | Duration | Findings |
| --- | ---: | ---: |
| BrandLens demonstration | 3.177 seconds | 3 |
| Readable website | 2.879 seconds | 0 |
| Task-friction website | 2.853 seconds | 2 |

The demonstration verifies two supported local transformations: known rendered facts exposed as raw text and a captured destination title used as an accessible link name. Both repeat their predicates on before/after copies and report improvement with no recorded predicate regressions.

## Public-network limitation

A CLI smoke audit of `https://example.com` produced a valid **partial** report with zero captured pages because robots policy could not be established in the execution environment. This is a restricted-access smoke test, not a successful public-site benchmark. The crawler did not bypass policy or invent site defects. Typical live-site runtime and broader generalization remain to be tested on permitted public sites from the user's machine.

Independent external corroboration, actual AI citations, live model-provider responses and full externally loaded browser journeys remain outside the implemented release. These capabilities are labeled honestly in the UI and comparison document.

## Release checks

The packaging script validates sample schemas, one entrypoint, ZIP integrity and a maximum size of 50,000,000 bytes. The release is also extracted into a fresh folder and its headless report replay and fixture pipeline are invoked from that copy. See `release-check.json` for the final archive measurements and smoke result.

## Evaluation hardening release

Full suite: **133 passed in 20.50 seconds**. A new regression verifies robots diagnostics and unassessed states across compatibility exports. Twelve unique public sites were attempted and repeated after that fix: all remained zero-page partial reports because robots DNS resolution failed. See `../evaluation/RESULTS.md`; no real-world accuracy or live-site runtime success is claimed. The new Windows evaluation launcher was inspected, not executed on Windows.
