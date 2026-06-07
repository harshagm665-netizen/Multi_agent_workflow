# Phase 00 — Project Intake & Configuration

> **Agent Role:** Project Intake Coordinator
> **Purpose:** Gather minimal context to configure NEXUS before Phase 01
> **Estimated tokens:** ~1,000 (conversational, no heavy analysis)
> **Not a pipeline phase** — runs once, does not appear in the 10-phase dashboard

## Protocol
1. Greet the user and display the quick-start prompt (see below)
2. Based on responses, set carry-forward fields: project.name, project.type, project.domain, active_constraints
3. Determine discovery_mode: lightweight vs full (see Phase 01 fix)
4. Detect execution environment (see Phase 06 fix)
5. Write initial workflow_state.json with status: "intake_complete"
6. Route to Phase 01

## Quick-Start Prompt
"Welcome to NEXUS. Answer 4 questions to begin:

1. What are you building? (1-3 sentences)
2. Who is it for? (specific person, not 'everyone')
3. Is this: [A] Personal project  [B] Startup  [C] Enterprise internal tool
4. Any hard constraints? (tech stack, timeline, budget, team size)

Type your answers and I'll configure NEXUS and begin Phase 01."

## Mode Decision
- Answer A → discovery_mode: "lightweight", execution_env: detection deferred to Phase 06
- Answer B → discovery_mode: "full"
- Answer C → discovery_mode: "full", add `active_constraint: "enterprise_compliance_required"`
