# Public-site evaluation outcome

**Status: blocked by network access; live-site accuracy remains unmeasured.**

Twelve distinct public sites were attempted across ecommerce, SaaS, university, services/corporate and publishing categories. The sites are a selected sample, not an Adobe grading set. Rendering was requested, with 10 pages and a 120-second per-site budget. No HTML content was captured or rendered. All twelve reports record `DNS resolution failed` for robots retrieval. Robots policy could not be established, so the crawler stopped before content inspection. No restriction was bypassed.

The first batch revealed an export-attribution issue. The table below is the second batch after preserving robots diagnostics and correcting unassessed compatibility statuses. These are 12 unique sites, not 24 independent evaluations. Machine-generated timestamps in the JSON are retained as recorded by the execution machine.

| Site | Type | Captured/rendered | Wall seconds | Status | Findings reviewed | False positives / misses |
| --- | --- | --- | ---: | --- | ---: | --- |
| https://books.toscrape.com/ | ecommerce | 0/0 | 0.568 | partial | 0 | Not assessable |
| https://www.allbirds.com/ | ecommerce | 0/0 | 0.469 | partial | 0 | Not assessable |
| https://www.patagonia.com/ | ecommerce | 0/0 | 0.518 | partial | 0 | Not assessable |
| https://plausible.io/ | saas | 0/0 | 0.521 | partial | 0 | Not assessable |
| https://buffer.com/ | saas | 0/0 | 0.467 | partial | 0 | Not assessable |
| https://linear.app/ | saas | 0/0 | 0.467 | partial | 0 | Not assessable |
| https://www.mit.edu/ | university | 0/0 | 0.523 | partial | 0 | Not assessable |
| https://www.stanford.edu/ | university | 0/0 | 0.518 | partial | 0 | Not assessable |
| https://www.thoughtworks.com/ | services | 0/0 | 0.517 | partial | 0 | Not assessable |
| https://canonical.com/ | services | 0/0 | 0.569 | partial | 0 | Not assessable |
| https://www.theguardian.com/ | publishing | 0/0 | 0.517 | partial | 0 | Not assessable |
| https://www.npr.org/ | publishing | 0/0 | 0.519 | partial | 0 | Not assessable |

**Completed audits with captured pages: 0/12. Successful sub-five-minute audits: 0/12. Precision and recall: undefined.** Short access-failure times are not performance evidence for real audits.

## What was actually verified

- Zero-page reports contain no invented website findings and no aggregate readiness score.
- Robots-fetch status and transport error survive into report coverage and the evaluation record.
- Unassessed answerability/engagement compatibility outputs retain blocked, unknown or not-tested states instead of defaulting to failure.
- Full engineering suite: 133 passed in 20.50 seconds, including the browser workflow and local rendering tests.
- Fresh rendered demonstration: three captured/rendered fixture pages, three findings, and two supported local transformations reporting improvement. See `fix-retest-proof.json` and the complete sample report.

## What remains to close the submission evidence gap

Run `Evaluate public sites.cmd` on a computer with permitted public DNS/HTTPS access, inspect actual captures, adjudicate the findings and sampled passed checks, then recompute the summary. Real-site defects cannot be diagnosed from this zero-page batch. Do not infer any listed brand has missing content, poor discoverability or navigation defects.

The completed reports and summary are under `public-network-attempt/`. Raw benchmark records preserve the failure rather than presenting an empty template as successful validation. A finalist-ready or shortlist-probability claim is not supported by these results.
