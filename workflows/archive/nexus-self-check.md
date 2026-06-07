### Check 7: Schema Version Alignment
1. Read `nexus.version` → get `carry_forward_schema_version`
2. Read `templates/carry_forward_schema.json` → get `$id` field → extract version from it
3. If versions don't match → report `❌ SCHEMA MISMATCH: nexus.version expects {v1}, carry_forward_schema.json is {v2}`
4. If `.agent/state/workflow_state.json` exists → check its `schema_version` field against current schema version
5. If state schema_version < current → report `⚠ MIGRATION NEEDED: state file is v{old}, run /nexus migrate`
6. Result: `Schema alignment: ✅ all versions match` or `❌ version conflict detected`

---
description: "NEXUS Self-Check — Validates internal consistency of the NEXUS system itself. Run with /nexus self-check."
---

# 🔍 NEXUS Self-Check

> Run this to validate that the NEXUS system's own files are consistent, well-formed, and internally coherent.
> This is NEXUS maintaining itself — the answer to "who maintains the Sentinel rules?"

---

## WHEN TO RUN

- After any NEXUS version upgrade (`/nexus upgrade`)
- After manually editing any `.agent/` file
- Before starting a new project
- When something feels "off" in the workflow behavior

---

## SELF-CHECK PROTOCOL

// turbo-all

### Check 1: File Manifest Integrity
1. Read `.agent/nexus.version` → get `files_manifest` array
2. For each file in the manifest:
   - Verify the file exists at `.agent/{path}`
   - If missing → report `❌ MISSING: {path}`
3. Scan `.agent/` recursively for files NOT in the manifest
   - If found → report `⚠️ UNTRACKED: {path}` (not fatal, but note it)
4. Result: `{found}/{expected} files present`

### Check 2: Sentinel Rules Coherence
1. Read `.agent/guardrails/sentinel.json`
2. Verify JSON is valid (parseable)
3. For each phase referenced in `intent_classification.compound_phrases`:
   - Verify the phase number exists in `phase_names`
   - Verify a workflow file exists: `.agent/workflows/nexus-phase-{NN}-*.md`
4. For each invariant in `phase_invariants.rules`:
   - Verify referenced phases exist (e.g., "Phase 02 + 05" → both exist)
5. Result: `{valid}/{total} routing rules verified, {valid}/{total} invariants verified`

### Check 3: Carry-Forward Schema Completeness
1. Read `.agent/templates/carry_forward_schema.json`
2. Verify JSON schema is valid
3. For each phase (p01 through p10):
   - Verify a property exists in `phases` object
   - Verify it has `required` fields defined
4. Cross-reference: every phase mentioned in sentinel.json has a matching section
5. Result: `{covered}/{total} phases have carry-forward schemas`

### Check 4: Adapter Registry Well-Formedness
1. Read `.agent/adapters/registry.json`
2. Verify JSON is valid
3. For each adapter in `adapters`:
   - Verify `detection` is a non-empty array (except `generic`)
   - Verify `capabilities` has required keys: `max_context`, `structured_output`, `tool_calling`
   - Verify `quirks` is an array where each item has `issue` and `workaround`
4. Verify `fallback_chain.steps` has exactly 4 entries
5. Verify `probe_schema.test_prompt` is non-empty
6. Result: `{valid}/{total} adapters verified, fallback chain intact`

### Check 5: State File Consistency
1. If `.agent/state/workflow_state.json` exists:
   - Verify `current_phase.number` is 0-10
   - Verify `current_phase.status` is one of the valid enums
   - If status is "complete" for Phase N, verify `.agent/memory/episodic/phase_outputs/0{N}_*.json` exists
   - Verify no phase output exists for a phase AFTER `current_phase.number`
2. If no state file exists → report `ℹ️ No active project (clean state)`
3. Result: `State consistent` or `⚠️ State inconsistencies found: {list}`

### Check 6: Memory Directory Structure
1. Verify these directories exist:
   - `.agent/memory/working/`
   - `.agent/memory/episodic/`
   - `.agent/memory/episodic/phase_outputs/`
   - `.agent/memory/semantic/`
2. If missing → create them (self-healing)
3. Result: `Memory structure valid` or `🔧 Created missing directories: {list}`

---

### Check 7: Schema Version Alignment
1. Read `nexus.version` → get `carry_forward_schema_version`
2. Read `templates/carry_forward_schema.json` → get `$id` field → extract version from it
3. If versions don't match → report `❌ SCHEMA MISMATCH: nexus.version expects {v1}, carry_forward_schema.json is {v2}`
4. If `.agent/state/workflow_state.json` exists → check its `schema_version` field against current schema version
5. If state schema_version < current → report `⚠ MIGRATION NEEDED: state file is v{old}, run /nexus migrate`
6. Result: `Schema alignment: ✅ all versions match` or `❌ version conflict detected`

## OUTPUT FORMAT

```
╔══════════════════════════════════════════════════════════╗
║  🔍 NEXUS SELF-CHECK REPORT                             ║
║  Version: {version}                                      ║
║  Date: {timestamp}                                       ║
╠══════════════════════════════════════════════════════════╣
║  1. File Manifest:     {✅|❌} {found}/{expected} files  ║
║  2. Sentinel Rules:    {✅|❌} {detail}                  ║
║  3. Carry-Forward:     {✅|❌} {covered}/10 phases       ║
║  4. Adapter Registry:  {✅|❌} {valid}/{total} adapters  ║
║  5. State Consistency: {✅|❌|ℹ️} {detail}               ║
║  6. Memory Structure:  {✅|🔧} {detail}                  ║
║  7. Schema Alignment:  {✅|❌} {detail}                    {✅|🔧} {detail}                  ║
╠══════════════════════════════════════════════════════════╣
║  Overall: {ALL CLEAR | ISSUES FOUND}                     ║
║  {If issues: list each with remediation}                 ║
╚══════════════════════════════════════════════════════════╝
```

---

## SELF-HEALING ACTIONS

If the self-check finds fixable issues, it fixes them automatically:
- Missing memory directories → create them
- Untracked files → add to manifest
- Malformed JSON → report exact parse error location

If the self-check finds unfixable issues, it reports them clearly:
- Missing workflow files → "Run `/nexus upgrade` or create: {path}"
- State inconsistencies → "Run `/nexus reset` to clear state, or manually fix: {file}"
- Adapter probe failures cached → "Model {X} failed structured output. Using fallback level {N}."
