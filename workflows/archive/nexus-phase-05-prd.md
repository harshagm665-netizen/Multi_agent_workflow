---
description: "Phase 05 - Product Requirements Document. User stories, acceptance criteria, feature prioritization (MoSCoW), milestones, and sprint structure."
---

# Phase 05 — Product Requirements Document (PRD)

> **Agent Role:** Senior Product Manager (Stripe/Linear-caliber)
> **Anti-Hallucination:** STANDARD (Schema + traceability check)
> **Output Schema:** `.agent/templates/05_prd_schema.json`
> **Required Input:** All prior phases (01-04)
> **Additional Output:** `PRD_v1.md` saved to project root (human-readable)

---

## ENTRY CARD

```
╔══════════════════════════════════════════════════════════╗
║  🔮 NEXUS — Phase 05: Product Requirements Document     ║
║  ─────────────────────────────────────────────────────── ║
║  Agent Role:   Senior Product Manager                    ║
║  Input:        Phases 01-04 (all loaded)                 ║
║  Steps:        Plan → Execute → Reflect → Validate      ║
╚══════════════════════════════════════════════════════════╝
```

---

## STEP 1: PLAN

// turbo
1. Load carry-forward from all phases 01-04
2. Extract: product concept, target user, architecture decisions, component list, agent capabilities
3. Map the core user journey: What does the user do from first visit to achieving their goal?
4. Identify feature areas that map to the user journey steps

---

## STEP 2: EXECUTE

### 2a. Product Overview
- **Product Name:** From Phase 01
- **Vision Statement:** One paragraph describing the product's north star
- **Target User:** Beachhead customer from Phase 01
- **Core User Journey:** Step-by-step from landing to value delivered

### 2b. Feature List (MoSCoW Prioritization)

For each feature:
- **ID:** F-{NNN} (unique, sequential)
- **Name:** Short descriptive name
- **Description:** 1-2 sentences
- **Priority:** MUST / SHOULD / COULD / WON'T (for v1)
- **User Story:** "As a [user], I want to [action], so that [outcome]"
- **Acceptance Criteria:** Testable list (Given/When/Then or checklist)
- **Complexity:** S / M / L / XL (t-shirt sizing)
- **Dependencies:** Other feature IDs this depends on
- **Phase 01 Traceability:** Which problem/differentiator does this address?

**Minimum Requirements:**
- At least 5 MUST-HAVE features
- At least 3 SHOULD-HAVE features
- Every MUST-HAVE has ≥3 acceptance criteria
- Every feature traces back to Phase 01 (problem, differentiator, or user need)

### 2c. Non-Functional Requirements
- **Performance:** Page load < X seconds, API response < X ms
- **Security:** Auth method, data encryption, compliance (from Phase 01 domain)
- **Scalability:** Target from Phase 02
- **Accessibility:** WCAG level from Phase 03
- **Browser/Device Support:** List supported platforms

### 2d. Information Architecture
- **Sitemap:** List all pages/screens with hierarchy
- **Navigation Structure:** Primary nav items, secondary nav, mobile nav
- **User Flows:** For top 3 critical paths (signup, core action, key conversion)

### 2e. Milestones & Sprint Structure

Define milestones:
- **M1 — Foundation:** Project setup, auth, database, basic layout
- **M2 — Core Features:** MUST-HAVE features implemented
- **M3 — Enhancement:** SHOULD-HAVE features, polish, testing
- **M4 — Launch:** Deployment, monitoring, launch checklist

For each milestone:
- Features included (by ID)
- Estimated effort (in sprints, where 1 sprint = 1 week)
- Dependencies
- Definition of done

### 2f. Out of Scope (v1)
- Explicitly list what is NOT included in v1
- For each out-of-scope item, note if it's planned for v2 or a deliberate exclusion

---

## STEP 3: REFLECT

// [mode: turbo]
- [ ] Run traceability audit: any MUST/SHOULD feature where both `addresses_problem` and `addresses_differentiator` are false is automatically demoted to COULD. Log the demotion to decisions_log.

- [ ] Every MUST-HAVE feature traces to a Phase 01 problem/differentiator
- [ ] Acceptance criteria are testable (can write automated tests against them)
- [ ] No feature is marked MUST that isn't truly blocking for launch
- [ ] User flows cover the critical path from landing to core value
- [ ] Milestones are achievable (not 50 features in M1)
- [ ] Out-of-scope is explicit (prevents scope creep)

---

## STEP 4: VALIDATE

// turbo
1. Validate against schema
2. Save to `.agent/memory/episodic/phase_outputs/05_prd.json`
3. **Additionally:** Generate `PRD_v1.md` in project root (human-readable markdown)
4. Update carry-forward, log decision, update state
5. Display Exit Card with feature count summary

```
╔══════════════════════════════════════════════════════════╗
║  ✅ Phase 05 COMPLETE — Product Requirements Document    ║
║  ─────────────────────────────────────────────────────── ║
║  Features:     {must} MUST + {should} SHOULD + {could} COULD ║
║  Milestones:   {count} defined                          ║
║  Sprints:      ~{estimate} estimated                    ║
║  Output:       PRD_v1.md saved to project root          ║
║  ─────────────────────────────────────────────────────── ║
║  Next: Phase 06 — Implementation & Code Generation       ║
╚══════════════════════════════════════════════════════════╝
```

---

*Phase 05 complete → `/nexus continue` to advance to Phase 06*
