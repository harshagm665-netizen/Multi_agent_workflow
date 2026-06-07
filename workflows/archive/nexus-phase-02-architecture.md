---
description: "Phase 02 - System Architecture & Technical Design. Technology selection, system design, scalability planning, data modeling."
---

# Phase 02 — System Architecture & Technical Design

> **Agent Role:** Principal Systems Architect
> **Anti-Hallucination:** HIGH (CoVe on tech claims, Schema validation)
> **Output Schema:** `.agent/templates/02_architecture_schema.json`
> **Carry-Forward Budget:** ≤200 tokens into `phases.p02_architecture`
> **Required Input:** `phases.p01_discovery` must be complete

---

## ENTRY CARD

```
╔══════════════════════════════════════════════════════════╗
║  🔮 NEXUS — Phase 02: System Architecture               ║
║  ─────────────────────────────────────────────────────── ║
║  Agent Role:   Principal Systems Architect               ║
║  Input:        Phase 01 Discovery (loaded)               ║
║  Anti-Halluc:  HIGH (CoVe on tech claims)                ║
║  Steps:        Plan → Execute → Reflect → Validate      ║
╚══════════════════════════════════════════════════════════╝
```

---

## STEP 1: PLAN

### 1a. Load Dependencies
// turbo
1. Load carry-forward `phases.p01_discovery` from workflow state
2. Extract: `product_type`, `domain`, `target_user`, `core_problem`, `one_liner`
3. Check `active_constraints` for any tech stack mandates from the user
4. If user provided tech preferences during Discovery → honor them

### 1b. Architecture Planning (internal, do NOT show)
1. What type of system does this product need? (real-time, CRUD, data-intensive, content-driven)
2. What scale does Phase 01's SOM imply? (10 users, 1K, 10K, 100K+ DAU)
3. What are the non-negotiable technical requirements? (offline support, real-time, multi-tenant)
4. What constraints exist? (budget, team size, timeline from Phase 01)
5. Should this be a monolith, modular monolith, microservices, or serverless?

---

## STEP 2: EXECUTE

### 2a. Technology Stack Selection

For EACH technology choice, provide:
- **Choice:** What you picked
- **Why:** 2-3 sentence justification tied to Phase 01 requirements
- **Alternative considered:** What you rejected and why
- **Risk:** What could go wrong with this choice

Categories:
| Layer | Decision Required |
|:---|:---|
| **Frontend Framework** | React/Next.js, Vue/Nuxt, Svelte/SvelteKit, Vanilla, etc. |
| **Styling** | Vanilla CSS, Tailwind, CSS Modules, Styled Components, etc. |
| **Backend Runtime** | Node.js, Python/FastAPI, Go, Rust, Deno, etc. |
| **API Style** | REST, GraphQL, gRPC, tRPC, WebSocket, etc. |
| **Database** | PostgreSQL, MySQL, MongoDB, SQLite, Supabase, Firebase, etc. |
| **Auth** | Supabase Auth, Auth0, Clerk, Firebase Auth, custom JWT, etc. |
| **Hosting/Deployment** | Vercel, Netlify, AWS, GCP, Railway, Fly.io, self-hosted, etc. |
| **State Management** | React Context, Zustand, Redux, Jotai, Pinia, etc. (if SPA) |

**Decision Rule:** Prefer boring, proven technology unless the product type DEMANDS something exotic. Justify exotic choices.

### 2b. Architecture Pattern

Select and justify:
- **Monolith:** Simple, fast to ship. Best for <10K DAU, small team.
- **Modular Monolith:** Organized monolith with clear module boundaries. Best for scaling later.
- **Microservices:** Only if you have 3+ teams or genuinely independent scaling needs.
- **Serverless:** Event-driven, pay-per-use. Best for variable load, simple CRUD.
- **Hybrid:** Common. E.g., monolith backend + serverless edge functions.

Include a high-level architecture diagram in ASCII:
```
[Client] → [CDN/Edge] → [API Gateway] → [App Server] → [Database]
                                      ↗ [Auth Service]
                                      ↗ [Storage/CDN]
```

### 2c. Data Model

Design the core data entities:
- List each entity (User, Product, Order, etc.)
- Define key fields (name, type, constraints)
- Map relationships (1:1, 1:N, N:M)
- Identify indexes needed for query performance
- Note: This is a LOGICAL model, not physical DDL (that comes in Phase 06)

### 2d. API Design

- List core API endpoints or GraphQL queries/mutations
- Group by resource/feature
- Include HTTP method, path, request/response shape
- Note auth requirements per endpoint (public, authenticated, admin)

### 2e. Scalability Plan

- **Year 1 target:** Based on Phase 01 SOM
- **Bottleneck prediction:** What will break first at 10x scale?
- **Scaling strategy:** Horizontal (add servers), vertical (bigger server), or architectural (caching, CDN, read replicas)
- **Cost estimate:** Rough monthly hosting cost at launch and at 10x

### 2f. Third-Party Services

List any external services needed:
- Payment processing (Stripe, Razorpay)
- Email/notifications (Resend, SendGrid, OneSignal)
- Analytics (PostHog, Mixpanel, Plausible)
- Error tracking (Sentry, LogRocket)
- AI/ML APIs (if applicable)

---

## STEP 3: REFLECT

### Grounding Check
- [ ] Every tech choice is justified against Phase 01 requirements (not personal preference)
- [ ] No technology is chosen that the user explicitly excluded
- [ ] Architecture pattern matches the scale target from Phase 01 SOM
- [ ] Data model covers all entities implied by the product concept
- [ ] API design covers the core user flows (not just CRUD)
- [ ] Scalability plan is realistic, not aspirational

### Common Failure Modes
- [ ] Over-engineering: Don't pick microservices for a 2-person team building an MVP
- [ ] Under-engineering: Don't pick SQLite for a multi-tenant SaaS
- [ ] Framework worship: Don't pick tech because it's trendy; pick it because it fits
- [ ] Missing auth: EVERY app needs auth. Don't defer it.
- [ ] Ignoring the domain: FinTech needs audit logs. HealthTech needs HIPAA. Don't skip.

---

## STEP 4: VALIDATE

### 4a. Schema Validation
// turbo
1. Validate output against `.agent/templates/02_architecture_schema.json`
2. If fails → re-generate failing section (max 2 retries)

### 4b. Save Outputs
// turbo
1. Save full output to `.agent/memory/episodic/phase_outputs/02_architecture.json`
2. Update carry-forward `phases.p02_architecture`:
   ```json
   {
     "stack": { "frontend": "...", "backend": "...", "database": "...", "hosting": "..." },
     "architecture_pattern": "...",
     "data_model_summary": "Core entities: User, ...; Relations: ...",
     "api_style": "REST|GraphQL|...",
     "scale_target": "..."
   }
   ```
3. Log decision to `decisions_log.jsonl`
4. Update `workflow_state.json`: `current_phase: {number: 2, status: "complete"}`

### 4c. Exit Card + Human-Readable Summary

Display architecture summary with:
- Stack overview table
- ASCII architecture diagram
- Entity list with relationships
- Key tradeoffs made

```
╔══════════════════════════════════════════════════════════╗
║  ✅ Phase 02 COMPLETE — System Architecture              ║
║  ─────────────────────────────────────────────────────── ║
║  Stack:        {frontend} + {backend} + {database}      ║
║  Pattern:      {architecture_pattern}                    ║
║  API:          {api_style}                               ║
║  Scale Target: {scale_target}                            ║
║  ─────────────────────────────────────────────────────── ║
║  Next: Phase 03 — Design System & UX Engineering         ║
║  Say "continue" or "/nexus phase 3" to proceed           ║
╚══════════════════════════════════════════════════════════╝
```

---

*Phase 02 complete → `/nexus continue` to advance to Phase 03*
