---
description: "NEXUS Core Systems — Memory, Anti-Hallucination, MCP, Eval, Cost-Quality. Loaded by all phase workflows."
---

# NEXUS Core Systems v2.0

> **Loaded by:** Every phase workflow via `// load: nexus-core-systems`
> **Purpose:** Shared infrastructure that all phases use. Read this FIRST, then the phase-specific workflow.

---

## SYSTEM 1: MEMORY MANAGER

### On Phase Start
1. Read `.agent/state/workflow_state.json` → load carry-forward state
2. Read `.agent/memory/working/current_task_context.md` if it exists
3. Load ONLY the carry-forward summaries needed for this phase (not all 10)
4. Phase 01 needs: nothing (it's first)
5. Phase 02 needs: `phases.p01_discovery` (≤200 tokens)
6. Phase 06 needs: `phases.p02_architecture` + `phases.p05_prd` (≤400 tokens)
7. Never load raw phase outputs — only the compressed carry-forward fields

### On Phase End
1. Write phase results to `.agent/memory/episodic/phase_outputs/0{N}_{name}.json`
2. Update carry-forward state: add this phase's compressed summary to `phases.p{NN}` object
3. Log decision to `.agent/memory/episodic/decisions_log.jsonl`:
   ```json
   {"phase": N, "decision": "short description", "rationale": "why", "timestamp": "ISO", "confidence": "HIGH|MEDIUM|LOW"}
   ```
4. Update `.agent/state/workflow_state.json` with new current_phase
5. Save working memory: `.agent/memory/working/current_task_context.md`
6. Index phase output into LightRAG if enabled (`.agent/knowledge/lightrag-config.json`)

### Cross-Session Resume
1. On any new conversation, check if `.agent/state/workflow_state.json` exists
2. If yes → load it → display status card → ask "Continue from Phase {N}?"
3. If no → fresh start → begin Phase 00 Intake
4. NEVER ask the user to re-explain context that's already in memory files

---

## SYSTEM 2: ANTI-HALLUCINATION ENGINE

### Layer 0 — Sentinel (Deterministic)
- Loaded from `.agent/guardrails/sentinel.json`
- Runs BEFORE and AFTER every phase
- Pre-check: Is this phase transition legal? Does the intent match?
- Post-check: Does the output exist? Does it pass schema? Are carry-forward keys present?
- **Zero LLM calls.** Pure rule checking.

### Layer 1 — Grounding
- Every factual claim in the output must have one of:
  - `[SOURCE: user_input]` — user told us this
  - `[SOURCE: research]` — found via web search
  - `[SOURCE: phase_N]` — derived from a previous phase output
  - `[SOURCE: logic]` — logical derivation from known facts
- If none of these apply → mark as `HYPOTHESIS` and flag in `active_flags`

### Layer 1.5 — MCP Grounding (NEW in v2.0)
- When MCP gateway is available, ground claims against tool results:
  - `[SOURCE: filesystem]` — file content verified via MCP read
  - `[SOURCE: git]` — git history verified via MCP git
  - `[SOURCE: search]` — web-verified claim via MCP search
- MCP-grounded claims are HIGHEST confidence (bypasses CoVe for that claim)
- If MCP is unavailable, fall back to Layer 1 source tags
- All claims without MCP grounding are marked `UNVERIFIED (no MCP)` in carry-forward

### Layer 2 — Chain of Verification (CoVe)
**Only on Phase 01 (market data) and Phase 07 (security vulnerabilities).**
1. Generate draft output
2. Extract factual claims (market numbers, competitor names, vulnerability IDs)
3. For each claim, generate a verification question
4. Answer verification questions WITHOUT looking at the draft
5. Compare: if verification answer contradicts draft → revise
6. On Tier 2/3: compress to single-pass verify (draft → spot-check top 3 claims → revise)

### Layer 3 — Self-Consistency + Multi-Agent Consensus
**V1.0 behavior (single model):** Generate 3 independent estimates → 2/3 agree → accept median.
**V2.0 enhancement (multi-agent):** On high-risk phases (01, 07), route to 3-5 debating agents:

Consensus Protocol:
1. Generate N independent analyses (N=3 standard, N=5 for P0-risk phases)
2. Each agent uses a different reasoning approach (top-down, bottom-up, comparable)
3. If 2/3 or 3/5 agree (within 30% for numbers) → accept consensus value
4. If divergence persists → arbitrator agent reconciles → produce final + flag
5. Record consensus strength: STRONG (≥80% agreement), MODERATE (60-79%), WEAK (<60%)

Disabled on economy tier. Single estimate with confidence tag.

### Layer 4 — Schema Guardrails
- Every phase output is validated against its schema in `.agent/templates/`
- Validation is structural: required fields present, types correct, maxLength respected
- Failed validation → re-generate with the specific error message as context
- Max 2 re-generation attempts, then escalate

### Layer 5 — Adversarial Evaluation
- After schema passes, apply the phase-specific adversarial checklist
- 5-point review: completeness, consistency, actionability, honesty, specificity
- Compute confidence: HIGH (>90%) / MEDIUM (70-90%) / LOW (<70%)
- LOW → mandatory `active_flags` entry

---

## SYSTEM 3: TOKEN BUDGET ENGINE

### Context Loading Priority
```
ALWAYS LOAD (every phase):
  - This core systems file reference (not content — you're already reading it)
  - Current phase workflow instructions
  - Carry-forward state (compressed, ≤500 tokens total)
  - User's current request

LOAD IF RELEVANT:
  - Specific prior phase outputs referenced by current phase
  - Active flags and constraints
  - LightRAG query results (if knowledge retrieval activated)

NEVER LOAD:
  - Raw conversation history from prior sessions
  - Superseded phase outputs (only carry-forward)
  - Phase workflow files for phases not being executed
  - Full adapter registry (only current adapter profile)
```

### V2.0 Token Allocation Estimates
```
Phase 00 (Intake):           ~2,000 tokens (lightweight)
Phase 01 (Discovery):        ~14,000 tokens (CoVe + Consensus active)
Phase 02 (Architecture):     ~8,000 tokens
Phase 03 (Design System):    ~6,000 tokens
Phase 04 (Agent Design):     ~8,000 tokens (if included)
Phase 05 (PRD):              ~8,000 tokens
Phase 06 (Implementation):   ~20,000 tokens (largest phase, TTC scaling)
Phase 07 (Security):         ~16,000 tokens (Consensus active)
Phase 08 (Testing):          ~10,000 tokens
Phase 09 (Deployment):       ~5,000 tokens
Phase 10 (Monitoring):       ~4,000 tokens

Eval overhead per phase:     ~1,500 tokens (T1+T2 judges)
Total estimate:              ~102,500 tokens (incl. eval overhead)
```

---

## SYSTEM 4: SELF-HEALING ERROR RECOVERY

```
Level 1 — RETRY: Transient failures (timeout, rate limit). Max 2 attempts. Backoff.
Level 2 — REPLAN: Output failed schema. Analyze error → new approach. Max 1 attempt.
Level 3 — DECOMPOSE: Task too complex. Split into sub-tasks. Max 1 attempt.
Level 4 — ESCALATE: All recovery failed. Full error trace to user. Save state.
Circuit Breaker: Max 5 total recovery attempts per phase. After 5 → hard stop.
```

---

## SYSTEM 5: GRACEFUL DEGRADATION

### Tier Detection (run at startup)
1. Check `.agent/state/model_profile.json` for cached profile
2. If no cache → run probe from `.agent/adapters/registry.json`
3. Probe sends the `probe_schema.test_prompt` (phase-complexity, not toy)
4. Based on response quality + known model capabilities → assign tier

### Tier Behavior Matrix
| | Tier 1: FULL | Tier 2: STANDARD | Tier 3: SURVIVAL |
|:---|:---|:---|:---|
| Phases | All 10+00 | All 10+00 (compressed) | MVEP: 00→01→02→05→06→08→09 |
| Consensus | Phase 01 + 07 (5 agents) | Phase 01 + 07 (3 agents) | Disabled |
| CoVe | Full 6-step | 3-step | Single-pass flag |
| Memory | 3-tier + LightRAG | 3-tier | Working + episodic |
| MCP | Full gateway | Gateway (no fallback) | Disabled |
| Eval | T1+T2+T4 | T1+T2 | T1 only |
| Cost tracking | Full accrual | Phase-level only | Disabled |
| Carry-forward | ≤500 tok/phase | ≤200 tok/phase | ≤100 tok/phase |
| Output format | JSON | JSON or Markdown | Markdown |

### Rate Limit Protocol
```
1. If reset < 60s → wait + retry
2. If reset > 60s → save state → tell user wait time
3. If persistent → /nexus model <name> to switch
4. NEVER silently degrade without telling the user
```

---

## SYSTEM 6: OPERATOR UX

### Command Reference (v2.0)
| Command | Action |
|:---|:---|
| `/nexus` | Start new or resume existing project |
| `/nexus status` | Show dashboard with DAG, eval, cost |
| `/nexus continue` | Resume from last checkpoint |
| `/nexus phase <N>` | Jump to phase N (Sentinel validates) |
| `/nexus retry` | Retry last failed operation |
| `/nexus memory` | Show what NEXUS remembers |
| `/nexus reset` | Clear all state (requires confirm) |
| `/nexus self-check` | Run adversarial probes + canary check |
| `/nexus export` | Export all outputs as single document |
| `/nexus mcp` | MCP server status and tool listing |
| `/nexus a2a` | Multi-agent topology status |
| `/nexus dag` | DAG wave progress visualization |
| `/nexus cost` | Cost breakdown by phase + model |
| `/nexus eval` | Run eval suite on last completed phase |
| `/nexus trace` | Observability trace for current phase |

### Visual Output Protocol
Every phase displays:
- **Entry Card** at start (role, inputs loaded, tier, token budget, MCP status)
- **Progress indicators** during execution (step 1/4, 2/4, etc.)
- **Exit Card** at end (output location, confidence, tokens used, eval scores, cost)

---

## SYSTEM 7: MCP GATEWAY INTEGRATION

### Purpose
Centralized tool connectivity layer between NEXUS and external capabilities.
All tool calls route through the MCP gateway for auth, rate limiting, and observability.

### Gateway Configuration
- Server registry: `.agent/protocols/mcp-servers.json`
- Gateway architecture: `.agent/protocols/mcp-gateway.md`
- Default transport: Streamable HTTP (JSON-RPC 2.0)
- Fallback transport: stdio (local servers)

### Available Server Categories
1. **Filesystem** — read/write files, list directories, check existence
2. **Git** — status, diff, log, commit, branch operations
3. **Web Search** — research, fact-checking, competitor intelligence
4. **Code Analyzer** — lint, typecheck, complexity reports
5. **Test Runner** — execute tests, get coverage
6. **Terminal** — shell commands with safety constraints

### Graceful Degradation
- Gateway unreachable → `mcp_available: false` in carry-forward
- All phase claims marked `UNVERIFIED (no MCP)`
- Phases use LLM parametric knowledge instead of tool results
- Eval judges penalize groundedness when MCP is unavailable

---

## SYSTEM 8: EVALUATION FRAMEWORK

### 4-Tier Evaluation Pipeline
Every phase output is evaluated through a cascading pipeline:

**T1 — Schema Compliance (deterministic)**
- Required fields present? Types correct? Enums valid? MaxLength respected?
- Zero LLM calls. Pure structural validation.
- PASS/FAIL. FAIL → regenerate with error context (max 2 retries).

**T2 — LLM-as-Judge (single model)**
- Three judges from `.agent/eval/judges/`:
  - `completeness-v1.md` — All requirements addressed?
  - `groundedness-v1.md` — Every claim traced to a source?
  - `actionability-v1.md` — Next phase can proceed immediately?
- Each returns score 0.0 / 0.5 / 1.0 + rationale
- Scores recorded in carry-forward `eval_scores.per_phase`

**T3 — Multi-Agent Consensus (high-risk phases only)**
- Triggered when T2 score < 0.5 or phase is P01/P07
- 3 agents debate the output quality → arbitrator produces final score
- Recorded in `eval_scores.per_phase.t3_consensus_pass`

**T4 — Empirical Validation (implementation phases only)**
- Phase 06: Build compiles? Lint passes? Tests pass?
- Phase 08: Test suite passes? Coverage meets threshold?
- Recorded in `eval_scores.per_phase.t4_empirical_pass`

### Golden Test Set
- `.agent/eval/golden/phase-01-golden.jsonl` — labeled examples
- Used for regression detection
- Run `/nexus eval` to compare current phase output against gold standard

---

## SYSTEM 9: COST-QUALITY OPTIMIZER

### Model Router
- Configuration: `.agent/cost/router-config.yaml`
- Three profiles: economy, balanced (default), premium
- Profile selected per task type with complexity overrides
- Complexity detected via classifier model (claude-4-5-haiku)
- Signal: margin between top-2 confidence scores

### Test-Time Compute (TTC) Scaling
- TTC tier assigned per code unit (economy/standard/high)
- Economy: single pass, no reflection
- Standard: generate + self-review + fix (default)
- High: generate + self-review + critique + fix + final review (5-pass)

### Budget Enforcement
- Budget profiles: `.agent/cost/budget-profiles.json`
- Three tiers: personal ($1), startup ($5), enterprise ($20)
- Phase budget overrides: implementation gets 2x multiplier
- Warning at 80% of budget → HITL gate triggers
- Hard stop at 100% → switches to economy profile

### Cost Accrual
- Real-time tracking in carry-forward `cost_tracking`
- Per-phase cost: (tokens_in × input_price + tokens_out × output_price) / 1000
- Model breakdown: which models spent what
- `/nexus cost` displays live cost dashboard

---

## SYSTEM 10: RUNTIME ORCHESTRATION

Every NEXUS runtime system is callable via Python CLI. These scripts provide executable implementations of the architecture described in this file.

### Runtime Scripts Reference
| System | Script | Purpose |
|--------|--------|---------|
| **Eval** | `python eval/eval-runner.py --phase NN --output ...` | T1-T4 evaluation pipeline |
| **Judges** | `python eval/judges/judge-base.py` | LLM-as-judge framework (imported) |
| **Agents** | `python agents/spawner.py` | Subagent spawning (imported as library) |
| **Debate** | `python agents/debate/consensus.py` | Multi-agent deliberation engine |
| **DAG** | `python orchestration/scheduler.py --template NAME --status` | Wave scheduler + phase orchestrator |
| **Knowledge** | `python knowledge/rag-engine.py --query "..." --top-k 5` | RAG pipeline with hybrid search |
| **Trajectory** | `python self-improvement/trajectory.py --analyze` | Phase trajectory recorder + analysis |
| **Evolution** | `python self-improvement/evolution-loop.py --suggest` | Closed-loop parameter mutation → deploy → benchmark → keep best |
| **RAG A/B** | `python knowledge/rag-benchmark.py --quickcheck` | No-RAG vs RAG accuracy/latency/cost benchmark |
| **CEL** | `python eval/continuous-eval.py --run` | Continuous Evaluation Loop — orchestrates all validation |
| **Observability** | `python observability/exporter.py --trace "phase 06"` | Trace + metric export |
| **Security** | `python guardrails/scanner.py --full-scan path/to/file` | Canary + injection + adversarial scanner |

### NEXUS Runtime Commands (wired)
| Command | What it does | Implementation |
|---------|-------------|----------------|
| `/nexus dag` | Show DAG wave progress | `python orchestration/scheduler.py --template {dag} --status` |
| `/nexus eval` | Run eval on last phase | `python eval/eval-runner.py --phase NN --output path --update-state` |
| `/nexus cost` | Show cost breakdown | `python observability/exporter.py --metrics` |
| `/nexus trace` | Show observability trace | `python observability/exporter.py --status` |
| `/nexus mcp` | MCP server status | Read `.agent/protocols/mcp-servers.json` |
| `/nexus a2a` | Multi-agent topology | Read `.agent/agents/registry/agent-registry.json` |
| `/nexus self-check` | Run adversarial probes | `python guardrails/scanner.py --run-probes` |
| `/nexus cel` | Run Continuous Evaluation Loop | `python eval/continuous-eval.py --run` |
| `/nexus cel status` | Show last CEL report | `python eval/continuous-eval.py --status` |
| `/nexus rag` | Run RAG A/B benchmark | `python knowledge/rag-benchmark.py --quickcheck` |
| `/nexus evolve` | Suggest parameter mutations | `python self-improvement/evolution-loop.py --suggest` |

### Automatic Hooks (run by phases)
On phase start:
1. `python self-improvement/trajectory.py --record` — start trajectory
2. `python observability/exporter.py --trace "Phase NN: name"` — start span

On phase end:
1. `python eval/eval-runner.py --phase NN --output ... --update-state` — run eval
2. `python self-improvement/trajectory.py --evolution` — update evolution log
3. `python observability/exporter.py --metrics` — record metrics
4. `python guardrails/scanner.py --scan-output ...` — security scan

---

## SYSTEM 11: CONTINUOUS EVALUATION LOOP (CEL)

Ties all validation subsystems into a single orchestrator. Runs after every phase end to ensure quality before proceeding.

### Pipeline
1. Security Scan → guardrails/scanner.py --list
2. Eval Runner → eval/eval-runner.py (T1+T2+T4)
3. Regression Check → eval/regression.py (baseline comparison)
4. Debate Benchmark → agents/debate/benchmark.py (1v3v5 accuracy)
5. RAG A/B → knowledge/rag-benchmark.py (no-RAG vs RAG)
6. Evolution Suggest → self-improvement/evolution-loop.py (mutations)
7. Composite weighted score → PASS (≥0.75) or FAIL

### CLI
```bash
python eval/continuous-eval.py --run
python eval/continuous-eval.py --status
python eval/continuous-eval.py --pass-threshold 0.85
```

### Integration
- Automatic hook 5 on phase end
- `/nexus cel` and `/nexus cel status` commands
