---
description: "Phase 09 - Deployment & Launch. CI/CD setup, environment configuration, deployment automation, monitoring setup, and launch checklist."
---

# Phase 09 — Deployment & Launch

> **Agent Role:** DevOps Engineer + Release Manager
> **Anti-Hallucination:** STANDARD (deployment either works or fails)
> **Output Schema:** `.agent/templates/09_deployment_schema.json`
> **Required Input:** `phases.p06_implementation` + `phases.p08_testing`
> **Sentinel Invariant:** Phase 08 MUST be complete before Phase 09

---

## ENTRY CARD

```
╔══════════════════════════════════════════════════════════╗
║  🔮 NEXUS — Phase 09: Deployment & Launch               ║
║  ─────────────────────────────────────────────────────── ║
║  Agent Role:   DevOps Engineer + Release Manager         ║
║  Input:        Phase 06 (Code) + Phase 08 (Tests)        ║
║  Steps:        Plan → Execute → Reflect → Validate      ║
╚══════════════════════════════════════════════════════════╝
```

---

## STEP 1: PLAN

// turbo
1. Load carry-forward: hosting platform (Phase 02), build status (Phase 06), test results (Phase 08)
2. Check: Are there P0 bugs from Phase 08? If yes → block deployment, flag to user
3. Check: Are there P0 security vulnerabilities from Phase 07? If yes → block deployment
4. Determine deployment strategy based on hosting from Phase 02

---

## STEP 2: EXECUTE

### 2a. Environment Configuration

**Environment Variables:**
- List all env vars needed (API keys, database URLs, secrets)
- For each: name, description, source (where to get it), is_secret flag
- Create `.env.example` with all vars (secrets as placeholders)
- **NEVER commit actual secrets to code**

**Environment Tiers:**
| Environment | Purpose | URL Pattern |
|:---|:---|:---|
| Development | Local development | localhost:3000 |
| Staging | Pre-production testing | staging.{domain} |
| Production | Live users | {domain} |

### 2b. CI/CD Pipeline

Based on the hosting platform, set up automated deployment:

**GitHub Actions (most common):**
```yaml
# On push to main:
1. Install dependencies
2. Run linter
3. Run tests
4. Build production bundle
5. Deploy to hosting platform
```

**Pipeline Requirements:**
- Tests must pass before deploy
- Build must succeed before deploy
- Failed pipeline = deployment blocked
- Notifications on failure (email, Slack, or Discord)

### 2c. Deployment Execution

Based on Phase 02 hosting choice:
- **Vercel:** Connect GitHub repo, configure build settings, set env vars
- **Netlify:** Similar to Vercel, configure redirects for SPA
- **Supabase:** Database already connected via MCP, deploy edge functions
- **Railway/Fly.io:** Configure via CLI or dashboard
- **AWS/GCP:** Terraform/CDK config, or serverless framework
- **Docker:** Create Dockerfile, docker-compose.yml, deploy to container registry

Verify:
- [ ] Build succeeds in CI
- [ ] Deployment completes without errors
- [ ] Application is accessible at production URL
- [ ] All environment variables are correctly set
- [ ] Database migrations have run successfully

### 2d. Rollback Verification Protocol
// [mode: turbo]
After CI/CD pipeline is configured:

1. Document the rollback procedure in `rollback_plan.md`:
   - Trigger condition: What metrics/errors trigger a rollback?
   - Rollback command: Exact command(s) to execute (e.g., `vercel rollback {deployment_id}`)
   - Verification command: How to confirm rollback succeeded
   - Time target: Rollback must complete in <5 minutes for P0 incidents

2. If FILESYSTEM_AVAILABLE:
   - Add a GitHub Actions job `rollback-test` that deploys to staging, then immediately runs the rollback command
   - This job runs in the CI pipeline before production deploy
   - If rollback-test fails → block production deploy

3. If CHAT_ONLY:
   - Output the rollback test procedure as a manual checklist
   - Set active_flag: `{ "severity": "P1", "message": "Rollback untested — execute manual rollback test checklist before going live" }`

4. Update schema: `"rollback_tested"` must be `true` to clear the P1 flag. In chat-only mode, set to `null` (unverifiable) not `false`.

### 2e. Monitoring Setup

Set up observability from day one:
- **Error Tracking:** Sentry, LogRocket, or Bugsnag
- **Uptime Monitoring:** UptimeRobot, Better Stack, or Vercel analytics
- **Application Metrics:** Request rate, error rate, latency (p50/p95/p99)
- **Alerts:** PagerDuty/Slack/Email for P0 incidents

### 2f. Domain & SSL
- Configure custom domain (if applicable)
- Verify SSL/TLS certificate (HTTPS mandatory)
- Set up DNS records (A, CNAME, or nameservers)
- Verify: `curl -I https://{domain}` returns 200 with valid cert

### 2g. Rollback Plan
- Document how to rollback to previous version
- Test rollback procedure at least once
- Define rollback triggers: error rate > X%, latency > Xms, user reports

### 2h. Launch Checklist

Pre-launch verification:
- [ ] All P0 bugs fixed (Phase 08)
- [ ] All P0 security vulnerabilities fixed (Phase 07)
- [ ] Production build succeeds
- [ ] Tests pass on production build
- [ ] Environment variables set in production
- [ ] Database migrations complete
- [ ] SSL certificate valid
- [ ] Error tracking active
- [ ] Monitoring and alerts configured
- [ ] Rollback procedure tested
- [ ] Privacy policy / Terms of Service published (if B2C)
- [ ] Analytics tracking code installed

---

## STEP 3: REFLECT

- [ ] Deployment is automated (not manual SSH + copy)
- [ ] No secrets in code repository
- [ ] Monitoring is active before launch (not "add later")
- [ ] Rollback plan exists and has been tested
- [ ] Launch checklist has zero unchecked critical items
- [ ] DNS and SSL are properly configured

---

## STEP 4: VALIDATE

// turbo
1. Verify production URL returns 200
2. Run smoke test on production (critical user flow works)
3. Verify error tracking captures a test error
4. Save to `.agent/memory/episodic/phase_outputs/09_deployment.json`
5. Update carry-forward, log decision, update state

```
╔══════════════════════════════════════════════════════════╗
║  ✅ Phase 09 COMPLETE — Deployment & Launch              ║
║  ─────────────────────────────────────────────────────── ║
║  Platform:     {hosting_platform}                       ║
║  URL:          {production_url}                         ║
║  CI/CD:        {configured|manual}                      ║
║  Monitoring:   {active|pending}                         ║
║  SSL:          ✅ Valid                                   ║
║  Rollback:     ✅ Tested                                 ║
║  ─────────────────────────────────────────────────────── ║
║  Next: Phase 10 — Post-Launch Monitoring & Iteration     ║
╚══════════════════════════════════════════════════════════╝
```

---

*Phase 09 complete → `/nexus continue` to advance to Phase 10*
