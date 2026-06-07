"""NEXUS Debate/Consensus Engine — Multi-agent deliberation and consensus formation.

This engine orchestrates structured debates between multiple agent perspectives:
1. Spawn N agents with different roles/perspectives
2. Each agent produces independent analysis
3. Agents review each other's analyses (optional debate round)
4. Arbitrator agent reconciles divergences
5. Final consensus with confidence strength

Usage:
    from debate.consensus import DebateEngine, DebateConfig
    
    engine = DebateEngine(
        config=DebateConfig(
            topic="Architecture review for payment system",
            num_agents=5,
            debate_rounds=2,
            include_arbitrator=True,
        )
    )
    result = engine.run()
"""

import json
import uuid
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Optional

BASE_DIR = Path(__file__).resolve().parent.parent.parent
DEBATE_LOG_DIR = BASE_DIR / "agents" / "debate" / "logs"


class DebatePhase(Enum):
    INDEPENDENT_ANALYSIS = "independent_analysis"
    CROSS_REVIEW = "cross_review"
    REBUTTAL = "rebuttal"
    ARBITRATION = "arbitration"
    CONSENSUS = "consensus"


PERSPECTIVE_PROMPTS = {
    "optimist": {
        "role": "Optimistic Reviewer",
        "instruction": (
            "Identify strengths, validate assumptions, and highlight what works well. "
            "Look for positive signals, opportunities, and reasons this approach will succeed. "
            "Be specific about what is correct and why."
        ),
    },
    "pessimist": {
        "role": "Pessimistic Reviewer",
        "instruction": (
            "Identify flaws, risks, and invalid assumptions. Focus on what could go wrong "
            "and why the approach might fail. Be specific about failure modes and edge cases."
        ),
    },
    "technical": {
        "role": "Technical Reviewer",
        "instruction": (
            "Analyze from a pure engineering perspective. Identify implementation gaps, "
            "performance bottlenecks, scalability concerns, and architectural issues. "
            "Reference specific technologies, patterns, and trade-offs."
        ),
    },
    "security": {
        "role": "Security Reviewer",
        "instruction": (
            "Analyze from a security perspective. Identify vulnerabilities, attack vectors, "
            "compliance issues, and security anti-patterns. Reference OWASP Top 10, CWE, "
            "or relevant standards where applicable."
        ),
    },
    "market": {
        "role": "Market Reviewer",
        "instruction": (
            "Analyze from a business/market perspective. Identify competitive blind spots, "
            "go-to-market risks, differentiation weaknesses, and business model concerns."
        ),
    },
    "arbitrator": {
        "role": "Arbitrator",
        "instruction": (
            "Review all agent perspectives. Identify points of genuine agreement, "
            "genuine disagreement, and areas where agents talked past each other. "
            "Produce a reconciled consensus that acknowledges remaining uncertainty."
        ),
    },
}


class DebateConfig:
    """Configuration for a debate run."""

    def __init__(self, topic: str, context: dict = None,
                 num_agents: int = 3, perspectives: list[str] = None,
                 debate_rounds: int = 1, include_arbitrator: bool = True):
        self.topic = topic
        self.context = context or {}
        self.num_agents = num_agents
        self.perspectives = perspectives or ["optimist", "pessimist", "technical"]
        self.debate_rounds = debate_rounds
        self.include_arbitrator = include_arbitrator

        if len(self.perspectives) < num_agents:
            extra = ["technical"] * (num_agents - len(self.perspectives))
            self.perspectives.extend(extra)
        self.perspectives = self.perspectives[:num_agents]


class DebateRound:
    """A single round of debate."""

    def __init__(self, phase: DebatePhase, agents: list[dict]):
        self.phase = phase
        self.agents = agents
        self.responses: dict[str, str] = {}  # agent_name -> response
        self.completed_at: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "phase": self.phase.value,
            "agents": self.agents,
            "responses": self.responses,
            "completed_at": self.completed_at,
        }


class DebateResult:
    """The complete outcome of a debate."""

    def __init__(self, config: DebateConfig):
        self.config = config
        self.rounds: list[DebateRound] = []
        self.final_consensus: Optional[dict] = None
        self.debate_id = uuid.uuid4().hex[:12]
        self.created_at = datetime.now(timezone.utc).isoformat()

    def add_round(self, round_: DebateRound):
        self.rounds.append(round_)

    def compute_consensus(self) -> dict:
        """Compute final consensus from all debate rounds."""
        if not self.rounds:
            return {"consensus": None, "strength": "INSUFFICIENT"}

        final_round = self.rounds[-1]
        all_analyses = list(final_round.responses.values())
        num_agents = len(all_analyses)

        # Extract confidence signals from responses (proxy: response length)
        response_lengths = [len(r) for r in all_analyses]
        avg_length = sum(response_lengths) / max(len(response_lengths), 1)
        variance = sum((l - avg_length) ** 2 for l in response_lengths) / max(len(response_lengths), 1)

        # Low variance + high avg length = stronger consensus
        length_signal = min(avg_length / 2000, 1.0)  # normalize to 0-1
        variance_penalty = min(variance / 500000, 0.5)
        strength_score = length_signal - variance_penalty

        if strength_score >= 0.7:
            strength = "STRONG"
        elif strength_score >= 0.4:
            strength = "MODERATE"
        else:
            strength = "WEAK"

        self.final_consensus = {
            "num_agents": num_agents,
            "num_rounds": len(self.rounds),
            "strength": strength,
            "strength_score": round(strength_score, 3),
            "agreement_proxy": round(1.0 - variance_penalty, 3),
            "key_insights": self._extract_insights(final_round),
        }
        return self.final_consensus

    def _extract_insights(self, round_: DebateRound) -> list[str]:
        """Extract key insights from agent responses."""
        insights = []
        for name, response in round_.responses.items():
            sentences = response.split(".")
            key_points = [s.strip() for s in sentences if len(s.strip()) > 40][:3]
            insights.extend([f"[{name}] {p}" for p in key_points])
        return insights[:10]

    def to_dict(self) -> dict:
        return {
            "debate_id": self.debate_id,
            "topic": self.config.topic,
            "num_agents": self.config.num_agents,
            "perspectives": self.config.perspectives,
            "debate_rounds": self.config.debate_rounds,
            "rounds": [r.to_dict() for r in self.rounds],
            "final_consensus": self.final_consensus,
            "created_at": self.created_at,
        }


class DebateEngine:
    """Orchestrates multi-agent debates."""

    def __init__(self, config: DebateConfig):
        self.config = config
        self.result = DebateResult(config)

    def prepare_agents(self) -> list[dict]:
        """Prepare agent configurations for each perspective."""
        agents = []
        for i, perspective in enumerate(self.config.perspectives):
            info = PERSPECTIVE_PROMPTS.get(perspective, PERSPECTIVE_PROMPTS["technical"])
            agents.append({
                "id": f"agent-{i}",
                "name": f"{info['role']}-{i}",
                "perspective": perspective,
                "role": info["role"],
                "instruction": info["instruction"],
                "temperature": 0.5 + (i * 0.1),  # Slightly varied temperatures
            })
        if self.config.include_arbitrator:
            arb_info = PERSPECTIVE_PROMPTS["arbitrator"]
            agents.append({
                "id": "arbitrator",
                "name": "Arbitrator",
                "perspective": "arbitrator",
                "role": arb_info["role"],
                "instruction": arb_info["instruction"],
                "temperature": 0.3,
            })
        return agents

    def format_round_prompt(self, agents: list[dict],
                            round_num: int, phase: DebatePhase,
                            previous_rounds: list[DebateRound] = None) -> str:
        """Format the prompt for a debate round."""
        agents_str = "\n".join(
            f"  - {a['name']} ({a['perspective']}): {a['instruction']}"
            for a in agents
        )

        history_str = ""
        if previous_rounds:
            for i, r in enumerate(previous_rounds):
                history_str += f"\n### Round {i + 1}: {r.phase.value}\n"
                for name, resp in r.responses.items():
                    history_str += f"\n**{name}**:\n{resp[:300]}...\n"

        return f"""# Multi-Agent Debate: {self.config.topic}

## Debate Configuration
- Agents: {len(agents)}
- Round: {round_num + 1}/{self.config.debate_rounds + 1}
- Phase: {phase.value}
- Perspectives: {', '.join(self.config.perspectives)}

## Agents
{agents_str}

## Context
```json
{json.dumps(self.config.context, indent=2)}
```
{history_str}
## Instructions
Each agent must respond from their assigned perspective.
Output format: AGENT_NAME: {{"analysis": "...", "confidence": "HIGH|MEDIUM|LOW", "key_findings": [...]}}
"""

    def record_agent_response(self, round_: DebateRound, agent_name: str, response: str):
        """Record a single agent's response in a debate round."""
        round_.responses[agent_name] = response

    def compute_round_completion(self, round_: DebateRound) -> bool:
        """Check if all agents have responded in this round."""
        agent_names = {a["name"] for a in round_.agents}
        responded = set(round_.responses.keys())
        return agent_names.issubset(responded)

    def run(self) -> DebateResult:
        """Execute the full debate protocol."""
        agents = self.prepare_agents()

        # Round 0: Independent analysis
        independent_agents = [a for a in agents if a["perspective"] != "arbitrator"]
        round0 = DebateRound(DebatePhase.INDEPENDENT_ANALYSIS, independent_agents)
        prompt = self.format_round_prompt(independent_agents, 0, DebatePhase.INDEPENDENT_ANALYSIS)

        # The actual LLM calls happen externally - this prepares the prompts
        # and provides the framework for recording+processing results
        round0._prompt = prompt
        self.result.add_round(round0)

        # Round 1..N: Cross-review + rebuttal
        for round_num in range(self.config.debate_rounds):
            prev_round = self.result.rounds[-1]
            review_agents = independent_agents  # Same agents review each other
            round_n = DebateRound(DebatePhase.CROSS_REVIEW, review_agents)
            prompt = self.format_round_prompt(
                review_agents, round_num + 1, DebatePhase.CROSS_REVIEW,
                previous_rounds=self.result.rounds
            )
            round_n._prompt = prompt
            self.result.add_round(round_n)

        # Final: Arbitration
        if self.config.include_arbitrator:
            arb = [a for a in agents if a["perspective"] == "arbitrator"]
            if arb:
                final_round = DebateRound(DebatePhase.ARBITRATION, arb)
                prompt = self.format_round_prompt(
                    arb, self.config.debate_rounds, DebatePhase.ARBITRATION,
                    previous_rounds=self.result.rounds
                )
                final_round._prompt = prompt
                self.result.add_round(final_round)

        # Compute consensus
        self.result.compute_consensus()
        return self.result

    def save(self):
        """Save debate result to disk."""
        path = DEBATE_LOG_DIR / f"{self.result.debate_id}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w") as f:
            json.dump(self.result.to_dict(), f, indent=2)
        return str(path)
