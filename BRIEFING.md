# BrandLens — Judge Briefing

## 1. Executive Summary

BrandLens is an **Evidence-First Behavioral AI Readiness Auditor** for public websites.

Its purpose is to move beyond conventional website checklists. Instead of asking only whether a technical feature exists, BrandLens asks whether the website can actually be:

1. **Found** by machine-driven discovery,
2. **Understood** from the information that can be extracted,
3. **Trusted** through consistent and corroborated evidence, and
4. **Used successfully** by a visitor following realistic intents.

The central principle is:

> **Evidence first. Behavior second. Score last.**

The system observes a website, extracts evidence, simulates realistic information-seeking behavior, explains failures, prioritizes fixes, and describes how those fixes can be verified.

---

# 2. The Problem

Modern brands have two related problems.

### Problem A — Off-site AI discoverability

A brand may have a visually polished website but still be difficult for an AI system to retrieve, interpret, or confidently cite.

Examples include:

- important information hidden behind difficult navigation,
- weak machine-readable structure,
- important claims scattered across pages,
- content that is visible to a human but poorly extractable,
- missing or inconsistent supporting evidence,
- stale or ambiguous information.

A simple crawler checklist can identify symptoms, but it does not necessarily establish whether the website can answer the questions people actually ask.

### Problem B — On-site engagement

Even when a visitor reaches the website, the site can fail to help them complete an intent.

Examples:

- finding pricing,
- understanding a product,
- locating a return policy,
- finding contact information,
- deciding what to do next.

The failure is behavioral: the information may technically exist but still be difficult to discover or act on.

### The key insight

**Existence is not the same as usability.**

BrandLens therefore combines structural inspection with simulated information-seeking behavior.

---

# 3. BrandLens Solution

BrandLens follows this pipeline:

```text
OBSERVE
  ↓
SIMULATE
  ↓
PROVE
  ↓
PRIORITIZE
  ↓
FIX
  ↓
VERIFY
```

### OBSERVE

Collect read-only evidence from the public website:

- pages,
- links,
- titles and metadata,
- rendered content where supported,
- structured data,
- extracted text,
- dates/freshness signals,
- navigation paths,
- machine-readable content.

### SIMULATE

Test realistic tasks rather than only static rules:

- ask questions using site evidence,
- attempt visitor intents,
- follow navigation paths,
- detect dead ends,
- compare raw and rendered representations.

### PROVE

Every finding should point back to evidence.

The system is designed to avoid the weak pattern:

```text
"Feature missing" → "bad score"
```

and instead prefer:

```text
Observed evidence
      ↓
What the evidence means
      ↓
Why it matters to the simulated task
      ↓
Finding
      ↓
Specific action
      ↓
Verification method
```

### PRIORITIZE

Not every issue is equally important.

Severity and recommendations consider the practical impact of the observed failure rather than treating every missing metadata element as a critical problem.

### FIX

Recommendations are mechanism-specific.

The goal is not merely:

> "Improve SEO."

The goal is to explain what should change and why that change addresses the observed failure.

### VERIFY

A good recommendation should be testable.

BrandLens therefore aims to make the remediation loop:

```text
Finding → Fix → Re-run → Verify improvement
```

---

# 4. Architecture

## High-level architecture

```text
                 Public Website
                       │
                       ▼
              ┌──────────────────┐
              │ Audit Orchestrator│
              └────────┬─────────┘
                       │
       ┌───────────────┼────────────────┐
       ▼               ▼                ▼
   Crawl/Render   Discoverability   Freshness/
      Audit           Audit        Corroboration
       │               │                │
       └───────────────┼────────────────┘
                       │
              ┌────────┴────────┐
              ▼                 ▼
        Answerability      Engagement
         Simulation         Audit
              │                 │
              └────────┬────────┘
                       ▼
                Trust/Integrity
                     Audit
                       │
                       ▼
                Evidence Layer
                       │
                       ▼
             Findings + Severity
                       │
                       ▼
            Actions + Verification
```

The architecture is intentionally composable. Each focused skill has a defined responsibility, while the orchestrator creates one coherent audit.

---

# 5. The Seven Skills

## 5.1 `audit-orchestrator`

The orchestrator is the designated entrypoint.

Responsibilities:

- accept the audit target,
- coordinate the focused skills,
- preserve shared audit context,
- combine evidence,
- consolidate findings,
- produce the final report.

This prevents the marketplace from becoming seven disconnected utilities.

---

## 5.2 `crawl-render-audit`

This skill establishes the evidence surface.

It is responsible for safe page discovery and fetching, with rendered-page support where available.

Important comparison:

```text
Raw HTML
   vs
Rendered DOM
   vs
Extracted text
   vs
Structured data
```

This helps identify cases where information exists visually but is difficult to recover from a machine-oriented representation.

---

## 5.3 `ai-discoverability-audit`

This skill asks:

> Can important information be found and extracted reliably?

It evaluates evidence such as:

- page structure,
- machine-readable content,
- navigation reachability,
- important information placement,
- extractability signals,
- structural consistency.

The focus is not "does the site have every possible metadata feature?"

The focus is whether missing or weak signals create a meaningful discoverability problem.

---

## 5.4 `freshness-corroboration`

This skill evaluates the reliability of important claims.

It considers:

- freshness signals,
- corroborating evidence,
- partial support,
- conflicting evidence,
- whether a claim appears uncorroborated.

An important design choice is that:

> **Uncorroborated does not automatically mean false.**

The system should distinguish lack of supporting evidence from an actual contradiction.

---

## 5.5 `answerability-simulation`

This is one of the central behavioral ideas.

Instead of merely checking whether words such as "pricing" or "refund" appear somewhere, BrandLens can pose realistic questions and attempt to answer them using extracted site evidence.

Example:

```text
Question:
"What is the return or refund policy?"

Evidence retrieval
       ↓
Relevant passages/pages
       ↓
Can the answer be supported?
       ↓
YES → supported answer
NO  → failure + causal evidence
```

This turns "answerability" into a testable behavior.

---

## 5.6 `engagement-audit`

This skill models realistic visitor intents.

Examples:

- find pricing,
- find contact information,
- understand an offering,
- locate a policy,
- determine the next useful action.

It observes whether the simulated journey reaches useful evidence or gets stuck.

Potential signals include:

- dead ends,
- backtracking,
- excessive path length,
- missing next steps,
- context loss,
- task completion.

The purpose is to connect website structure with actual visitor outcomes.

---

## 5.7 `ai-trust-integrity`

This skill addresses a less obvious risk surface:

> What machine-readable content could influence an automated agent's interpretation in unexpected ways?

It looks for trust/integrity exposure, including suspicious hidden or instruction-like content patterns and content divergence.

The design goal is detection and recommendation, not exploitation.

This is an important distinction: BrandLens is a **read-only auditor**, not an attack tool.

---

# 6. Shared Behavioral Primitive

Answerability and engagement are different tasks, but they share a useful abstraction:

```text
Intent
  ↓
Available evidence
  ↓
Action / retrieval
  ↓
Observed result
  ↓
Success or failure
  ↓
Evidence-backed explanation
```

This means the system is not just a collection of independent rules.

It has a reusable **simulated-agent mindset**.

---

# 7. Evidence-First Design

Traditional audits often work like this:

```text
Rule → Pass/Fail → Score
```

BrandLens aims for:

```text
Evidence → Interpretation → Behavioral test → Finding → Action
```

This matters because a rule can be technically correct while being practically misleading.

For example:

- missing structured data may be harmless for one page,
- missing important content from the extracted representation may be highly consequential,
- an unreachable pricing path may matter much more than a cosmetic metadata issue.

The system therefore separates:

### Deterministic evidence

Best handled by code:

- HTTP response,
- HTML,
- links,
- page counts,
- robots/sitemap signals,
- DOM properties,
- JSON-LD,
- dates,
- navigation paths.

### Interpretation

Used where semantic reasoning is needed:

- what a claim means,
- whether evidence supports an intent,
- whether content is relevant,
- why a failure occurred,
- how strongly an issue should be prioritized.

This separation makes findings more explainable and testable.

---

# 8. Evidence and Causality

A major goal is to avoid vague findings.

Weak:

> "The website has poor AI readiness."

Stronger:

> "The simulated pricing intent did not reach clear pricing evidence through the observed navigation paths."

Stronger still:

> "The pricing intent failed because the crawled evidence did not expose a clear reachable pricing path within the tested journey."

The exact wording varies by site and evidence, but the architecture is designed around this causal chain.

---

# 9. Answerability Gap

A particularly important concept is the **answerability gap**.

A website can contain information for humans but still be difficult for a machine to turn into a reliable answer.

Consider:

```text
Human-visible information
          │
          ▼
Machine extraction
          │
          ▼
Retrieval
          │
          ▼
Question answering
```

A failure at any stage can create an answerability problem.

BrandLens therefore treats answerability as a behavioral property, not just a metadata property.

---

# 10. Raw vs Rendered Differential

Modern websites can behave differently before and after JavaScript rendering.

BrandLens can compare:

```text
Initial/raw representation
          vs
Rendered representation
```

A meaningful difference can reveal that important information is dependent on rendering.

This is useful because an AI-oriented retrieval process may not always consume a page exactly as a human browser does.

The auditor therefore asks not only:

> "Is the information visible?"

but also:

> "Where does the information exist, and can the machine-oriented representation recover it?"

---

# 11. Freshness and Corroboration

Important claims can become unreliable when information is:

- stale,
- incomplete,
- contradictory,
- isolated,
- weakly supported.

BrandLens therefore treats evidence as a relationship rather than a single yes/no flag.

Conceptually:

```text
Entity
  ↓
Claim
  ↓
Evidence
  ├── supporting page
  ├── supporting passage
  ├── date/freshness signal
  └── possible contradiction
```

This supports more nuanced findings.

For example:

```text
SUPPORTED
PARTIALLY SUPPORTED
UNCORROBORATED
CONFLICTING
STALE SIGNAL
```

The absence of a preferred metadata feature is not automatically treated as proof that the underlying information is unreliable.

---

# 12. Visitor Intent Simulation

The engagement layer reframes a website as a task environment.

Instead of:

> "Does the site contain a contact page?"

the question becomes:

> "Can a visitor trying to contact the organization successfully discover the relevant evidence?"

Instead of:

> "Does pricing text exist?"

the question becomes:

> "Can a visitor trying to understand cost find a clear path to pricing information?"

This produces more actionable diagnostics.

---

# 13. Scoring Philosophy

The score is intentionally secondary.

The preferred order is:

```text
Evidence
   ↓
Findings
   ↓
Severity
   ↓
Actions
   ↓
Score
```

A score without evidence is easy to misunderstand.

BrandLens therefore supports provisional/partial scoring when some dimensions cannot be fully tested, rather than pretending that unavailable evidence is a clean pass.

Unknown or blocked evidence should remain distinguishable from successful evidence.

---

# 14. False-Positive Discipline

One of the most important engineering principles is:

> **Absence of a preferred feature is not automatically a severe finding.**

Examples:

- missing `sameAs` should not automatically become a high-severity failure,
- missing JSON-LD should not automatically mean a site is invisible,
- a page that does not contain an answer may be irrelevant to a particular question.

The system should prioritize findings where the evidence shows a meaningful behavioral or interpretive consequence.

---

# 15. Prioritization

Recommendations should be:

### Correct

They address the observed mechanism.

### Specific

They tell the site owner what to change.

### Mechanism-sound

They explain why the change should help.

### Prioritized

They distinguish important blockers from lower-impact improvements.

### Verifiable

They describe what a successful re-audit should show.

This turns an audit into an improvement workflow.

---

# 16. Proactive Improvements

BrandLens is designed to go beyond reporting existing defects.

A strong recommendation can anticipate the next problem.

Examples:

- expose a high-value answer in a machine-readable, reachable location,
- make an important visitor path more explicit,
- consolidate contradictory claims,
- improve the evidence surrounding a high-value entity,
- provide clearer next actions after an informational page.

The principle is:

> **Don't only report what is broken. Identify what would make the site more resilient to future AI and visitor tasks.**

---

# 17. AI Trust and Content Integrity

A website may contain machine-readable content that is not part of its intended user experience.

The auditor can inspect for patterns such as:

- hidden instruction-like text,
- suspicious machine-targeted content,
- meaningful divergence between representations,
- content that could confuse an automated agent.

The goal is defensive auditing:

```text
Detect
  ↓
Explain exposure
  ↓
Recommend cleanup or clarification
  ↓
Verify
```

No exploitation or live-site modification is required.

---

# 18. Report Design

The report is intended to answer four questions quickly:

### What is wrong?

Finding title and severity.

### Why does it matter?

Behavioral or machine-interpretation explanation.

### What evidence proves it?

Observed pages, passages, paths, or structural evidence.

### What should be done?

Specific action plus verification guidance.

A useful finding therefore follows:

```text
ID
Title
Severity
Evidence
Reason
Suggested action
Verification
```

---

# 19. Example Audit Journey

Imagine a visitor asks:

> "What is the return or refund policy?"

A conventional checklist might search for a policy page.

BrandLens can instead perform a sequence such as:

```text
Start at public site
      ↓
Inspect reachable navigation
      ↓
Identify candidate pages
      ↓
Extract relevant evidence
      ↓
Attempt to answer question
      ↓
Evaluate support
      ↓
If failure:
    identify causal gap
      ↓
recommend a concrete improvement
      ↓
define verification
```

The same framework can be applied to pricing, contact, product information, services, and other site-specific intents.

---

# 20. Engineering and Safety

BrandLens is designed around read-only auditing.

### Intended boundaries

- public website targets,
- no authentication,
- no destructive actions,
- no live content modification,
- no rate-abuse behavior,
- respect for crawling constraints,
- provider-neutral design.

### Runtime goal

The package is designed for typical website audits within the competition's expected runtime constraints, with page limits and optional rendering controls.

### Marketplace hygiene

The submission package contains:

- `marketplace.json`,
- one designated entrypoint,
- focused skill directories,
- valid `SKILL.md` files,
- root README,
- supporting implementation and tests.

---

# 21. Testing Philosophy

The project separates concerns into:

1. unit/logic behavior,
2. report/scoring behavior,
3. API/UI behavior,
4. optional browser-rendering behavior,
5. real-site evaluation.

An important principle is to distinguish:

```text
"No evidence was obtained"
```

from:

```text
"The website failed the audit"
```

Network restrictions, blocked rendering, or unavailable browser dependencies should not be silently converted into invented website findings.

---

# 22. What BrandLens Does Not Claim

BrandLens does **not** claim:

- that one fixed score represents every AI system,
- that a single metadata feature guarantees AI citation,
- that every missing feature is a critical defect,
- that the auditor can reproduce every proprietary AI assistant,
- that an uncorroborated claim is necessarily false.

The system is an evidence-backed readiness audit, not a guarantee of ranking or citation.

---

# 23. Why This Is More Than a Checklist

The key progression is:

```text
Checklist
   ↓
Evidence
   ↓
Behavior
   ↓
Causality
   ↓
Action
   ↓
Verification
```

A conventional audit can say:

> "There is no obvious pricing link."

BrandLens aims to say:

> "A realistic pricing intent was tested, the observed path did not reach clear pricing evidence, this is the evidence that caused the failure, and here is the mechanism-specific fix and how to verify it."

That is the difference between **feature inspection** and **behavioral auditing**.

---

# 24. Novelty / Differentiation

The strongest differentiators are the combination rather than any single feature.

## 24.1 Answerability simulation

Tests realistic questions against site evidence instead of only checking for keywords.

## 24.2 Behavioral engagement simulation

Treats visitor intents as tasks and observes whether they succeed.

## 24.3 Shared simulated-agent primitive

Uses a common intent → evidence → action → outcome abstraction across answerability and engagement.

## 24.4 Evidence-first causal findings

Findings are connected to observed evidence and a reasoned mechanism.

## 24.5 Raw-vs-rendered reasoning

Separates human-visible/rendered information from machine-oriented representations.

## 24.6 Trust and integrity exposure

Adds a defensive audit layer for machine-targeted or suspicious content patterns.

## 24.7 Corroboration instead of binary truth

Distinguishes missing support from contradiction.

## 24.8 Verification loop

Recommendations are designed to be re-tested rather than treated as one-time advice.

---

# 25. Judge-Friendly Mental Model

The easiest way to understand BrandLens is:

```text
                 BRANDLENS

       Can AI / visitors...

             FIND?
               ↓
          UNDERSTAND?
               ↓
            TRUST?
               ↓
             USE?
               ↓
        ┌───────────────┐
        │ Evidence      │
        │ proves why    │
        │ the answer is │
        │ YES / NO      │
        └───────┬───────┘
                ↓
        PRIORITIZED FIX
                ↓
           RE-VERIFY
```

This keeps the product understandable while exposing the deeper architecture.

---

# 26. Final Takeaway

BrandLens is not intended to be another generic website score.

Its core proposition is:

> **A website is AI-ready when important information can be found, understood, trusted, and successfully used — and we should be able to prove why.**

The implementation therefore follows:

**FIND → UNDERSTAND → TEST → PROVE → PRIORITIZE → FIX → VERIFY**

The score is only the summary.

**The evidence and behavior are the product.**


## Final submission positioning
**Pathfinders — BrandLens** is positioned as a high-confidence competition submission. A filename may use **95% target** as a team confidence target, but this is not a statistically measured probability of selection. The strongest defensible evidence is the runnable real-site audit path, the seven-skill composition, 131-pass engineering suite, and 26/26 synthetic task-label agreement with zero false positives or misses in the labeled fixture set. Live-site precision/recall remains unmeasured because the independent public benchmark requires network access and human adjudication.
