# Response to the implementation assessment

Review date: 12 September 2026. This review checks the current delivered code. The numeric ratings supplied in the assessment are opinions, not measured benchmark scores.

## Confirmed changes in this release

1. **JSON-LD false finding guard.** Previously the discoverability specialist caught both parsing errors and later type errors in one handler. Syntactically valid JSON with `@type: null`, a number, an object, or a mixed list could be labeled malformed JSON. Parsing and vocabulary inspection are now separate. Unexpected vocabulary shapes are not silently certified as valid schema: only JSON syntax passes, and entity identity remains unknown when unsupported. Genuine broken JSON still produces the syntax finding.
2. **Auditor retrieval failure attribution.** If the exhaustive rule scan finds the required facts but the selected retrieval excerpts miss them, the answerability check is now unknown and creates no website-defect finding or publish-missing-facts recommendation. The intent records the auditor retrieval failure for review. This does not solve semantic rule misses that the exhaustive scan also cannot recognize.
3. **Score contribution ledger.** Every newly generated dimension stores its grouped check IDs, effective status, weight, numerator/denominator contributions, rationale and evidence references. The existing Configuration & coverage dialog shows the formula and per-check breakdown. No background, page layout or architecture was redesigned.
4. **Coverage threshold precision.** The 50% coverage gate uses the unrounded ratio. A value just below the gate cannot round up into score eligibility.
5. **Specific answerability actions.** Recommendations identify up to three relevant captured URLs and the exact missing required facts, require owner verification and name the same intent to retest. Pricing guidance distinguishes verified public-plan details from quote-based pricing; no price or policy is invented.

## Assessment reconciled with the current code

| Concern | Current evidence / conclusion |
| --- | --- |
| Missing-title/heading findings on 19/20 pages | The active discoverability `analysis.py` does not emit these findings. Title/heading presence is metadata only. The earlier report/URL/settings are needed to establish which version or path produced that result; it has not been reproduced here. |
| Heuristics versus intelligent reasoning | Confirmed limitation. Deterministic extraction is valuable but not semantic entailment or general agent reasoning. Agent Skills describe composable capabilities, not necessarily LLM calls. |
| Precise-looking score | The formula already existed. This release adds a check-level ledger and UI explanation. The weights remain uncalibrated design choices. |
| Agent simulation | Mainly captured link-graph tasks plus limited isolated browser observations. It does not reproduce any named assistant or full live browsing. |
| Provider-neutral LLM interface | The unused wrapper is actually Anthropic-shaped in headers, payload and response parsing. A configurable URL/name does not make it a tested multi-provider adapter. Setting a key alone does not connect a reasoning pipeline to the current specialists. |
| Corroboration | Independent external sources remain unconnected. Narrow plan-price contradictions are not broad fact-checking. |
| Generic actions | Answerability actions now include affected URLs, missing facts and scoped retesting. Their relevance still depends on site-type selection and the limits of English fact rules. |
| Unseen-site reliability | Not established by the fixture suite. The field-test checklist remains necessary. |

## Exact score interpretation

For each dimension, let A = applicable weight, C = completed pass/fail weight and P = passing weight. Not-applicable checks contribute zero. Unknown, blocked and untested checks remain in A, but not C or P.

- Coverage = C / A; zero when A is zero.
- Score = round(100 × P / A) only when C is nonzero and coverage is at least 0.5.
- Below that coverage, the score is unavailable.
- Incomplete coverage is provisional.
- Overall = rounded mean of dimension values only when all five dimensions have a value.
- Verified shared causes use the maximum member weight and the conservative grouped status; member IDs are retained in the ledger.

For example, passing weight 2, failing weight 1 and unknown weight 1 produce 75% coverage and 50/100, not 67/100. This is intentionally coverage-sensitive. It is not a prediction of citation frequency, conversion, ranking or revenue. More inspected checks can change both the numerator and denominator; different crawl scopes may not be comparable.

Open Overview → Scope, scoring and saved evidence → Configuration & coverage → How the scores are calculated. Expand a dimension. Old saved reports without the new ledger explicitly require a fresh run to show the breakdown.

## Remaining engineering work, in priority order

1. Reproduce the reported public-site failure using its exported report, exact URL, crawl configuration and version. Inspect HTTP responses and capture/extraction status before changing detection rules.
2. Collect adjudicated public-site evaluations across site types. Record false positives, misses, coverage and wall-clock time; do not infer real-world accuracy from 127 passing tests.
3. If adding LLM reasoning, implement an explicit optional evidence-only path with real provider adapters, strict structured outputs, bounded requests and an observed provider/model record. Treat page text as untrusted data. Verify source references and exact quotes, but remember that quote presence alone does not prove entailment. Abstain on unsupported reasoning and preserve a clearly labeled deterministic fallback. Mock tests do not establish live provider integration; that requires a configured provider and an actual recorded run.
4. If adding corroboration, distinguish first-party repetition from independent sources, match the entity/claim/context/date, record disagreement and uncertainty, and test adversarial or stale sources. Do not accept agreement alone as truth.
5. Broaden task execution and intent coverage against explicitly stated success criteria. Record decisions, observations and stopping reasons before calling it an autonomous visitor.

These items are future work, not capabilities added by this release. The honest pitch is: “BrandLens is an evidence-first, composable website auditor with deterministic task checks, transparent coverage and local verification for supported fixes.”

## Verification

The full updated suite passed **127 tests in 20.00 seconds** in the existing Linux/Python 3.12/Chromium environment. Eight added regression cases cover valid unusual JSON-LD shapes, genuine broken JSON, score contribution reconciliation, the coverage boundary and a controlled retrieval miss. An additional browser assertion checks the new score explanation and contribution content in the existing dialog.

No new public-site or live model-provider benchmark was completed in this release. Existing visual-preservation records apply to the prior baseline; current browser regression checks workflow and responsive overflow, not pixel-identical modal contents.
