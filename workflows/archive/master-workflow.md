---
description: Master Agentic Agency Workflow - Enterprise-Grade Product Development System. The ultimate 7-phase product development pipeline with persistent memory, cross-session state, and zero-hallucination guarantees.
---

# 🏗️ MASTER AGENTIC AGENCY WORKFLOW v3.0

> **Classification:** Production-Grade | Model-Agnostic | Enterprise-Ready
> **Engineered for:** Top 0.1% product development standards (FAANG/Stripe/Linear/Figma-tier)

---

## ⚡ ACTIVATION

To start the workflow, say: `/master-workflow`

The system will:
1. Load persistent memory from `.agent/memory/`
2. Check current phase state from `.agent/state/workflow_state.json`
3. Resume from the last completed step — **zero re-context needed**
4. Execute the next phase with full chain-of-verification

---

## 🧠 MEMORY SYSTEM

Before ANY action, check these files:
- `.agent/memory/project_context.md` — Master project state
- `.agent/memory/decisions_log.md` — All decisions made
- `.agent/memory/phase_outputs/` — Outputs from each phase
- `.agent/state/workflow_state.json` — Current phase/step

If moving to a new chat:
1. Read `.agent/state/workflow_state.json` to get current phase
2. Read all files in `.agent/memory/phase_outputs/` for context
3. Resume from `current_step` in state file
4. **NEVER ask the user to re-explain anything**

---

## 📋 THE 7-PHASE PIPELINE

Execute phases in strict order. Never skip. Each phase auto-feeds the next.

### Phase 01: Discovery & Idea Validation
// turbo
1. Read `.agent/memory/project_context.md` for any existing context
2. Run `/phase-01-discovery` workflow
3. Save output to `.agent/memory/phase_outputs/01_discovery.md`
4. Update `.agent/state/workflow_state.json` with `{"current_phase": 1, "status": "complete"}`

### Phase 02: Architecture & System Design
// turbo
1. Load Phase 01 output from `.agent/memory/phase_outputs/01_discovery.md`
2. Run `/phase-02-architecture` workflow
3. Save output to `.agent/memory/phase_outputs/02_architecture.md`
4. Update state to `{"current_phase": 2, "status": "complete"}`

### Phase 03: Mega-Prompt Engineering
// turbo
1. Load Phase 01 + 02 outputs
2. Run `/phase-03-mega-prompt` workflow
3. Save output to `.agent/memory/phase_outputs/03_mega_prompt.md`
4. Save production prompt to `.agent/memory/SYSTEM_PROMPT_v1.txt`
5. Update state to `{"current_phase": 3, "status": "complete"}`

### Phase 04: Multi-Agent Design
// turbo
1. Load Phase 01-03 outputs
2. Run `/phase-04-agents` workflow
3. Save output to `.agent/memory/phase_outputs/04_agents.md`
4. Update state to `{"current_phase": 4, "status": "complete"}`

### Phase 05: Product Requirements Document
// turbo
1. Load Phase 01-04 outputs
2. Run `/phase-05-prd` workflow
3. Save output to `.agent/memory/phase_outputs/05_prd.md`
4. Save PRD to project root as `PRD_v1.md`
5. Update state to `{"current_phase": 5, "status": "complete"}`

### Phase 06: Critic Review & Stress Testing
// turbo
1. Load ALL phase outputs (01-05)
2. Run `/phase-06-critic` workflow (3 critic passes)
3. Save output to `.agent/memory/phase_outputs/06_critic.md`
4. Generate triage table of P0/P1/P2 issues
5. Update state to `{"current_phase": 6, "status": "complete"}`

### Phase 07: Execution Plan & Sprint Structure
// turbo
1. Load ALL phase outputs + critic fixes
2. Run `/phase-07-execution` workflow
3. Save output to `.agent/memory/phase_outputs/07_execution.md`
4. Generate launch checklist
5. Update state to `{"current_phase": 7, "status": "complete"}`

---

## 🔄 CROSS-SESSION CONTINUITY

When the user says "continue", "next step", or "move to next":
1. Read `.agent/state/workflow_state.json`
2. Identify `current_phase` and `status`
3. If status is "complete", advance to next phase
4. If status is "in_progress", resume from `current_step`
5. Load all required context from `.agent/memory/`
6. **Execute immediately — do NOT ask for clarification**

---

## 🛡️ ANTI-HALLUCINATION PROTOCOL

Every output must pass this verification before being saved:

1. **Claim Extraction:** Break output into atomic claims
2. **Source Check:** Each claim must reference a specific input, research, or reasoning chain
3. **Confidence Tag:** Mark each claim as VERIFIED / LIKELY / UNCERTAIN
4. **Self-Review:** Apply the 5-point adversarial review (Pattern 07)
5. **Format Validation:** Ensure output matches the required schema exactly

If any claim is UNCERTAIN, flag it with `⚠ UNVERIFIED` and suggest what evidence would resolve it.
