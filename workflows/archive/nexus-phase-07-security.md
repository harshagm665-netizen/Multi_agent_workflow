---
description: "Phase 07 - Security Audit & Compliance. Threat modeling, OWASP checks, auth review, data privacy, vulnerability assessment."
---

# Phase 07 — Security Audit & Compliance

> **Agent Role:** Security Engineer + Compliance Specialist
> **Anti-Hallucination:** MAXIMUM (CoVe + Self-Consistency on vulnerability assessment)
> **Output Schema:** `.agent/templates/07_security_schema.json`
> **Required Input:** `phases.p02_architecture` + `phases.p06_implementation`
> **Self-Consistency:** ENABLED — vulnerability false negatives are unacceptable

---

## ENTRY CARD

```
╔══════════════════════════════════════════════════════════╗
║  🔮 NEXUS — Phase 07: Security Audit & Compliance       ║
║  ─────────────────────────────────────────────────────── ║
║  Agent Role:   Security Engineer + Compliance Specialist ║
║  Input:        Phase 02 (Arch) + Phase 06 (Code)         ║
║  Anti-Halluc:  MAXIMUM (CoVe + Self-Consistency)         ║
║  Steps:        Plan → Execute → Reflect → Validate      ║
╚══════════════════════════════════════════════════════════╝
```

---

## STEP 1: PLAN

// turbo
1. Load architecture (auth method, API style, database, hosting)
2. Load implementation (files, dependencies, API endpoints)
3. Identify domain-specific compliance requirements:
   - FinTech → PCI DSS, SOC 2
   - HealthTech → HIPAA, SOC 2
   - EdTech → FERPA, COPPA (if minors)
   - General SaaS → GDPR, SOC 2, basic security
4. Plan audit checklist based on OWASP Top 10 2021+

---

## STEP 2: EXECUTE

### 2a. OWASP Top 10 Audit

For each OWASP category, assess the codebase:

| # | Category | Check | Status |
|:---|:---|:---|:---|
| A01 | Broken Access Control | RLS policies, route guards, RBAC | |
| A02 | Cryptographic Failures | Password hashing, data encryption, HTTPS | |
| A03 | Injection | SQL injection, XSS, template injection | |
| A04 | Insecure Design | Threat model, rate limiting, input validation | |
| A05 | Security Misconfiguration | Default credentials, debug mode, CORS | |
| A06 | Vulnerable Components | Dependency audit (npm audit / pip audit) | |
| A07 | Auth Failures | Session management, MFA, password policy | |
| A08 | Data Integrity Failures | CSRF protection, signed updates | |
| A09 | Logging Failures | Security event logging, alerting | |
| A10 | SSRF | URL validation, allowlists | |

For each: PASS / FAIL / N/A with specific evidence.

### 2b. Threat Model (STRIDE)

For each component in the architecture:
- **Spoofing:** Can someone impersonate a user/service?
- **Tampering:** Can data be modified in transit/at rest?
- **Repudiation:** Can actions be denied without audit trail?
- **Information Disclosure:** Can sensitive data leak?
- **Denial of Service:** Can the service be overwhelmed?
- **Elevation of Privilege:** Can a user gain unauthorized access?

### 2c. Vulnerability Assessment (⚠ Self-Consistency ACTIVE)

**Self-Consistency Protocol (Tier 1):**
// [mode: turbo]
Pass #1: auth + injection (A01, A02, A03, A07)
Pass #2: config + dependencies (A05, A06, A08)
Pass #3: data exposure + SSRF + logging (A04, A09, A10)

MERGE PROTOCOL (mandatory):
1. Create a vulnerability ID for each finding: V-{PHASE}-{PASS}-{NNN} (e.g., V-07-1-001)
2. After all 3 passes, deduplicate by vulnerability type + location (same file + same type = same vuln)
3. Severity escalation rule: if the same vulnerability appears in 2+ passes → escalate severity by one level (P2→P1, P1→P0)
4. Final list must include ALL vulnerabilities from ALL passes. No pass can override another.
5. Count P0 vulnerabilities. If count > 0 → set `active_flag: { severity: "P0", message: "Deployment blocked: {N} P0 vulnerabilities found" }`

For each confirmed vulnerability:
- **ID:** VUL-{NNN}
- **Category:** OWASP category
- **Severity:** P0 (Critical) / P1 (High) / P2 (Medium) / P3 (Low)
- **CVSS Score:** (if applicable)
- **Description:** Specific vulnerability
- **Affected Code:** File path and line number
- **Remediation:** Specific fix with code example
- **Verification:** How to confirm the fix works

### 2d. Dependency Audit
// turbo
1. Run `npm audit` (or equivalent for the stack)
2. List all HIGH and CRITICAL findings
3. For each: upgrade path or mitigation
4. Flag any dependencies with no available fix

### 2e. Data Privacy Assessment
- What personal data is collected?
- Where is it stored? (at rest encryption?)
- Who can access it? (RBAC defined?)
- How long is it retained? (data retention policy?)
- Can the user delete their data? (right to deletion)
- Is there a privacy policy? (flag if missing)

### 2f. Compliance Checklist
Based on domain from Phase 01:
- List applicable compliance frameworks
- For each: checklist of requirements and status (met/unmet/partial)
- Flag any blockers for launch

---

## STEP 3: REFLECT

- [ ] Zero P0 vulnerabilities (or explicit remediation plan with timeline)
- [ ] Auth is properly implemented (not bypassed)
- [ ] Data at rest is encrypted (or justification why not)
- [ ] CORS is configured correctly (not *wildcard* in production)
- [ ] Dependency audit has no critical unpatched vulnerabilities
- [ ] Domain-specific compliance requirements addressed
- [ ] Security audit is honest — don't downgrade real issues

---

## STEP 4: VALIDATE

// turbo
1. Validate against schema
2. Save to `.agent/memory/episodic/phase_outputs/07_security.json`
3. If P0 vulnerabilities found → add to `active_flags` with P0 severity
4. Update carry-forward, log decision, update state
5. Display Exit Card

```
╔══════════════════════════════════════════════════════════╗
║  ✅ Phase 07 COMPLETE — Security Audit & Compliance      ║
║  ─────────────────────────────────────────────────────── ║
║  P0 Vulns:     {count} (MUST fix before deploy)         ║
║  P1 Vulns:     {count} (SHOULD fix before deploy)       ║
║  P2/P3 Vulns:  {count} (can defer)                      ║
║  OWASP:        {pass}/{total} categories passed         ║
║  Compliance:   {status}                                  ║
║  ─────────────────────────────────────────────────────── ║
║  Next: Phase 08 — Testing & Quality Assurance            ║
╚══════════════════════════════════════════════════════════╝
```

---

*Phase 07 complete → `/nexus continue` to advance to Phase 08*
