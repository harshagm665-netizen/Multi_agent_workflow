---
description: "NEXUS Master Orchestrator — The central coordinator for the 10-phase product development pipeline. Start with /nexus."
---

# NEXUS MASTER ORCHESTRATOR v2.0

> **Start:** `/nexus`
> **Resume:** `/nexus continue` or just say "continue"
> **Status:** `/nexus status`

---

## ACTIVATION SEQUENCE

When the user invokes `/nexus` or any NEXUS command:

// turbo
1. **Load Version:** Read `.agent/nexus.version` → display version (v2.0.0)
2. **MCP Gateway Check:** Attempt connection to MCP Gateway (`.agent/protocols/mcp-servers.json`)
   - If gateway responds → set `mcp_available: true` in carry-forward
   - If unreachable → set `mcp_available: false`, flag `⚠ UNVERIFIED (no MCP)`
   - Load available tool list from gateway for use during phases
3. **DAG Template Loading:** Read `.agent/orchestration/dag-templates/`
   - Detect project type from state or prompt user
   - Load matching DAG template (web-app, backend-api, cli-tool, mobile-app)
   - Parse omission phases, waves, and dependencies
   - Activate DAG in carry-forward: `active_dag`
4. **Check State:** Read `.agent/state/workflow_state.json`
   - If exists and has active project → display status dashboard → ask "Continue?"
   - If doesn't exist → new project flow (Phase 00 Intake)
5. **Load Core Systems:** Read `.agent/workflows/nexus-core-systems.md` for shared protocols
6. **Detect Execution Tier:** Check `.agent/state/model_profile.json` or run probe
   - Display: `NEXUS v2.0 | Tier {N} | {model_family} | DAG: {template}`

---

## COMMAND ROUTER

When the user types a command or natural request:

### Explicit Commands (exact match, highest priority)
| Input | Action |
|:---|:---|
| `/nexus` | Activation sequence above |
| `/nexus status` | Display status dashboard (DAG + eval + cost) |
| `/nexus continue` | Resume from current_phase/current_step in DAG order |
| `/nexus phase <N>` | Validate via Sentinel → jump to Phase N |
| `/nexus retry` | Re-execute last failed step |
| `/nexus memory` | Display carry-forward state + decisions log |
| `/nexus reset` | Confirm → clear `.agent/state/` and `.agent/memory/working/` |
| `/nexus self-check` | Run adversarial probes from `.agent/guardrails/adversarial.json` |
| `/nexus export` | Concatenate all phase outputs into single markdown document |
| `/nexus mcp` | Show MCP server status and available tools |
| `/nexus a2a` | Show active multi-agent topology and worker status |
| `/nexus dag` | Show DAG progress (completed/remaining waves) |
| `/nexus cost` | Show cost breakdown by phase and model |
| `/nexus eval` | Run eval suite on last completed phase |
| `/nexus trace` | Show observability trace for current/last phase |

### Natural Language Routing
If the user sends a natural language request (not an explicit command):

1. Read `.agent/guardrails/sentinel.json` → `intent_classification`
2. Check `compound_phrases` first (priority 1, highest confidence)
3. Then `domain_terms` (priority 2)
4. Then `action_verbs` (priority 3, lowest confidence)
5. Take the highest-confidence match
6. **If confidence ≥ 0.7:** Route to that phase
7. **If confidence < 0.7 OR top two matches within 0.15 of each other:**
   - Run disambiguation protocol:
   ```
   I detected multiple possible intents:
   - **Phase {A}** ({name_A}): {conf_A} confidence
   - **Phase {B}** ({name_B}): {conf_B} confidence

   Which should I proceed with? Or could you be more specific?
   ```
8. If no match at all → default to next incomplete phase in DAG order

### Sentinel Pre-Validation (before every phase)
Before entering ANY phase:
1. Load `phase_invariants.rules` from sentinel.json
2. Check each invariant against current state
3. If ANY invariant is violated:
   ```
   SENTINEL BLOCK: Cannot enter Phase {N}.
   Reason: {invariant rule description}
   Required: {what needs to happen first}
   ```
4. If all invariants pass → proceed to phase

---

### /nexus reset — Safe Reset Protocol
1. Display what will be deleted:
   "RESET will permanently delete:
   - Active project: {project.name}
   - Phases completed: {list}
   - Decisions logged: {count}
   - Total tokens invested: ~{total_actual}
   - Total cost: ${total_cost}
   This CANNOT be undone."
2. Require typed confirmation (not just "yes"):
   "Type the project name to confirm reset: ___"
3. If user types the correct project name:
   a. Copy current state to `.agent/archive/reset_backup_{timestamp}/` BEFORE deleting
   b. Then clear `.agent/state/` and `.agent/memory/working/`
   c. Do NOT delete `.agent/memory/episodic/` or `.agent/knowledge/` — keep as historical record
   d. Confirm: "Reset complete. Archive saved to .agent/archive/reset_backup_{timestamp}/"
4. If user types wrong name → abort with: "Reset cancelled. Name did not match."

---

## DAG-AWARE PHASE PIPELINE

Execute phases in DAG wave order (not strictly linear). Each wave can have parallel phases.
Read the active DAG template from carry-forward `active_dag.waves` for the execution order.

### Wave 0: Project Intake
#### Phase 00: Project Intake & Requirements
// turbo
1. Run `.agent/workflows/nexus-phase-00-intake.md`
2. Select DAG template based on project type
3. Set active_dag in carry-forward
4. Load topology from `.agent/orchestration/topology-selector.md`

### Wave 1: Discovery
#### Phase 01: Discovery & Market Intelligence
// turbo
1. Load carry-forward state (if resuming)
2. Run MCP pre-flight: verify MCP gateway availability for web research
3. Run `.agent/workflows/nexus-phase-01-discovery.md`
4. Validate output against `.agent/templates/01_discovery_schema.json`
5. Run eval suite: T1 schema check, T2 judge scoring (completeness, groundedness, actionability)
6. Update carry-forward: `phases.p01_discovery`, `eval_scores`
7. Display Exit Card with eval results

### Wave 2: Architecture + Design (parallel if DAG allows)
#### Phase 02: System Architecture & Technical Design
// turbo
1. Load carry-forward: `phases.p01_discovery` required
2. Run `.agent/workflows/nexus-phase-02-architecture.md`
3. Validate → eval → update carry-forward → update state

#### Phase 03: Design System & UX Engineering (omitted for backend-api, cli-tool)
// turbo
1. Load carry-forward: `phases.p01_discovery` + `phases.p02_architecture` required
2. Run `.agent/workflows/nexus-phase-03-design-system.md`
3. Validate → eval → update carry-forward → update state

### Wave 3: Agent Design + PRD (parallel if DAG allows)
#### Phase 04: Mega-Prompt Engineering & Agent Design (omitted if no AI features)
// turbo
1. Load carry-forward: `phases.p01_discovery` through `phases.p03_design` required
2. Run `.agent/workflows/nexus-phase-04-agent-design.md`
3. Validate → eval → update carry-forward → update state

#### Phase 05: Product Requirements Document
// turbo
1. Load carry-forward: all prior phases
2. Run `.agent/workflows/nexus-phase-05-prd.md`
3. Additionally save `PRD_v1.md` to project root (human-readable)
4. Validate → eval → update carry-forward → update state

### Wave 4: Implementation
#### Phase 06: Implementation & Code Generation
// turbo
1. Load carry-forward: `phases.p02_architecture` + `phases.p03_design` + `phases.p05_prd` required
2. Run MCP pre-flight: verify filesystem MCP server is available
3. Assign TTC tier per code unit based on complexity
4. Run `.agent/workflows/nexus-phase-06-implementation.md`
5. Validate: code compiles, linting passes
6. Run eval suite: T1 schema, T2 groundedness, T4 empirical (build + test)
7. Update carry-forward → update state

### Wave 5: Security + Testing (parallel)
#### Phase 07: Security Audit & Compliance
// turbo
1. Load carry-forward: `phases.p02_architecture` + `phases.p06_implementation` required
2. Run `.agent/workflows/nexus-phase-07-security.md`
3. Multi-agent consensus ENABLED for vulnerability assessment
4. Validate → eval → update carry-forward → update state

#### Phase 08: Testing & Quality Assurance
// turbo
1. Load carry-forward: `phases.p05_prd` + `phases.p06_implementation` required
2. Run `.agent/workflows/nexus-phase-08-testing.md`
3. Validate: tests pass, coverage measured
4. Validate → eval → update carry-forward → update state

### Wave 6: Deployment
#### Phase 09: Deployment & Launch (requires HITL approval)
// turbo
1. Load carry-forward: `phases.p06_implementation` + `phases.p08_testing` required
2. Check HITL gate: pause for human approval before execution
3. Run `.agent/workflows/nexus-phase-09-deployment.md`
4. Validate: deployment automated, rollback tested
5. Validate → eval → update carry-forward → update state

### Wave 7: Monitoring
#### Phase 10: Post-Launch Monitoring & Iteration
// turbo
1. Load carry-forward: `phases.p05_prd` + `phases.p09_deployment` required
2. Run `.agent/workflows/nexus-phase-10-monitoring.md`
3. Validate → eval → update carry-forward → update state
4. Display final completion summary with full cost + eval report

---

## CROSS-SESSION CONTINUITY

When the user says "continue", "next", "go on", "proceed":
// turbo
1. Read `.agent/state/workflow_state.json`
2. Load carry-forward state
3. Check DAG for next wave/phase
4. If `status == "complete"` → advance to next phase in DAG wave order
5. If `status == "in_progress"` → resume from `step`
6. If `status == "failed"` → offer retry or skip
7. **Execute immediately. Do NOT ask for re-explanation.**

---

## STATUS DASHBOARD

When `/nexus status` is invoked:
// turbo
1. Read `.agent/state/workflow_state.json`
2. Load active DAG from carry-forward
3. Read eval scores from carry-forward
4. Read cost tracking from carry-forward
5. Display:

```
STATUS DASHBOARD — NEXUS v2.0
Project:      {project.name}
DAG:          {active_dag.template} | Wave {current_wave}/{total_waves}
Topology:     {topology}
Exec Env:     {execution_env}
MCP:          {mcp_available ? 'Connected' : 'Unavailable'}
Cost:         ${total_cost} / ${budget} ({pct}%)

Phase 00: Intake              [{progress}] {status}
Phase 01: Discovery           [{progress}] {status}  Eval: {t2_score}
Phase 02: Architecture        [{progress}] {status}  Eval: {t2_score}
Phase 03: Design System       [{progress}] {status}  Eval: {t2_score}
Phase 04: Agent Design        [{progress}] {status}  Eval: {t2_score}
Phase 05: PRD                 [{progress}] {status}  Eval: {t2_score}
Phase 06: Implementation      [{progress}] {status}  Eval: {t2_score}
Phase 07: Security            [{progress}] {status}  Eval: {t2_score}
Phase 08: Testing             [{progress}] {status}  Eval: {t2_score}
Phase 09: Deployment          [{progress}] {status}  Eval: {t2_score}
Phase 10: Monitoring          [{progress}] {status}  Eval: {t2_score}

Tokens Used:  {total} across {N} phases
Decisions:    {count} logged
Flags:        {count} ({details})
```

---

## SENTINEL POST-VALIDATION (after every phase)

// turbo
1. Verify phase output file exists at expected path
2. Verify carry-forward state is updated with new phase data
3. Verify decisions_log.jsonl has a new entry
4. Check anomaly thresholds (suspiciously fast, suspiciously short)
5. Verify eval_scores were recorded for the phase
6. Verify cost_tracking was updated
7. If any check fails → flag but don't block (post-check is advisory)
