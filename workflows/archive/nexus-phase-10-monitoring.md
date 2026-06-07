---
description: "Phase 10 - Post-Launch Monitoring & Iteration. Analytics setup, feedback loops, A/B testing, iteration roadmap, and growth strategy."
---

# Phase 10 — Post-Launch Monitoring & Iteration

> **Agent Role:** Product Analyst + Growth Engineer
> **Anti-Hallucination:** STANDARD (metrics are numbers — ground in analytics data)
> **Output Schema:** `.agent/templates/10_monitoring_schema.json`
> **Required Input:** `phases.p05_prd` + `phases.p09_deployment`
> **This is the FINAL phase — completing the full product lifecycle.**

---

## ENTRY CARD

```
╔══════════════════════════════════════════════════════════╗
║  🔮 NEXUS — Phase 10: Post-Launch Monitoring & Iterate  ║
║  ─────────────────────────────────────────────────────── ║
║  Agent Role:   Product Analyst + Growth Engineer         ║
║  Input:        Phase 05 (PRD) + Phase 09 (Deployment)    ║
║  Steps:        Plan → Execute → Reflect → Validate      ║
╚══════════════════════════════════════════════════════════╝
```

---

## STEP 1: PLAN

### 1a. Relevance Check
// [mode: turbo]
Before executing: does this phase apply to this product type?
- Phase 10 (Monitoring): If product is a CLI tool → skip analytics tracking, DAU/MAU, A/B testing. Focus on error reporting and usage telemetry via stderr/stdout only.

// [mode: turbo]
1. Load carry-forward: PRD features (what success looks like), deployment (where it's running)
2. Identify core KPIs based on product type:
   - SaaS: MRR, churn, activation rate, DAU/MAU
   - Marketplace: GMV, take rate, liquidity
   - Content: engagement, retention, time on site
   - DevTools: adoption, API calls, integration count

---

## STEP 2: EXECUTE

### 2a. Analytics Setup

**Core Analytics Tool:** PostHog, Mixpanel, Plausible, or Google Analytics
- Install tracking SDK
- Configure core events to track:

| Event | Trigger | Properties |
|:---|:---|:---|
| `page_view` | Every page load | page, referrer, device |
| `signup_complete` | User finishes registration | method (email/social) |
| `login` | User logs in | method |
| `core_action` | User performs the product's key action | action_type, duration |
| `feature_used` | User engages with specific feature | feature_id, feature_name |
| `error_encountered` | User hits an error | error_type, page |
| `conversion` | Key business event | event_type, value |

### 2b. KPI Dashboard Definition

Define 5-8 core KPIs that will be tracked weekly:

| KPI | Definition | Target (30-day) | Data Source |
|:---|:---|:---|:---|
| {kpi_name} | {how it's measured} | {target number} | {analytics/database} |

**North Star Metric:** The ONE metric that best captures the value users get. (e.g., "weekly active users completing core action")

### 2c. Feedback Channels

Set up structured feedback collection:
1. **In-App Feedback:** Widget or NPS survey (Canny, Hotjar, or custom)
2. **Support Channel:** Email, Discord, or in-app chat
3. **Usage Data:** Heatmaps, session recordings (PostHog, Hotjar)
4. **User Interviews:** Template for 5 questions to ask first users

**Feedback Processing Loop:**
```
Collect → Categorize (bug/feature/ux) → Prioritize (impact × frequency) → Add to backlog
```

### 2d. A/B Testing Plan

Identify 2-3 hypotheses for first A/B tests:
1. **Hypothesis:** "Changing [X] will improve [KPI] by [Y]%"
   - **Variant A:** Current implementation
   - **Variant B:** Proposed change
   - **Success metric:** Which KPI to measure
   - **Sample size:** Minimum users needed for statistical significance
   - **Duration:** Expected test duration

### 2e. Iteration Roadmap (v1.1 → v2.0)

Based on Phase 05 SHOULD-HAVE and COULD-HAVE features:

**v1.1 (2-4 weeks post-launch):**
- Bug fixes from user feedback
- Quick wins from SHOULD-HAVE list
- Performance improvements from baselines

**v1.2 (4-8 weeks post-launch):**
- Top requested features from feedback
- A/B test winners implemented
- Remaining SHOULD-HAVE features

**v2.0 (future — scope TBD):**
- COULD-HAVE features that proved demand
- New features from market signals
- Major architectural improvements (if needed)

### 2f. Incident Response Plan

For when things go wrong post-launch:
- **P0 (Service Down):** Investigate immediately, rollback if needed, communicate to users
- **P1 (Major Feature Broken):** Fix within 24 hours, workaround communicated
- **P2 (Minor Issue):** Fix in next sprint
- **Communication Template:** Status page update format

---

### 2g. NEXUS Meta-Output — Lessons Learned
// [mode: turbo]
After completing all monitoring setup, generate a `lessons_learned.json` and save to `.agent/memory/semantic/`:

Read `decisions_log.jsonl` and produce:
{
  "project_name": "...",
  "completed_at": "ISO timestamp",
  "phases_with_retries": [list of phase numbers that hit Level 2+ error recovery],
  "phases_with_flags": [list of phase numbers with unresolved active_flags],
  "token_efficiency": { "total_actual": N, "total_estimated": N, "variance_pct": N },
  "model_quirks_observed": [list of model adapter fallbacks that were triggered],
  "carry_forward_drift": [list of fields that were set in Phase 01 but later overridden],
  "recommendations_for_next_project": [
    "Prefer lightweight mode for personal projects — saves ~6k tokens with equivalent output",
    "Phase {N} always retried — consider making the schema for that section less strict",
    ... (generate based on actual observed issues)
  ]
}

This file is read by `/nexus status` and surfaced as: "💡 {N} lessons from past projects loaded."
This file is read at Phase 01 PLAN step — if lessons exist, they are injected as additional context: "Previous project observations: {recommendations_for_next_project[0..2]}"

## STEP 3: REFLECT

- [ ] Analytics captures the core user journey (not just page views)
- [ ] KPIs are specific and measurable (not "improve engagement")
- [ ] Feedback channels are active and monitored
- [ ] Iteration roadmap is grounded in PRD priorities (not wish-listing)
- [ ] Incident response plan exists before the first incident hits
- [ ] North Star metric is defined and everyone agrees on it

---

## STEP 4: VALIDATE

// turbo
1. Verify analytics SDK is installed and firing test events
2. Verify feedback channel is accessible
3. Save to `.agent/memory/episodic/phase_outputs/10_monitoring.json`
4. Update carry-forward, log decision, update state
5. Display FINAL EXIT CARD

```
╔══════════════════════════════════════════════════════════╗
║  ✅ Phase 10 COMPLETE — Post-Launch Monitoring           ║
║  ─────────────────────────────────────────────────────── ║
║  KPIs:         {count} defined, {count} tracking        ║
║  Analytics:    {tool} installed                         ║
║  Feedback:     {channels} configured                    ║
║  Iteration:    v1.1 scope defined ({features} features) ║
║  ─────────────────────────────────────────────────────── ║
╠══════════════════════════════════════════════════════════╣
║                                                          ║
║  🎉 NEXUS PIPELINE COMPLETE                             ║
║                                                          ║
║  All 10 phases executed successfully.                    ║
║  Your product is live, monitored, and ready to iterate.  ║
║                                                          ║
║  Run `/nexus status` for the full dashboard.             ║
║  Run `/nexus export` for a complete project document.    ║
║                                                          ║
╚══════════════════════════════════════════════════════════╝
```

---

*Pipeline complete. NEXUS enters maintenance mode.*
*To start a new project: `/nexus reset` then `/nexus`*
