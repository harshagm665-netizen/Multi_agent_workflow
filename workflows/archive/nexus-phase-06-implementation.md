---
description: "Phase 06 - Implementation & Code Generation. Code generation, component implementation, API development, database setup."
---

# Phase 06 — Implementation & Code Generation

> **Agent Role:** Staff Software Engineer
> **Anti-Hallucination:** STANDARD (Code compiles, lints, schema validates)
> **Output Schema:** `.agent/templates/06_implementation_schema.json`
> **Required Input:** `phases.p02_architecture` + `phases.p03_design` + `phases.p05_prd`
> **This is the BUILD phase.** Real code is generated, files are created, the project takes shape.

---

## ENTRY CARD

```
NEXUS — Phase 06: Implementation & Code Generation
Agent Role:   Staff Software Engineer
Input:        Phase 02 (Arch) + 03 (Design) + 05 (PRD)
Anti-Halluc:  MCP-grounded file verification + TTC scaling
Eval:         T1 Schema → T2 Groundedness → T4 Empirical (build+test)
MCP:          {mcp_available ? filesystem connected : chat_only mode}
TTC Tier:     {economy | standard | high} (per code unit)
Steps:        Plan → Execute → Reflect → Validate
```

---

## STEP 1: PLAN

### 1a. Environment Detection (BEFORE any code generation)
// [mode: turbo]
Determine execution environment:
- FILESYSTEM_AVAILABLE: Can you write files? Test by attempting to read `.agent/nexus.version`. If yes → proceed normally.
- CHAT_ONLY: No filesystem. All "code generation" means producing complete, copy-paste-ready code blocks in the response. Build verification is manual (user must run it).
- CLAUDE_CODE: Full terminal access. Run actual commands. Verify output.

Set `execution_env` in carry-forward: `"filesystem": "available" | "chat_only" | "claude_code"`

For CHAT_ONLY mode:
- Every code output is a complete, runnable file block — no stubs, no TODOs, no "implement this"
- Build status in the schema is set to `{ "compiles": null, "lint_status": "unverified", "dev_server_starts": null }`
- Add an `active_flag`: `{ "source_phase": 6, "severity": "P1", "message": "Build unverified — chat-only environment. User must run locally." }`
- Exit card must explicitly state: "⚠ BUILD UNVERIFIED — copy code to your local environment to verify"

// [mode: turbo]
1. Load carry-forward: architecture (stack, data model, API), design system (tokens, components), PRD (features, milestones)

### 1b. MCP Pre-Flight (Filesystem Probe)
// [mode: turbo]
If `mcp_available` is true:
1. Verify filesystem MCP server is responsive (read/write test)
2. List current directory contents to understand existing structure
3. Check if project scaffolding already exists
4. If filesystem unavailable → fall back to CHAT_ONLY mode, set flag
Record: `mcp_filesystem: available | unavailable`

### 1c. TTC Tier Assignment Per Code Unit
// [mode: turbo]
For each code unit (file, module, component) in the build plan, assign TTC tier:
- **ECONOMY** (single pass, no review): Boilerplate, config files, seed data, CSS variables
- **STANDARD** (generate + self-review + fix): Standard components, utility functions, API routes
- **HIGH** (generate + review + critique + fix + final): Auth logic, payment processing, data validation, security-critical code

Assignment signals:
- Complexity from PRD: simple CRUD → economy; business logic → standard; security-sensitive → high
- Risk from Phase 07 carry-forward: if flagged P0 → force HIGH tier
- Cost profile from `.agent/cost/router-config.yaml`: economy profile caps at STANDARD

### 1d. Plan Build Order
2. Plan build order based on Milestone 1 (Foundation):
   - Project scaffolding (framework init, dependencies)
   - Database schema / migrations
   - Auth setup
   - Core layout and navigation
   - Design system implementation (CSS variables, base components)
3. Then Milestone 2 (Core Features):
   - Implement MUST-HAVE features in dependency order
4. Create a build checklist from PRD features

---

## STEP 2: EXECUTE

### 2a. Project Scaffolding
// turbo
1. Initialize the project using the framework from Phase 02
   - Use `npx -y` with appropriate create script
   - Initialize in current directory (`./`)
   - Non-interactive mode
2. Install dependencies from Phase 02 tech stack
3. Configure: linting (ESLint), formatting (Prettier), TypeScript (if applicable)

### 2a.5 MCP-Grounded File Verification
// [mode: turbo]
After scaffolding, if MCP is available:
1. Read back each generated file via MCP filesystem → verify content was written correctly
2. Check file permissions and encoding
3. Verify directory structure matches plan
4. For each verified file, mark claims as `[SOURCE: filesystem]` (highest confidence)
5. If any file content differs from expected → flag and regenerate
6. If MCP unavailable → all file claims marked `UNVERIFIED (no MCP)`

### 2b. Design System Implementation
1. Create CSS file with all design tokens from Phase 03:
   - Color variables (light + dark mode)
   - Typography variables
   - Spacing scale
   - Border radius scale
   - Breakpoint mixins/media queries
   - Animation/transition defaults
2. Implement base components from Phase 03 component list
3. Ensure WCAG AA compliance on all interactive elements

### 2c. Database & Data Model
1. Create database schema based on Phase 02 data model
   - If Supabase → use MCP tools to apply migrations
   - If other → generate SQL migration files
2. Set up ORM/query layer if applicable
3. Seed data for development (if helpful)

### 2d. Authentication
1. Implement auth based on Phase 02 auth choice
2. Create: signup, login, logout, password reset flows
3. Set up protected routes / middleware
4. Role-based access control if required

### 2e. Core Layout & Navigation
1. Implement page layout (header, sidebar, main content, footer)
2. Build navigation from Phase 05 sitemap
3. Implement responsive behavior per Phase 03 breakpoints
4. Add route setup for all pages from Phase 05

### 2f. TTC-Aware Feature Implementation
For each MUST-HAVE feature from Phase 05 (in dependency order):

**ECONOMY TIER (single pass):**
1. Create necessary components + implement logic in one pass
2. Connect to API/database
3. Add loading/error states
4. Check against acceptance criteria from PRD
5. Skip self-review (cost optimization)

**STANDARD TIER (generate + review + fix):**
1. Create necessary components
2. Implement business logic
3. Connect to API/database
4. Add loading/error states + form validation
5. Self-review: check against PRD acceptance criteria
6. Fix any issues found in self-review
7. MCP-grounded check: verify file contents via MCP filesystem

**HIGH TIER (generate + review + critique + fix + final):**
1. Create necessary components
2. Implement business logic
3. Connect to API/database
4. Add loading/error states + form validation
5. Generate critique of own implementation (what could go wrong?)
6. Apply fixes based on critique
7. MCP-grounded check: verify file contents via filesystem MCP
8. Final review: acceptance criteria + edge cases + error handling + security
9. Run linter on the specific file before proceeding

### 2g. API Implementation
1. Create API routes/endpoints from Phase 02 API design
2. Implement request validation
3. Add error handling with appropriate HTTP status codes
4. Connect to database layer

---

## STEP 3: REFLECT

- [ ] Project compiles without errors
- [ ] Linting passes (zero errors, warnings acceptable)
- [ ] Design tokens from Phase 03 are actually used (not hardcoded values)
- [ ] Auth is implemented, not deferred
- [ ] All MUST-HAVE features from Phase 05 M1+M2 are implemented
- [ ] API endpoints match Phase 02 design
- [ ] Responsive layout works at all Phase 03 breakpoints
- [ ] No placeholder content ("Lorem ipsum", "TODO", "fix later")

---

## STEP 4: VALIDATE

### 4a. Build Verification
// turbo
1. Run `npm run build` (or equivalent) — must pass
2. Run linter — must pass with zero errors
3. Verify the dev server starts without crash

### 4b. Save Outputs
// turbo
1. Save build report to `.agent/memory/episodic/phase_outputs/06_implementation.json`
2. Update carry-forward with: files_created, lines_of_code, build_status, lint_status
3. Log decision, update state

### 4c. Run Eval Suite
// [mode: turbo]
1. **T1 Schema Check:** Validate against `.agent/templates/06_implementation_schema.json`
2. **T2 Groundedness Judge:** Run groundedness judge from `.agent/eval/judges/groundedness-v1.md`
   - Every file claim should trace to `[SOURCE: filesystem]` if MCP was available
3. **T4 Empirical:** Build status, lint status, test results
4. Record eval scores in carry-forward: `eval_scores.per_phase.phase_06`
5. Record cost in carry-forward: `cost_tracking.per_phase_cost.phase_06`

### 4d. Display Exit Card (Eval Version)

```
NEXUS — Phase 06 COMPLETE
Files:        {files_created} created, {modified} modified
Build:        {passing|failing}
Lint:         {clean|warnings|errors}
TTC Tier:     {economy/standard/high} (per code unit)
Features:     {implemented}/{total} MUST-HAVE complete
───────────────────────────────────────
Eval Scores:
  T1 Schema:  {PASS/FAIL}
  T2 Grounded: {score}/1.0
  T4 Build:   {PASS/FAIL}
  T4 Lint:    {PASS/FAIL}
───────────────────────────────────────
Output:       saved to 06_implementation.json
Tokens:       {actual}/{estimated}
Cost:         ${cost}
MCP:          {mcp_available ? verified : UNVERIFIED}
Flags:        {count}
───────────────────────────────────────
Next: Phase 07 — Security Audit & Compliance
```

---

*Phase 06 complete → `/nexus continue` to advance to Phase 07*
