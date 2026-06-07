"""NEXUS Trajectory Recorder — Records phase execution trajectories for self-improvement.

Each trajectory captures:
- Phase inputs (carry-forward state at entry)
- Actions taken (tool calls, decisions, code generated)
- Outputs produced (schemas, code, reports)
- Eval scores (T1-T4 results)
- Cost and latency
- Success/failure signals

Trajectories are stored for:
1. Replay debugging ("what happened in phase 06?")
2. Parameter evolution (which params produced good outcomes?)
3. Pattern mining (what patterns correlate with high eval scores?)

Usage:
    python trajectory.py --record --phase 06 --task-id abc123
    python trajectory.py --replay --task-id abc123
    python trajectory.py --analyze --phase 06
"""

import argparse
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

BASE_DIR = Path(__file__).resolve().parent.parent
TRAJECTORY_DIR = BASE_DIR / "self-improvement" / "trajectories"
EVOLUTION_LOG = BASE_DIR / "self-improvement" / "parameter-evolution.log"
STATE_FILE = BASE_DIR / "state" / "workflow_state.json"


def load_json(path):
    if not path.exists():
        return None
    with open(path) as f:
        return json.load(f)


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        json.dump(data, f, indent=2)


def append_jsonl(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a") as f:
        f.write(json.dumps(data) + "\n")


class TrajectoryRecorder:
    """Records phase execution trajectories."""

    def __init__(self):
        self.current: Optional[dict] = None
        self.actions: list[dict] = []

    def start_phase(self, phase_num: str, task_description: str,
                    carry_forward: dict = None, config: dict = None):
        """Start recording a phase execution."""
        self.current = {
            "trajectory_id": uuid.uuid4().hex[:12],
            "phase": phase_num,
            "task": task_description,
            "started_at": datetime.now(timezone.utc).isoformat(),
            "carry_forward_snapshot": carry_forward,
            "config_snapshot": config,
            "actions": [],
            "output": None,
            "eval_scores": None,
            "cost": None,
            "status": "in_progress",
        }
        self.actions = []

    def record_action(self, action_type: str, description: str,
                      input_data: dict = None, output_data: dict = None,
                      latency_ms: float = None, tokens_used: int = None):
        """Record a single action within the phase."""
        action = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "action_type": action_type,
            "description": description,
            "input": input_data,
            "output": output_data,
            "latency_ms": latency_ms,
            "tokens_used": tokens_used,
        }
        self.actions.append(action)

    def record_tool_call(self, tool_name: str, arguments: dict,
                         result: dict = None, latency_ms: float = None):
        """Record an MCP tool call."""
        self.record_action(
            action_type="tool_call",
            description=f"MCP: {tool_name}",
            input_data={"tool": tool_name, "arguments": arguments},
            output_data=result,
            latency_ms=latency_ms,
        )

    def record_llm_call(self, model: str, prompt_preview: str,
                        response_preview: str, tokens_in: int = None,
                        tokens_out: int = None, latency_ms: float = None):
        """Record an LLM call."""
        self.record_action(
            action_type="llm_call",
            description=f"LLM: {model}",
            input_data={"model": model, "prompt": prompt_preview[:200]},
            output_data={"response": response_preview[:200]},
            latency_ms=latency_ms,
            tokens_used=tokens_out,
        )

    def record_decision(self, decision: str, rationale: str,
                        alternatives: list[str] = None, confidence: str = "MEDIUM"):
        """Record a design or implementation decision."""
        self.record_action(
            action_type="decision",
            description=decision,
            input_data={"rationale": rationale, "alternatives": alternatives or []},
            output_data={"confidence": confidence},
        )

    def complete_phase(self, output: dict, eval_scores: dict = None,
                       cost: float = None):
        """Complete the trajectory recording."""
        if not self.current:
            return
        self.current["actions"] = self.actions
        self.current["output"] = output
        self.current["eval_scores"] = eval_scores
        self.current["cost"] = cost
        self.current["status"] = "completed"
        self.current["completed_at"] = datetime.now(timezone.utc).isoformat()
        self.current["num_actions"] = len(self.actions)
        self._save()

    def fail_phase(self, error: str):
        """Mark the phase as failed."""
        if not self.current:
            return
        self.current["actions"] = self.actions
        self.current["status"] = "failed"
        self.current["error"] = error
        self.current["completed_at"] = datetime.now(timezone.utc).isoformat()
        self._save()

    def _save(self):
        """Save trajectory to disk."""
        if not self.current:
            return
        tid = self.current["trajectory_id"]
        path = TRAJECTORY_DIR / f"{tid}.json"
        save_json(path, self.current)


def get_phase_summary(phase_num: str) -> dict:
    """Get summary statistics for a phase across all trajectories."""
    trajectories = list_trajectories(phase_num)
    if not trajectories:
        return {"phase": phase_num, "count": 0}

    avg_score = {}
    total_cost = 0.0
    total_actions = 0
    success_count = 0

    for t in trajectories:
        if t.get("status") == "completed":
            success_count += 1
        scores = t.get("eval_scores", {}) or {}
        for k, v in scores.items():
            if k not in avg_score:
                avg_score[k] = []
            if v is not None:
                avg_score[k].append(v if isinstance(v, (int, float)) else 1.0 if v else 0.0)
        cost = t.get("cost", 0) or 0
        total_cost += cost
        total_actions += t.get("num_actions", 0)

    # Average scores
    avg_scores = {k: round(sum(v) / len(v), 3) for k, v in avg_score.items() if v}

    return {
        "phase": phase_num,
        "count": len(trajectories),
        "success_count": success_count,
        "success_rate": round(success_count / len(trajectories), 2),
        "avg_eval_scores": avg_scores,
        "total_cost": round(total_cost, 4),
        "avg_actions": round(total_actions / len(trajectories), 1),
    }


def list_trajectories(phase_num: str = None) -> list[dict]:
    """List all recorded trajectories, optionally filtered by phase."""
    trajectories = []
    for path in TRAJECTORY_DIR.glob("*.json"):
        if path.name == ".gitkeep":
            continue
        t = load_json(path)
        if t and (phase_num is None or t.get("phase") == phase_num):
            trajectories.append(t)
    trajectories.sort(key=lambda x: x.get("started_at", ""), reverse=True)
    return trajectories


def export_trajectories(format: str = "jsonl") -> str:
    """Export all trajectories for external analysis."""
    all_t = list_trajectories()
    if format == "jsonl":
        path = TRAJECTORY_DIR / "export.jsonl"
        with open(path, "w") as f:
            for t in all_t:
                f.write(json.dumps(t) + "\n")
        return str(path)
    else:
        path = TRAJECTORY_DIR / "export.json"
        save_json(path, all_t)
        return str(path)


# ─── Parameter Evolution Engine ───────────────────────────────────────────

class ParameterEvolution:
    """Parameter evolution through fitness-based selection.

    Each "generation" experiments with different cost profiles, model choices,
    and TTC tiers, then measures fitness via eval scores.
    """

    def __init__(self):
        self.generation = 0
        self.parameters = {}
        self.fitness = None
        self.population: list[dict] = []

    def load(self):
        """Load current state from evolution log."""
        if not EVOLUTION_LOG.exists():
            return
        with open(EVOLUTION_LOG) as f:
            lines = f.readlines()
        if lines:
            last = json.loads(lines[-1])
            self.generation = last.get("generation", 0)
            self.parameters = last.get("parameters", {})
            self.fitness = last.get("fitness")
            self.population = last.get("population", [])

    def log_generation(self):
        """Log the current generation to the evolution log."""
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "action": "generation_complete",
            "generation": self.generation,
            "parameters": self.parameters,
            "fitness": self.fitness,
            "population": self.population,
            "note": f"Generation {self.generation} complete with fitness {self.fitness}",
        }
        append_jsonl(EVOLUTION_LOG, entry)

    def suggest_mutation(self) -> dict:
        """Suggest parameter mutations for next generation.
        
        Based on current fitness, propose adjustments to:
        - Model profile (economy/balanced/premium)
        - TTC tier per phase
        - Budget allocation
        """
        if self.fitness is None:
            return {"action": "explore", "suggestion": "Run baseline with default params"}

        mutations = {}

        if self.fitness < 0.5:
            # Poor performance: upgrade models
            mutations["profile_shift"] = "premium"
            mutations["note"] = "Low fitness — upgrading to premium models"
        elif self.fitness < 0.7:
            # Moderate: balanced with adjustments
            mutations["profile_shift"] = "balanced"
            mutations["ttc_boost"] = True
            mutations["note"] = "Moderate fitness — boosting TTC tiers"
        else:
            # Good: optimize cost
            mutations["profile_shift"] = "economy"
            mutations["cost_target"] = "reduce"
            mutations["note"] = "Good fitness — optimizing for cost"

        return {
            "action": "mutate",
            "generation": self.generation + 1,
            "mutations": mutations,
        }

    def compute_fitness(self, eval_scores: dict, cost: float) -> float:
        """Compute fitness from eval scores and cost.
        
        Fitness = (T1_pass * 0.2 + T2_score * 0.4 + T4_pass * 0.4) - cost_penalty
        Higher is better.
        """
        t1 = 1.0 if eval_scores.get("t1_schema_pass") else 0.0
        t2 = eval_scores.get("t2_judge_score", 0.0) or 0.0
        t4 = 1.0 if eval_scores.get("t4_empirical_pass") else 0.0
        # Handle None T4
        if eval_scores.get("t4_empirical_pass") is None:
            t4 = 0.5  # Neutral for non-implementation phases

        quality = t1 * 0.2 + t2 * 0.4 + t4 * 0.4
        cost_penalty = min(cost * 10, 0.3)  # Max 0.3 penalty for high cost

        return round(quality - cost_penalty, 4)

    def record_outcome(self, phase_num: str, eval_scores: dict, cost: float):
        """Record an outcome for the current generation."""
        if not hasattr(self, '_phase_scores'):
            self._phase_scores = {}
        self._phase_scores[phase_num] = {"eval": eval_scores, "cost": cost}

    def advance_generation(self):
        """Advance to the next generation."""
        # Compute aggregate fitness across all recorded phases
        if hasattr(self, '_phase_scores') and self._phase_scores:
            total_fitness = 0.0
            total_cost = 0.0
            for pn, data in self._phase_scores.items():
                f = self.compute_fitness(data["eval"], data["cost"])
                total_fitness += f
                total_cost += data["cost"]
            self.fitness = round(total_fitness / len(self._phase_scores), 4)

        self.generation += 1
        self.population.append({
            "generation": self.generation,
            "fitness": self.fitness,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
        self.log_generation()
        return self.suggest_mutation()


def analyze_trajectories() -> dict:
    """Analyze all trajectories for patterns and insights."""
    all_t = list_trajectories()
    if not all_t:
        return {"error": "No trajectories found"}

    analysis = {
        "total_trajectories": len(all_t),
        "by_phase": {},
        "success_rate": 0,
        "avg_eval_scores": {},
        "total_cost": 0.0,
        "common_patterns": [],
    }

    success_count = 0
    for t in all_t:
        phase = t.get("phase", "unknown")
        if phase not in analysis["by_phase"]:
            analysis["by_phase"][phase] = {"count": 0, "success": 0}
        analysis["by_phase"][phase]["count"] += 1
        if t.get("status") == "completed":
            analysis["by_phase"][phase]["success"] += 1
            success_count += 1

        scores = t.get("eval_scores", {}) or {}
        for k, v in scores.items():
            if k not in analysis["avg_eval_scores"]:
                analysis["avg_eval_scores"][k] = []
            if isinstance(v, (int, float)):
                analysis["avg_eval_scores"][k].append(v)
            elif isinstance(v, bool):
                analysis["avg_eval_scores"][k].append(1.0 if v else 0.0)

        cost = t.get("cost", 0) or 0
        analysis["total_cost"] += cost

    analysis["success_rate"] = round(success_count / len(all_t), 2)
    analysis["avg_eval_scores"] = {
        k: round(sum(v) / len(v), 3) for k, v in analysis["avg_eval_scores"].items() if v
    }
    analysis["total_cost"] = round(analysis["total_cost"], 4)

    return analysis


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="NEXUS Self-Improvement Engine")
    parser.add_argument("--record", action="store_true", help="Start recording a trajectory")
    parser.add_argument("--phase", help="Phase number")
    parser.add_argument("--task", help="Task description")
    parser.add_argument("--analyze", action="store_true", help="Analyze trajectories")
    parser.add_argument("--summary", help="Get phase summary (phase number)")
    parser.add_argument("--export", action="store_true", help="Export all trajectories")
    parser.add_argument("--evolution", action="store_true", help="Show evolution status")
    parser.add_argument("--mutate", action="store_true", help="Suggest next evolution")

    args = parser.parse_args()

    if args.analyze:
        result = analyze_trajectories()
        print(json.dumps(result, indent=2))
        sys.exit(0)

    if args.summary:
        result = get_phase_summary(args.summary)
        print(json.dumps(result, indent=2))
        sys.exit(0)

    if args.export:
        path = export_trajectories()
        print(f"Exported to {path}")
        sys.exit(0)

    if args.evolution:
        evo = ParameterEvolution()
        evo.load()
        status = {
            "generation": evo.generation,
            "parameters": evo.parameters,
            "fitness": evo.fitness,
            "population_size": len(evo.population),
        }
        if evo.fitness is not None:
            mutation = evo.suggest_mutation()
            status["suggested_mutation"] = mutation
        print(json.dumps(status, indent=2))
        sys.exit(0)

    if args.mutate:
        evo = ParameterEvolution()
        evo.load()
        suggestion = evo.suggest_mutation()
        print(json.dumps(suggestion, indent=2))
        sys.exit(0)

    print("No action specified. Use --analyze, --summary, --evolution, or --mutate")
