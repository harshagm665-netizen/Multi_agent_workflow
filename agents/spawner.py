"""NEXUS Subagent Spawner — Multi-agent process spawning and lifecycle management.

This is the runtime engine that actually spawns subagents for:
- Multi-agent debate/consensus (T3 eval)
- Supervisor/Worker topology (orchestration)
- Wave dispatch (parallel phase execution)
- Hierarchical decomposition (large projects)

Each subagent is a separate LLM call with its own system prompt, context, and role.

Usage:
    from spawner import spawn_agents, AgentConfig, Topology
    
    agents = spawn_agents(
        task="Design auth system",
        topology=Topology.DEBATE,
        num_agents=3,
        context={"phase": "07", "risk_level": "high"},
    )
    results = await agents.run()
"""

import json
import uuid
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Optional

BASE_DIR = Path(__file__).resolve().parent.parent
REGISTRY_DIR = BASE_DIR / "agents" / "registry"


class Topology(Enum):
    SEQUENTIAL = "sequential"
    SUPERVISOR = "supervisor"
    DEBATE = "debate"
    WAVE = "wave"
    HIERARCHICAL = "hierarchical"


class AgentRole(Enum):
    OPTIMIST = "optimist"
    PESSIMIST = "pessimist"
    TECHNICAL = "technical"
    SECURITY = "security"
    MARKET = "market"
    SUPERVISOR = "supervisor"
    WORKER = "worker"
    ARBITRATOR = "arbitrator"
    CRITIC = "critic"


ROLE_PROMPTS = {
    AgentRole.OPTIMIST: (
        "You are an optimistic reviewer. Identify strengths, validate assumptions, "
        "and highlight what works well. Look for positive signals and opportunities."
    ),
    AgentRole.PESSIMIST: (
        "You are a pessimistic reviewer. Identify flaws, risks, and invalid assumptions. "
        "Focus on what could go wrong and why the approach might fail."
    ),
    AgentRole.TECHNICAL: (
        "You are a technical reviewer. Identify implementation gaps, edge cases, "
        "performance issues, and architectural concerns. Be specific about code-level problems."
    ),
    AgentRole.SECURITY: (
        "You are a security reviewer. Identify vulnerabilities, threat vectors, "
        "compliance issues, and security anti-patterns. Reference CWE/CVE where applicable."
    ),
    AgentRole.MARKET: (
        "You are a market reviewer. Identify business model gaps, competitive blind spots, "
        "go-to-market risks, and differentiation weaknesses."
    ),
    AgentRole.SUPERVISOR: (
        "You are a supervisor agent. You coordinate worker agents, aggregate their outputs, "
        "resolve conflicts, and produce the final consolidated result. Maintain the big picture."
    ),
    AgentRole.ARBITRATOR: (
        "You are an arbitrator. Multiple agents have provided differing analyses. "
        "Review all perspectives, identify points of agreement and disagreement, "
        "and produce a reconciled consensus output."
    ),
    AgentRole.CRITIC: (
        "You are a critic. Review the proposed solution critically. "
        "Identify logical gaps, unsupported claims, and areas needing improvement. "
        "Provide specific, actionable feedback."
    ),
}


class AgentConfig:
    """Configuration for a single subagent."""

    def __init__(self, role: AgentRole, name: str = None,
                 model: str = None, temperature: float = 0.7):
        self.role = role
        self.name = name or f"agent-{role.value}-{uuid.uuid4().hex[:6]}"
        self.model = model
        self.temperature = temperature
        self.system_prompt = ROLE_PROMPTS.get(role, "")
        self.id = uuid.uuid4().hex[:12]

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "role": self.role.value,
            "model": self.model,
            "temperature": self.temperature,
        }


class AgentTask:
    """A task assigned to a subagent."""

    def __init__(self, agent: AgentConfig, instruction: str,
                 context: dict = None, parent_task: str = None):
        self.agent = agent
        self.instruction = instruction
        self.context = context or {}
        self.parent_task = parent_task
        self.task_id = uuid.uuid4().hex[:12]
        self.status = "pending"
        self.result = None
        self.created_at = datetime.now(timezone.utc).isoformat()

    def to_prompt(self) -> str:
        """Format the complete prompt for this agent task."""
        context_str = json.dumps(self.context, indent=2) if self.context else "{}"
        return f"""## System Role
{self.agent.system_prompt}

## Task ID: {self.task_id}
{self.instruction}

## Context
```json
{context_str}
```

## Output Requirements
Provide your analysis in JSON format with these fields:
- "analysis": Your detailed analysis
- "confidence": "HIGH" | "MEDIUM" | "LOW"
- "key_findings": List of 3-5 key points
- "recommendations": Specific recommendations
"""

    def to_dict(self) -> dict:
        return {
            "task_id": self.task_id,
            "agent": self.agent.to_dict(),
            "instruction": self.instruction,
            "status": self.status,
            "result": self.result,
            "created_at": self.created_at,
        }


class AgentRun:
    """Collection of agents spawned for a single task."""

    def __init__(self, task_description: str, topology: Topology,
                 agents: list[AgentConfig], task_context: dict = None):
        self.run_id = uuid.uuid4().hex[:12]
        self.task_description = task_description
        self.topology = topology
        self.agents = agents
        self.task_context = task_context or {}
        self.tasks: list[AgentTask] = []
        self.results: list[dict] = []
        self.consensus: Optional[dict] = None
        self.created_at = datetime.now(timezone.utc).isoformat()

    def assign_task(self, agent: AgentConfig, instruction: str,
                    context: dict = None) -> AgentTask:
        task = AgentTask(agent, instruction, context or self.task_context)
        self.tasks.append(task)
        return task

    def record_result(self, task_id: str, result: dict):
        """Record a subagent's result."""
        for task in self.tasks:
            if task.task_id == task_id:
                task.status = "completed"
                task.result = result
                break

    def compute_consensus(self) -> dict:
        """Compute consensus from completed agent results."""
        completed = [t for t in self.tasks if t.status == "completed" and t.result]
        if len(completed) < 2:
            return {"consensus": None, "strength": "INSUFFICIENT"}

        confidence_scores = []
        key_findings = []

        for task in completed:
            r = task.result
            if not r:
                continue
            confidence_scores.append(r.get("confidence", "MEDIUM"))
            findings = r.get("key_findings", [])
            key_findings.extend(findings)

        # Count agreement level
        high_count = confidence_scores.count("HIGH")
        total = len(confidence_scores)
        agreement_ratio = high_count / total if total > 0 else 0

        if agreement_ratio >= 0.8:
            strength = "STRONG"
        elif agreement_ratio >= 0.6:
            strength = "MODERATE"
        else:
            strength = "WEAK"

        self.consensus = {
            "num_agents": len(completed),
            "agreement_ratio": agreement_ratio,
            "strength": strength,
            "top_findings": list(set(key_findings))[:5],
            "confidence_distribution": {
                "HIGH": confidence_scores.count("HIGH"),
                "MEDIUM": confidence_scores.count("MEDIUM"),
                "LOW": confidence_scores.count("LOW"),
            },
        }
        return self.consensus

    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "task": self.task_description,
            "topology": self.topology.value,
            "agents": [a.to_dict() for a in self.agents],
            "tasks": [t.to_dict() for t in self.tasks],
            "consensus": self.consensus,
            "created_at": self.created_at,
        }


def spawn_agents(task: str, topology: Topology, num_agents: int = 3,
                 context: dict = None, roles: list[AgentRole] = None) -> AgentRun:
    """Create a multi-agent run with role-assigned agents."""
    if roles is None:
        role_map = {
            Topology.DEBATE: [
                AgentRole.OPTIMIST, AgentRole.PESSIMIST, AgentRole.TECHNICAL,
                AgentRole.SECURITY, AgentRole.MARKET,
            ],
            Topology.SUPERVISOR: [AgentRole.SUPERVISOR] + [AgentRole.WORKER] * (num_agents - 1),
            Topology.SEQUENTIAL: [AgentRole.TECHNICAL],
            Topology.WAVE: [AgentRole.WORKER] * num_agents,
            Topology.HIERARCHICAL: [AgentRole.SUPERVISOR, AgentRole.ARBITRATOR] + [AgentRole.WORKER] * (num_agents - 2),
        }
        roles = role_map.get(topology, [AgentRole.TECHNICAL] * num_agents)

    agents = [AgentConfig(role=role, name=f"{role.value}-{i}") for i, role in enumerate(roles[:num_agents])]
    run = AgentRun(task, topology, agents, context)

    for agent in agents:
        run.assign_task(agent, task)

    return run


def save_run(run: AgentRun):
    """Save agent run to registry for traceability."""
    registry_path = REGISTRY_DIR / f"{run.run_id}.json"
    registry_path.parent.mkdir(parents=True, exist_ok=True)
    with open(registry_path, "w") as f:
        json.dump(run.to_dict(), f, indent=2)
    return str(registry_path)
