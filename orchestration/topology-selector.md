# Topology Selector
Selects multi-agent orchestration pattern based on task type and constraints.
## Decision Rules
### 1-2 clearly defined roles (e.g., "build a REST API")
→ SEQUENTIAL PIPELINE
Low coordination overhead. Each step produces input for next.
### 3+ distinct domains (e.g., "full-stack web app with mobile")
→ SUPERVISOR/WORKER
Heterogeneous work needs routing to specialists. 1 supervisor + N workers.
### High uncertainty or risk (e.g., "design auth system")
→ DEBATE/CONSENSUS
Multiple perspectives reduce blind spots. 3-5 debating agents + 1 arbitrator.
### Many independent sub-tasks (e.g., "migrate 20 microservices")
→ WAVE DISPATCH (SPOQ)
Maximum parallelism. Tasks decomposed into dependency waves.
### Large projects (>$5 budget or >5 day duration)
→ HIERARCHICAL
Supervisor context window can't hold entire plan.
Top-level supervisor → domain supervisors → workers.
## Selection Algorithm
1. Count distinct domains in carry-forward (frontend, backend, mobile, AI, infra)
2. If domains >= 3 → Supervisor/Worker
3. If risk_flag is set → Debate/Consensus for that phase
4. If task_decomposability > 0.7 → Wave Dispatch
5. Otherwise → Sequential Pipeline
6. If budget > $5 OR estimated_duration > 5 days → add hierarchical layer
