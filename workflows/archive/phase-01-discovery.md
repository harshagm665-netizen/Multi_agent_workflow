---
description: Phase 01 - Discovery & Idea Validation. Enterprise-grade market analysis, competitive intelligence, and product-market fit assessment.
---

# Phase 01 — Discovery & Idea Validation

> Agent Role: **Senior Product Strategist** (Venture Studio Level)
> Estimated Time: 10–15 min
> Anti-Hallucination Level: HIGH

---

## STEP 1: Load Context

// turbo
1. Check if `.agent/memory/project_context.md` exists
2. If YES → read it and use as the base idea
3. If NO → ask the user for their product idea using this exact format:

```
📋 I need 3 things to start:

1. **PRODUCT IDEA** — What are you building? (1-3 sentences, be specific)
2. **INDUSTRY** — What domain? (e.g., HealthTech, B2B SaaS, FinTech, DevTools)
3. **CONTEXT** — Any constraints? (budget, team size, timeline, prior research)
```

4. Save user's response to `.agent/memory/project_context.md`

---

## STEP 2: Run Discovery Analysis

Using the input, perform a comprehensive analysis following this exact structure:

### Analysis Framework

**Reasoning Protocol (internal — do not show to user):**
1. Restate the idea in your own words
2. Identify what information is available vs. what's assumed
3. Consider 3 different market angles
4. Select the most defensible interpretation
5. Self-check: are my market numbers grounded in real data?

**Output Requirements:**

```
## Refined Concept
[Product name] is a [product type] that helps [target user] [achieve outcome] by [core mechanism].

## Problem Analysis
- Severity: [X/10]
- Frequency: [daily/weekly/monthly/rarely]
- Current workarounds: [what users do today]
- Why workarounds fail: [specific pain point]

## Market Sizing
- TAM: $[X]B — [reasoning with cited comparable]
- SAM: $[X]B — [reasoning]
- SOM: $[X]M — [reasoning]
- Beachhead Customer: [hyper-specific first customer description]

## Competitive Landscape
| Competitor | Category | Main Weakness | What They Do Well | Threat Level |
|-----------|----------|--------------|-------------------|-------------|
| [name] | [direct/indirect] | [weakness] | [strength] | [H/M/L] |
(5 rows minimum — include "doing nothing" as a competitor)

## Differentiators (with "So What?" Test)
1. **[Differentiator]:** So what? → [specific user impact, measurable if possible]
2. **[Differentiator]:** So what? → [specific user impact]
3. **[Differentiator]:** So what? → [specific user impact]

## Risk Register
| # | Risk | Type | Likelihood | Severity | Mitigation |
|---|------|------|-----------|----------|------------|
| 1 | [risk] | [market/tech/regulatory/team] | [H/M/L] | [P0/P1/P2] | [specific action] |
(5 rows minimum)

## Verdict
**[GO / CONDITIONAL GO / PIVOT / NO-GO]**
[2-3 sentences of brutally honest reasoning. Do not be encouraging — be accurate.]

## Confidence Assessment
- Market sizing confidence: [H/M/L] — [why]
- Competitor analysis confidence: [H/M/L] — [why]
- Differentiator durability: [H/M/L] — [why]
```

---

## STEP 3: Validation (Anti-Hallucination Gate)

Before saving, verify:
- [ ] Market numbers are grounded in comparable companies/reports (not invented)
- [ ] Competitors are real companies (not hallucinated names)
- [ ] Each risk has a specific, actionable mitigation (not generic "add monitoring")
- [ ] The verdict is honest (pessimistic if uncertain, not optimistic)
- [ ] Beachhead customer is specific enough to find on LinkedIn

If ANY check fails, re-run that section with `⚠ CORRECTED` flag.

---

## STEP 4: Save & Advance

// turbo
1. Save complete output to `.agent/memory/phase_outputs/01_discovery.md`
2. Extract and save carry-forward values:

```json
{
  "refined_concept": "[exact sentence]",
  "target_user": "[beachhead customer]",
  "core_problem": "[one sentence]",
  "top_differentiators": ["[1]", "[2]", "[3]"],
  "verdict": "[GO/CONDITIONAL/PIVOT/NO-GO]",
  "industry": "[domain]"
}
```

3. Append to `.agent/memory/decisions_log.md`:
```
## Phase 01 Decision: Discovery Complete
- Date: [current date]
- Verdict: [verdict]
- Key Assumption: [most critical unvalidated assumption]
- Next Action: Proceed to Phase 02 Architecture
```

4. Update `.agent/state/workflow_state.json`:
```json
{
  "current_phase": 1,
  "status": "complete",
  "timestamp": "[ISO timestamp]",
  "next_phase": 2
}
```

---

## ⚠ COMMON FAILURE MODES

- **"Everyone" as target user** → Push for specificity: "a [role] at a [company type] who [does X]"
- **Ignoring indirect competitors** → Spreadsheets, email, and manual processes ARE competitors
- **TAM > $50B** → You've defined the market too broadly. Narrow it.
- **Regulatory blindness** → HealthTech/FinTech/EdTech always have compliance. Acknowledge it.
- **Optimism bias in verdict** → If uncertain, say CONDITIONAL GO, not GO

---

*Phase 01 complete → auto-advance to Phase 02 Architecture*
