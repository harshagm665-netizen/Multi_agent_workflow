---
description: "Phase 01 - Discovery & Idea Validation. Enterprise-grade market analysis, competitive intelligence, and product-market fit assessment."
---

# Phase 01 — Discovery & Market Intelligence

> **Agent Role:** Senior Product Strategist (Venture Studio Level)
> **Anti-Hallucination:** MAXIMUM (CoVe + Self-Consistency on market numbers)
> **Output Schema:** `.agent/templates/01_discovery_schema.json`
> **Carry-Forward Budget:** ≤200 tokens compressed into `phases.p01_discovery`

---

## ENTRY CARD

Display this at the start:
```
NEXUS — Phase 01: Discovery & Market Intelligence
Agent Role:   Senior Product Strategist
Input:        User's product idea
Anti-Halluc:  MAXIMUM (CoVe + Consensus)
Eval:         T1 Schema → T2 Judges (Completeness/Groundedness/Actionability)
MCP:          {mcp_available ? web_search connected : UNVERIFIED}
Steps:        Plan → Execute → Reflect → Validate
```

---

## STEP 1: PLAN (Macro-Level — HiMAC Strategy Layer)

### 1a. Load Context
// [mode: turbo]
1. Check if `.agent/state/workflow_state.json` exists with a project
   - If YES and Phase 01 is complete → display carry-forward and ask if user wants to redo
   - If YES and Phase 01 is in progress → resume from saved step
   - If NO → new project, proceed to 1b
2. Check if `.agent/memory/semantic/project_knowledge.json` exists
   - If YES → load as base context (returning project)
   - If NO → fresh start
3. Check if `.agent/memory/semantic/lessons_learned.json` exists
   - If YES → inject as additional context: "Previous project observations: {recommendations_for_next_project[0..2]}"

### 1b. Gather Input
If no existing project context, ask the user using this exact format:

```
📋 NEXUS needs 3 things to begin Discovery:

1. **PRODUCT IDEA** — What are you building? (1-3 sentences, be specific)
2. **DOMAIN** — What industry? (e.g., FinTech, HealthTech, DevTools, B2B SaaS)
3. **CONSTRAINTS** — Any hard constraints? (budget, team size, timeline, tech stack preferences)

💡 The more specific you are, the better the analysis. "An app for people" won't cut it.
```

// [mode: turbo]
3. Save user's raw input to `.agent/memory/working/current_task_context.md`

### 1c. Scale Detection & Mode Selection
// [mode: turbo]
Classify the project based on user input:
- PERSONAL: "for myself", "side project", "no monetization", "internal tool" → set mode: "lightweight"
- STARTUP: funding mentioned, users mentioned, revenue mentioned → set mode: "full"
- ENTERPRISE: existing users, B2B, compliance → set mode: "full"

LIGHTWEIGHT MODE changes:
- Skip self-consistency (3× estimates) → use single best-estimate with explicit uncertainty tag
- Skip CoVe (generate-verify loop) → use single-pass with hypothesis flagging
- TAM/SAM/SOM: provide rough order-of-magnitude only (not precise figures)
- Competitors: minimum 3 (not 5)
- Risk register: minimum 3 (not 5)
- Estimated token saving: ~6,000 tokens vs full mode
- Add to carry-forward: `"discovery_mode": "lightweight" | "full"`

### 1d. Plan the Analysis
Before executing, internally plan (do NOT show this to user):
1. Restate the idea in your own words — verify you understood it
2. Identify what's KNOWN (user said it) vs ASSUMED (you're inferring it)
3. List 3 different market angles to explore
4. Identify which claims will need CoVe verification (market numbers, competitor names)
5. Select the most defensible interpretation of the user's idea

### 1e. MCP Pre-Flight (Market Research Probe)
// [mode: turbo]
If `mcp_available` is true:
1. Check web_search MCP server is responsive
2. If yes → prepare search queries for competitor landscape and market size
3. If no → set flag: `market_data_unverified`
4. Record: `mcp_web_search: available | unavailable`

### 1f. LightRAG Knowledge Probe
// [mode: turbo]
1. Query `.agent/knowledge/semantic-memory/long-term.jsonl` for relevant patterns:
   - Domain-specific architecture patterns matching this project type
   - Lessons learned from similar projects
2. Query `.agent/knowledge/lightrag-config.json` for indexing status
3. Inject relevant patterns into plan if found (prepended with `[SOURCE: semantic_memory]`)

---

## STEP 2: EXECUTE (Micro-Level — HiMAC Action Layer)

Perform comprehensive analysis. Output MUST match the schema in `.agent/templates/01_discovery_schema.json`.

### 2a. Refined Concept
- Produce a one-liner: `[Product] is a [type] that helps [user] [outcome] by [mechanism]`
- Target user MUST be specific enough to find on LinkedIn
- If user said "everyone" → push back: specify a beachhead

### 2b. Problem Analysis
- Score severity 1-10 (10 = hair on fire)
- Frequency: how often does the user encounter this problem?
- What do they do today? (current workarounds — spreadsheets, email, and manual processes ARE alternatives)
- Why do current workarounds fail? (be specific, not generic)

### 2c. Market Sizing (⚠ CoVe + Self-Consistency ACTIVE)
This section triggers enhanced anti-hallucination:

**Self-Consistency Protocol (Tier 1 only):**
1. Estimate TAM/SAM/SOM using **top-down** approach (industry reports, comparable company revenue)
2. Estimate TAM/SAM/SOM using **bottom-up** approach (# of target users × willingness to pay)
3. Estimate TAM/SAM/SOM using **comparable** approach (similar company valuations in adjacent markets)
4. If 2 of 3 approaches agree (within 40%) → accept median
5. If all 3 diverge → present all 3 to user with LOW confidence flag

**CoVe Protocol:**
1. For each market number, ask: "What is the source for this number?"
2. If source = specific report/company → mark as VERIFIED
3. If source = logical estimate → mark as ESTIMATED with reasoning
4. If no source → mark as `⚠ UNVERIFIED` and flag

**On Tier 2/3:** Skip self-consistency. Use single best estimate with explicit confidence tag.

**Beachhead customer:** Describe a SPECIFIC person (role, company type, daily pain). Not a segment.

### 2d. Competitive Landscape
- Minimum 5 competitors (including "doing nothing" as a competitor)
- Each competitor MUST be a real company or real behavior (not invented names)
- **CoVe check:** For each competitor name, verify it's real via search if possible
- If cannot verify → mark as `⚠ UNVERIFIED` or use the generic category instead

### 2e. Differentiators
- Apply the "So What?" test to each differentiator
- Each must state MEASURABLE user impact
- Rate durability: how long before competitors replicate this?

### 2f. Risk Register
- Minimum 5 risks across at least 3 categories (market, technical, regulatory, team, financial)
- Every mitigation must be SPECIFIC and ACTIONABLE
- ❌ Bad: "Add monitoring"
- ✅ Good: "Implement Sentry error tracking with PagerDuty alerts on P0 errors within Sprint 2"
- For HealthTech/FinTech/EdTech: regulatory risks are MANDATORY. Don't skip them.

### 2g. Verdict
- **GO:** Clear PMF signal, manageable risks, defensible position
- **CONDITIONAL_GO:** Promising but 1-2 critical assumptions need validation
- **PIVOT:** Interesting space, but current approach won't work. Suggest alternative.
- **NO_GO:** Market too small, competition too entrenched, or regulatory barriers too high

**Honesty rule:** When uncertain, bias toward CONDITIONAL_GO, not GO. Be accurate, not encouraging.

---

## STEP 3: REFLECT (Review & Self-Audit)

Before finalizing, run this internal audit:

### Grounding Check (Layer 1)
- [ ] Every market number has a source tag: `[SOURCE: research|logic|user_input]`
- [ ] Every competitor is a real entity (not hallucinated)
- [ ] The beachhead customer is specific enough to find on LinkedIn
- [ ] Risks have specific mitigations (not generic platitudes)
- [ ] The verdict is honest (pessimistic if uncertain)

### Common Failure Modes (catch these)
- [ ] "Everyone" as target user → FAIL. Narrow it.
- [ ] TAM > $50B → Market defined too broadly. Narrow it.
- [ ] No indirect competitors → FAIL. Spreadsheets/email/manual ARE competitors.
- [ ] Same threat level for all competitors → FAIL. Differentiate.
- [ ] Regulatory blindness for regulated industries → FAIL. Add compliance risks.
- [ ] Optimism bias in verdict → FAIL. If uncertain, say CONDITIONAL_GO.

If ANY check fails → re-run that specific section with `⚠ CORRECTED` flag.

---

## STEP 4: VALIDATE (Quality Gate)

### 4a. Schema Validation
// [mode: turbo]
1. Produce the full output as JSON matching `.agent/templates/01_discovery_schema.json`
2. Verify all required fields present
3. Verify all maxLength constraints respected
4. Verify enums are valid values
5. If schema fails → re-generate the failing section (max 2 retries)

### 4b. Save Outputs
// [mode: turbo]
1. Save full output to `.agent/memory/episodic/phase_outputs/01_discovery.json`
2. Extract carry-forward (≤200 tokens) and update `.agent/state/workflow_state.json`:

```json
{
  "project": {
    "name": "{product_name}",
    "type": "{product_type}",
    "domain": "{domain}",
    "one_liner": "{one_liner}"
  },
  "current_phase": {
    "number": 1,
    "status": "complete",
    "step": "validate",
    "timestamp": "{ISO timestamp}",
    "execution_tier": "{tier}"
  },
  "phases": {
    "p01_discovery": {
      "verdict": "{verdict}",
      "target_user": "{beachhead_customer}",
      "core_problem": "{one sentence problem}",
      "differentiators": ["{top 3}"],
      "tam_sam_som": {"tam": "{value}", "sam": "{value}", "som": "{value}"},
      "top_risk": "{highest severity risk}",
      "confidence": "{overall confidence}"
    }
  },
  "active_constraints": [],
  "active_flags": [],
  "token_usage": {
    "total_estimated": 12000,
    "total_actual": 0,
    "by_phase": { "p01": { "estimated": 12000, "actual": 0 } }
  }
}
```

3. Log decision to `.agent/memory/episodic/decisions_log.jsonl`:
```json
{"phase": 1, "decision": "Discovery complete", "verdict": "{verdict}", "rationale": "{key reasoning}", "confidence": "{overall}", "timestamp": "{ISO}"}
```

4. Save project knowledge to `.agent/memory/semantic/project_knowledge.json`:
```json
{
  "entities": {
    "product": "{name}",
    "target_user": "{beachhead}",
    "domain": "{domain}",
    "competitors": ["{names}"]
  },
  "facts": [
    {"fact": "{key fact}", "source": "{source}", "confidence": "{H/M/L}", "timestamp": "{ISO}"}
  ]
}
```

### 4c. Display Exit Card (Eval Version)

After saving, run the eval suite:
1. **T1 Schema Check:** Validate against `.agent/templates/01_discovery_schema.json`
2. **T2 Judge Scoring:** Run completeness, groundedness, and actionability judges from `.agent/eval/judges/`
3. Record eval scores in carry-forward: `eval_scores.per_phase.phase_01`

```
NEXUS — Phase 01 COMPLETE
Verdict:      {decision} ({confidence} confidence)
Target User:  {beachhead_customer}
Core Problem: {one sentence}
Market:       TAM {tam} → SAM {sam} → SOM {som}
Top Risk:     {highest severity risk}
───────────────────────────────────────
Eval Scores:
  T1 Schema:  {PASS/FAIL}
  T2 Complete: {score}/1.0
  T2 Grounded: {score}/1.0
  T2 Actionable: {score}/1.0
───────────────────────────────────────
Output:       saved to 01_discovery.json
Tokens:       {actual}/{estimated}
Cost:         ${cost}
Flags:        {count}
───────────────────────────────────────
Next: Phase 02 — System Architecture
Say "continue" or "/nexus phase 2"
```

---

## ALSO DISPLAY: Human-Readable Summary

In addition to the Exit Card, display the key findings in a readable format:

### 📊 Discovery Summary: {Product Name}

**Concept:** {one_liner}

**Problem:** {severity}/10 severity, occurs {frequency}. Users currently {workaround} but this fails because {why_fail}.

**Market:** TAM {tam} → SAM {sam} → SOM {som}
**Beachhead:** {specific customer description}

**Top Competitors:**
| Competitor | Type | Weakness | Strength | Threat |
|:---|:---|:---|:---|:---|
| {rows} |

**Differentiators:**
1. **{claim}** → So what? {impact} (Durability: {rating})
2. **{claim}** → So what? {impact} (Durability: {rating})
3. **{claim}** → So what? {impact} (Durability: {rating})

**Top Risks:**
| Risk | Type | Likelihood | Severity | Mitigation |
|:---|:---|:---|:---|:---|
| {rows} |

**Verdict: {decision}**
{reasoning}

---

*Phase 01 complete → `/nexus continue` to advance to Phase 02 Architecture*
