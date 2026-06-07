---
description: "Phase 08 - Testing & Quality Assurance. Unit tests, integration tests, E2E tests, performance baselines, and coverage reporting."
---

# Phase 08 — Testing & Quality Assurance

> **Agent Role:** QA Engineer + Test Architect
> **Anti-Hallucination:** STANDARD (Tests either pass or fail — binary verification)
> **Output Schema:** `.agent/templates/08_testing_schema.json`
> **Required Input:** `phases.p05_prd` + `phases.p06_implementation`

---

## ENTRY CARD

```
╔══════════════════════════════════════════════════════════╗
║  🔮 NEXUS — Phase 08: Testing & Quality Assurance       ║
║  ─────────────────────────────────────────────────────── ║
║  Agent Role:   QA Engineer + Test Architect              ║
║  Input:        Phase 05 (PRD) + Phase 06 (Code)          ║
║  Steps:        Plan → Execute → Reflect → Validate      ║
╚══════════════════════════════════════════════════════════╝
```

---

## STEP 1: PLAN

// turbo
1. Load PRD: acceptance criteria for each feature (these become test cases)
2. Load implementation: file structure, components, API endpoints
3. Determine testing strategy based on stack:
   - React/Next.js → Vitest/Jest + React Testing Library + Playwright
   - Vue/Nuxt → Vitest + Vue Test Utils + Playwright
   - Backend API → Vitest/Jest/pytest + Supertest/httpx
4. Plan test pyramid: many unit tests, fewer integration, surgical E2E

---

## STEP 2: EXECUTE

### 2a. Test Infrastructure Setup
// turbo
1. Install testing dependencies (Vitest/Jest, Testing Library, Playwright, etc.)
2. Configure test runner
3. Set up test utilities (mock factories, test helpers, fixtures)
4. Configure code coverage reporting

### 2b. Unit Tests
For each component/function:
- Test normal behavior (happy path)
- Test edge cases (empty input, max length, boundary values)
- Test error handling (invalid input, network failure simulation)
- Test accessibility (ARIA attributes, keyboard navigation)

**Naming Convention:** `describe('[ComponentName]', () => { it('should [behavior] when [condition]') })`

**Priority:** Test MUST-HAVE features first, then SHOULD-HAVE.

### 2c. Integration Tests
For each API endpoint:
- Test request/response contract (correct status codes, response shape)
- Test auth (authenticated vs unauthenticated access)
- Test data persistence (create → read → verify)
- Test error responses (400, 401, 403, 404, 500)

For each feature flow:
- Test component → API → database round-trip
- Test multi-step workflows (signup → verify → login → use feature)

### 2d. E2E Tests (Critical Paths Only)
Using Playwright or equivalent browser automation:

Test the top 3 critical user flows from Phase 05:
1. **Signup/Login flow:** Full auth journey
2. **Core value flow:** The main action the product enables
3. **Key conversion flow:** The business-critical path

For each E2E test:
- Navigate to page
- Interact with elements (click, type, select)
- Assert visual state and data correctness
- Take screenshot on failure

### 2e. Performance Baselines
Establish baseline metrics:
- **Page load time:** First Contentful Paint, Largest Contentful Paint
- **API response time:** p50, p95 latencies for core endpoints
- **Bundle size:** Total JavaScript, CSS bundle sizes
- **Lighthouse score:** Performance, Accessibility, Best Practices, SEO

### 2f. Bug Tracking
For each failing test or discovered issue:
- **ID:** BUG-{NNN}
- **Severity:** P0 (blocker) / P1 (major) / P2 (minor) / P3 (cosmetic)
- **Description:** What's wrong
- **Steps to reproduce:** Exact steps
- **Expected vs Actual:** What should happen vs what happens
- **Fix:** Proposed remediation (or apply fix immediately)

---

## STEP 3: REFLECT

- [ ] Code coverage ≥ 80% (or justified reason for lower)
- [ ] All MUST-HAVE features have test coverage
- [ ] All critical user flows have E2E tests
- [ ] Zero P0 bugs remaining (or escalated with remediation plan)
- [ ] Performance baselines are documented (not skipped)
- [ ] Tests are deterministic (no flaky tests left in suite)

---

## STEP 4: VALIDATE

// turbo
1. Run full test suite → capture pass/fail counts
2. Run coverage report → capture percentage
3. Save to `.agent/memory/episodic/phase_outputs/08_testing.json`
4. If P0 bugs found → add to `active_flags`
5. If security issues from Phase 07 unfixed → flag
6. Update carry-forward, log decision, update state

```
╔══════════════════════════════════════════════════════════╗
║  ✅ Phase 08 COMPLETE — Testing & Quality Assurance      ║
║  ─────────────────────────────────────────────────────── ║
║  Unit Tests:   {count} ({pass} pass / {fail} fail)      ║
║  Integration:  {count} ({pass} pass / {fail} fail)      ║
║  E2E Tests:    {count} ({pass} pass / {fail} fail)      ║
║  Coverage:     {percent}%                                ║
║  P0 Bugs:      {count}                                   ║
║  ─────────────────────────────────────────────────────── ║
║  Next: Phase 09 — Deployment & Launch                    ║
╚══════════════════════════════════════════════════════════╝
```

---

*Phase 08 complete → `/nexus continue` to advance to Phase 09*
