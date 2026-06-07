---
description: "Phase 04 - Mega-Prompt Engineering & Agent Design. System prompts, agent roles, tool schemas, and multi-agent orchestration."
---

# Phase 04 — Mega-Prompt Engineering & Agent Design

> **Agent Role:** Prompt Engineer + Multi-Agent Architect
> **Anti-Hallucination:** STANDARD (Schema + Adversarial)
> **Output Schema:** `.agent/templates/04_agent_design_schema.json`
> **Required Input:** `phases.p01_discovery` through `phases.p03_design`

---

## ENTRY CARD

```
╔══════════════════════════════════════════════════════════╗
║  🔮 NEXUS — Phase 04: Mega-Prompt & Agent Design        ║
║  ─────────────────────────────────────────────────────── ║
║  Agent Role:   Prompt Engineer + Multi-Agent Architect   ║
║  Input:        Phases 01-03 (loaded)                    ║
║  Steps:        Plan → Execute → Reflect → Validate      ║
╚══════════════════════════════════════════════════════════╝
```

---

## STEP 1: PLAN

### 1a. Relevance Check
// [mode: turbo]
Before executing: does this phase apply to this product type?
- Phase 04 (Agent Design): If product has no AI features → scope to development process prompts only. Skip orchestration patterns, tool schemas. Estimated token saving: ~4,000 tokens.

// [mode: turbo]
1. Load carry-forward from phases 01-03
2. Determine: Does this product need AI/LLM features? 
   - If YES → design the AI agent architecture for the PRODUCT
   - If NO → design the system prompt for the DEVELOPMENT PROCESS only
3. Identify what tools/APIs the AI system (if any) needs access to

---

## STEP 2: EXECUTE

### 2a. Product AI Architecture (if product uses AI)

**Agent Inventory:**
For each AI agent in the product:
- **Name:** Descriptive role name
- **Responsibility:** Single-sentence scope (non-overlapping with other agents)
- **Input:** What it receives
- **Output:** What it produces
- **Tools:** What APIs/databases/services it can call
- **Guardrails:** What it's NOT allowed to do

**Orchestration Pattern:**
- Single agent (simple products)
- Supervisor/Worker (one orchestrator, multiple specialized workers)
- Pipeline (sequential processing)
- Select pattern based on Phase 02 architecture

### 2b. System Prompt Engineering

For each agent, generate a production system prompt following this structure:

```markdown
## Identity
You are [role]. You [core responsibility].

## Context
You work within [product name], a [product type] that [one-liner from Phase 01].

## Instructions
1. [Specific instruction with measurable criteria]
2. [Specific instruction]
3. [Specific instruction]

## Constraints
- NEVER [hard boundary]
- ALWAYS [mandatory behavior]
- If uncertain about [X], [fallback behavior]

## Output Format
[Exact schema or template for responses]

## Examples
[2-3 few-shot examples for critical behaviors]
```

**Prompt Quality Criteria:**
- No ambiguous instructions ("be helpful" → bad. "Respond in ≤3 sentences using data from the user's profile" → good)
- Every instruction is testable (you can write a test case for it)
- Constraints are explicit, not implied
- Output format is structured (JSON, template, or clear markdown)

### 2c. Tool Schemas

For each tool the agent(s) can call:
- **Name:** Snake_case function name
- **Description:** What it does (1 sentence)
- **Parameters:** JSON schema with types, descriptions, required fields
- **Returns:** Response schema
- **Auth:** Required permissions
- **Rate Limits:** If applicable

### 2d. Edge Case Testing

For each agent, define 3 edge cases:
1. **Adversarial input:** What happens with malicious/nonsensical input?
2. **Missing data:** What happens when required context is unavailable?
3. **Boundary condition:** What happens at the limits (max length, empty input, etc.)?

For each, define:
- The test input
- Expected behavior
- Actual behavior (mark as TODO until Phase 08)

---

## STEP 3: REFLECT

- [ ] Agent roles are non-overlapping (no two agents do the same thing)
- [ ] System prompts are specific and testable (no vague instructions)
- [ ] Every tool has a complete schema
- [ ] Edge cases cover adversarial, missing data, and boundary conditions
- [ ] If product doesn't use AI, this phase is appropriately scoped (dev prompts only)

---

## STEP 4: VALIDATE

// turbo
1. Validate against schema
2. Save to `.agent/memory/episodic/phase_outputs/04_agent_design.json`
3. Update carry-forward, log decision, update state
4. Display Exit Card

```
╔══════════════════════════════════════════════════════════╗
║  ✅ Phase 04 COMPLETE — Mega-Prompt & Agent Design       ║
║  ─────────────────────────────────────────────────────── ║
║  Agents:       {agent_count} defined                    ║
║  Tools:        {tool_count} schemas                     ║
║  Edge Cases:   {edge_case_count} documented             ║
║  ─────────────────────────────────────────────────────── ║
║  Next: Phase 05 — Product Requirements Document          ║
╚══════════════════════════════════════════════════════════╝
```

---

*Phase 04 complete → `/nexus continue` to advance to Phase 05*
