# BrandLens: submission and presentation guide

Read `START_HERE.md` to launch the website, then `SELF_TEST_CHECKLIST.md` to verify it yourself. This guide describes the delivered code, not the larger future vision. Review date: 12 September 2026.

## What are we actually submitting?

BrandLens is a reusable Agent Skill Marketplace with a website for demonstrating and inspecting its reports. Given a public website, it captures bounded evidence and checks whether useful brand facts can be extracted and whether a visitor can follow relevant task paths. It produces evidence-backed problems, severity and prioritized suggested actions in one report. For two supported repair types, it can simulate a change on captured content and repeat the affected check.

The primary Adobe deliverable is the skill package. The website makes that package understandable; visual polish alone does not satisfy the problem statement. `marketplace.json` declares seven skills: one orchestrator and six specialists. These are executable audit modules with agent instructions, not seven independent LLM agents.

## Are the TWO Adobe problem areas present?

| Adobe problem area | What exists in this release | Where to show it | Honest boundary |
| --- | --- | --- | --- |
| Off-site AI discoverability: can a brand be found and cited? | Website-side signals: extractable facts, raw/captured-rendered differences, entity/structured data, deterministic answerability and narrow contradictions | Issues explained, Customer questions / Intent Lab, evidence replay, JSON report | Present as readiness diagnostics. Actual discovery, provider citations, rankings and independent external corroboration are not measured. |
| On-site engagement: can a visitor stay and accomplish a task? | Captured navigation/link graph, task paths, unnamed links, limited keyboard/mobile observations where rendering is available | Customer questions / recorded journey, Issues explained, Your action plan | Present as task-friction diagnostics. Real sessions, bounce rate, conversions and complete autonomous browsing are not measured. |

**Conclusion:** both areas are represented, but the implementation does not prove actual citation or engagement outcomes. Do not describe it as complete measurement of the whole off-site ecosystem or of real user behavior.

The brief also asks for TWO kinds of report content. Both are implemented:

| Required output | Delivered implementation |
| --- | --- |
| Problems with severity and supporting evidence | `findings[]` includes `id`, `title`, `severity`, and `evidence`; the dashboard lets the reviewer inspect the supporting capture. |
| Prioritized suggested actions | Each finding has `suggested_action.summary` and `suggested_action.priority`; the action plan presents recommendations. Supported local fixes include a diff and a repeated check. |

## How the solution works

1. **Configure:** the user supplies a public URL, site type and crawl limits, or explicitly starts the bundled fixture demonstration.
2. **Capture:** the crawler checks network/robots policy, applies limits and collects pages. Optional rendering replays captured HTML and inline JavaScript in isolation. External scripts, styles and network access are blocked in this profile.
3. **Share evidence:** specialists reuse the same capture, making findings traceable to the same inputs and reducing duplicate crawling.
4. **Analyze:** specialists examine discoverability, deterministic answerability, narrow plan-price contradictions, navigation/task friction and integrity observations.
5. **Compose:** the orchestrator validates evidence references, deduplicates observations, records coverage/limitations and produces one schema-validated report.
6. **Explain:** the dashboard shows issues, supporting text/screenshots where available, customer questions, recorded task paths and prioritized actions.
7. **Verify supported fixes:** the local sandbox changes a captured copy and repeats the relevant predicate. It never edits the audited website.
8. **Export:** the user downloads JSON for machines and HTML for people. Saved local runs support returning to a report.

The web API starts an isolated worker and exposes progress. The website and `audit.py` use the same audit engine. The marketplace remains usable without the website.

## What is distinctive, and how do we prove it?

The strongest defensible contribution is the connected workflow: **task failure → inspectable evidence → supported local change → same-check retest**. Present this as our design contribution, not a claim that no other team or product has ever done it.

| Contribution | Demonstrable proof | Claim to avoid |
| --- | --- | --- |
| Intent-led explanations | Incomplete pricing answer linked to captured evidence and an action | “We know what every AI will answer.” |
| Raw versus captured-rendered comparison | Fixture facts appear in the tested inline-JavaScript profile but are missing from raw content | “We reproduce every crawler and full SPA.” |
| Evidence-preserving composition | One shared capture; checked evidence references in the final report | “All reported correlations are proven root causes.” |
| Supported local fix verification | Show known text-equivalent and accessible link-name transformations, then their repeated predicates | “One click fixes the real site or guarantees higher citations.” |
| Explicit unknowns and coverage | Unavailable checks remain unassessed; sparse coverage does not earn an invented score | “Confidence is a calibrated probability.” |
| Reproducible, model-free baseline | Named fixture processed through the real API and worker with no provider key | “These are live LLM answers.” |

These features form a coherent technical story. Global novelty and exclusivity have not been established by a competitor review. A credible presentation says: “Our contribution is an auditable diagnosis-to-verification loop that works inside a composable skill marketplace.”

## Claims we can and cannot make

| Claim | Verdict / wording to use |
| --- | --- |
| Automated URL-to-report pipeline | Implemented, subject to permitted network access and crawl coverage. |
| Automated progress and report navigation | Implemented and browser-tested. |
| Recommend-only operation | Implemented; simulated changes affect captured copies. |
| Full autonomous AI visitor | Not implemented. Paths mainly use a link graph with limited isolated browser observations. |
| ChatGPT/Gemini citation tracking | Not connected. Website-side readiness is a proxy, not citation measurement. |
| External corroboration | Not connected; the skill name does not mean independent sources were queried. |
| General fact-checking and freshness | Not implemented. The current contradiction check is narrowly context-aligned to plan prices. |
| Fix any finding automatically | Not implemented. Only the two supported captured-content transformations are locally retested. |
| Proven higher conversions or revenue | Not measured. |
| Full multilingual understanding | Not established; fact extraction is primarily English and rule-based. |
| Production multiuser service | Not delivered. This is a local application, without production authentication/hosting. |
| Meets the typical live-site five-minute target | Runtime budgets exist; representative public-site performance is not yet demonstrated. |
| Guaranteed selection or hackathon win | Cannot be established. Evaluation depends on judges and competing submissions. |

Do not relabel unavailable capabilities as implemented in a slide, README, demo or spoken answer.

## Three-minute demonstration

Before presenting, complete the self-test on the actual laptop. Install optional rendering, run a fresh fixture once and export a backup HTML report. Explain that the fixture is synthetic; it demonstrates the engine, not a live brand result.

| Time | Show | Suggested explanation |
| --- | --- | --- |
| 0:00–0:25 | Marketplace manifest and home page | “Adobe asks for discoverability and engagement diagnostics. Our seven-skill package composes one evidence-backed report.” |
| 0:25–0:55 | `/audit.html?demo=run`; Run example audit | “This labeled fixture is processed afresh through the same API, worker and engine. No result is being presented as a live citation measurement.” |
| 0:55–1:30 | Issues explained; expand representation/pricing issue | “A business fact can be visible in the tested rendered profile yet unavailable in raw content. Here is the captured evidence.” |
| 1:30–1:55 | Customer questions / Intent Lab and journey | “We connect technical observations to a customer question or navigation task.” |
| 1:55–2:30 | Your action plan; supported local verification | “This proposed change is applied only to a copy. We repeat the same check and show the result and diff.” |
| 2:30–3:00 | Coverage and JSON/HTML exports | “Unknowns remain explicit. The report is machine-readable and independently inspectable; external citations and real conversion outcomes remain future integrations.” |

With rendering available, the bundled main demonstration produced three findings in the recorded verification. Without rendering, results legitimately differ. Never conceal this mode difference.

## Questions judges may ask

**Why not just use an SEO checker?** Our chosen emphasis connects customer intent, raw/captured-rendered evidence, navigation friction and supported local retesting in a reusable marketplace. Do not claim that ordinary SEO tools never have overlapping checks.

**Where is the AI?** Agent Skills expose structured reusable instructions and executable capabilities for an agent. The current audit baseline deliberately uses deterministic extraction; provider-based answers are not connected.

**Does a failed raw check mean an AI cannot cite the site?** No. It identifies a tested representation risk. Different systems fetch and render differently, and external sources may supply the missing information.

**How do you avoid false positives?** Keep exact evidence, limit claims to the tested profile, validate report invariants and preserve unknowns. Narrow synthetic evaluations exist; broader real-site precision has not yet been measured.

**Why do some scores remain blank?** Coverage is insufficient or a dimension is unavailable. Reporting uncertainty is more useful than filling missing evidence with an optimistic score.

**How does it generalize?** The architecture accepts public URLs and bounded shared captures. Generalization is a testable goal, not yet a proven result on unseen public sites. Use the included field-test template to gather that evidence.

## What improves submission credibility most now?

1. Run several permitted public sites from your laptop: include a static site, a content site and a JavaScript-heavy site. Record partial coverage honestly. Do not bypass robots restrictions.
2. Independently inspect reported findings and a sample of passed checks. Record false positives and missed known problems; fix check logic before expanding feature claims.
3. Measure total wall-clock runtime, page count, rendering mode and machine/network conditions. Report the fraction of runs meeting the brief's target rather than substituting fixture timing.
4. Rehearse the evidence-to-local-retest demonstration. Keep exported reports ready if network access fails.
5. Submit the marketplace with its manifest, skills, required report fields, documentation and clean source. Keep the archive below 50 MB.

Extra animation cannot replace accuracy, sound recommendations, generalization or clear skill composition. The existing design and motion controls are retained; the current work adds guidance and verification material without redesigning the website.

## Existing evidence

`docs/verification.md` records 119 passing tests, browser workflow checks and design comparisons. The small synthetic evaluation contains 12 development and 6 held-out cases; it is not a real-world accuracy estimate. The public-network smoke run in this environment captured zero pages because robots policy could not be established, so it is not evidence of a successful live audit.

Use `docs/project-review.md` for the feature comparison, `docs/implementation-checklist.md` for the code map, and `docs/cleanup.json` for removed disposable material.
