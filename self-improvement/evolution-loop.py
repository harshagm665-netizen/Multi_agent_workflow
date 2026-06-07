"""NEXUS Evolution Loop — mutate → deploy → benchmark → keep best.

Closed-loop parameter optimization:
1. Suggest mutations from current generation
2. Deploy mutated parameters
3. Run benchmark suite
4. Compare fitness against previous generation
5. Keep best parameters (elitism)
6. Advance generation

Usage:
    python evolution-loop.py --run --benchmark "eval result file"
    python evolution-loop.py --status
    python evolution-loop.py --history
    python evolution-loop.py --force-advance
"""

import argparse
import json
import random
import sys
import uuid
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

BASE_DIR = Path(__file__).resolve().parent.parent
EVOLUTION_LOG = BASE_DIR / "self-improvement" / "parameter-evolution.log"
BENCHMARK_DIR = BASE_DIR / "self-improvement" / "benchmarks"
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


# ─── Parameter Space ──────────────────────────────────────────────────────

BASE_PARAMETERS = {
    "default_profile": "balanced",
    "plan_model": "claude-4-5-sonnet",
    "execute_model": "claude-4-5-sonnet",
    "reflect_model": "claude-4-5-haiku",
    "ttc_tier": "standard",
    "consensus_agents": 3,
    "debate_rounds": 1,
    "eval_judges_enabled": True,
    "trajectory_recording": True,
    "cost_tracking": True,
}

PARAMETER_MUTATIONS = {
    "default_profile": {
        "type": "categorical",
        "values": ["economy", "balanced", "premium"],
    },
    "plan_model": {
        "type": "categorical",
        "values": ["claude-4-5-haiku", "claude-4-5-sonnet", "claude-4-opus"],
    },
    "execute_model": {
        "type": "categorical",
        "values": ["gpt-5-mini", "claude-4-5-haiku", "claude-4-5-sonnet"],
    },
    "reflect_model": {
        "type": "categorical",
        "values": ["claude-4-5-haiku", "claude-4-5-sonnet"],
    },
    "ttc_tier": {
        "type": "categorical",
        "values": ["economy", "standard", "high"],
    },
    "consensus_agents": {
        "type": "int",
        "min": 1,
        "max": 7,
        "step": 2,
    },
    "debate_rounds": {
        "type": "int",
        "min": 0,
        "max": 3,
        "step": 1,
    },
}


class Individual:
    """A single set of parameters with fitness score."""

    def __init__(self, params: dict, fitness: float = None,
                 generation: int = 0, parent_id: str = None):
        self.id = uuid.uuid4().hex[:12]
        self.params = params
        self.fitness = fitness
        self.generation = generation
        self.parent_id = parent_id
        self.created_at = datetime.now(timezone.utc).isoformat()
        self.benchmark_results: list[dict] = []

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "params": self.params,
            "fitness": self.fitness,
            "generation": self.generation,
            "parent_id": self.parent_id,
            "created_at": self.created_at,
            "num_benchmarks": len(self.benchmark_results),
        }


class EvolutionLoop:
    """Closed-loop parameter evolution with elitism."""

    def __init__(self):
        self.generation = 0
        self.population: list[Individual] = []
        self.best_individual: Optional[Individual] = None
        self.history: list[dict] = []
        self._load()

    def _load(self):
        """Load state from evolution log."""
        if not EVOLUTION_LOG.exists():
            return
        with open(EVOLUTION_LOG) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    entry = json.loads(line)
                    self.history.append(entry)
                    if entry.get("action") == "generation_complete":
                        self.generation = entry.get("generation", 0)
                        params = entry.get("parameters", {})
                        fitness = entry.get("fitness")
                        if params:
                            ind = Individual(params, fitness, self.generation)
                            self.population.append(ind)
                            if self.best_individual is None or (fitness and fitness > (self.best_individual.fitness or 0)):
                                self.best_individual = ind
                except json.JSONDecodeError:
                    continue

    def save_state(self):
        """Save current state to evolution log."""
        entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "action": "generation_complete",
            "generation": self.generation,
            "parameters": self.best_individual.params if self.best_individual else BASE_PARAMETERS,
            "fitness": self.best_individual.fitness if self.best_individual else None,
            "population_size": len(self.population),
            "note": f"Generation {self.generation}",
        }
        append_jsonl(EVOLUTION_LOG, entry)

    def compute_fitness(self, eval_scores: dict, cost: float,
                        latency_ms: float = None) -> float:
        """Compute fitness from eval scores and cost.
        
        Formula:
        fitness = (quality * 0.6) - (cost_penalty * 0.3) + (speed_bonus * 0.1)
        
        quality = T1*0.2 + T2*0.4 + T4*0.4
        cost_penalty = min(cost * 5, 0.5)  # Max 0.5 penalty
        speed_bonus = 1.0 - min(latency_ms / 60000, 1.0) if latency_ms else 0.5
        """
        t1 = 1.0 if eval_scores.get("t1_schema_pass") else 0.0
        t2 = eval_scores.get("t2_judge_score", 0.0) or 0.0
        t4_raw = eval_scores.get("t4_empirical_pass")
        if t4_raw is None:
            t4 = 0.5  # Neutral for non-implementation phases
        elif t4_raw is True:
            t4 = 1.0
        else:
            t4 = 0.0

        quality = t1 * 0.2 + t2 * 0.4 + t4 * 0.4
        cost_penalty = min(cost * 5, 0.5)
        speed_bonus = 1.0 - min((latency_ms or 30000) / 60000, 1.0)

        return round(quality * 0.6 - cost_penalty * 0.3 + speed_bonus * 0.1, 4)

    def mutate(self, parent_params: dict, mutation_rate: float = 0.3) -> dict:
        """Mutate parameters. Each parameter has mutation_rate chance of changing."""
        child = deepcopy(parent_params)

        for param, config in PARAMETER_MUTATIONS.items():
            if random.random() > mutation_rate:
                continue

            if config["type"] == "categorical":
                # Pick a different value
                choices = [v for v in config["values"] if v != child.get(param)]
                if choices:
                    child[param] = random.choice(choices)

            elif config["type"] == "int":
                current = child.get(param, config["min"])
                delta = random.choice([-config["step"], config["step"]])
                new_val = max(config["min"], min(config["max"], current + delta))
                child[param] = new_val

        return child

    def suggest_mutation(self, top_n: int = 3) -> list[dict]:
        """Suggest N mutated parameter sets for the next generation."""
        if not self.best_individual:
            parent = BASE_PARAMETERS
        else:
            parent = self.best_individual.params

        suggestions = []
        for i in range(top_n):
            mutated = self.mutate(parent)
            suggestions.append({
                "suggestion_id": i + 1,
                "params": mutated,
                "parent_params": parent,
                "mutations": [
                    k for k in parent if parent.get(k) != mutated.get(k)
                ],
            })

        return suggestions

    def deploy_parameters(self, params: dict) -> dict:
        """Deploy parameters to carry-forward state."""
        state = load_json(STATE_FILE) or {}
        state["evolution_params"] = params
        save_json(STATE_FILE, state)
        return params

    def record_benchmark(self, params: dict, eval_scores: dict,
                         cost: float, latency_ms: float = None) -> float:
        """Record a benchmark result and compute fitness."""
        fitness = self.compute_fitness(eval_scores, cost, latency_ms)

        # Store benchmark
        benchmark_entry = {
            "params": params,
            "eval_scores": eval_scores,
            "cost": cost,
            "latency_ms": latency_ms,
            "fitness": fitness,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        benchmark_path = BENCHMARK_DIR / f"benchmark_gen{self.generation}.json"
        append_jsonl(benchmark_path, benchmark_entry)

        return fitness

    def advance_generation(self, new_params: dict = None,
                           new_fitness: float = None) -> dict:
        """Advance to the next generation with optional elitism."""
        # If params not given, use best/first individuals params or base
        if new_params is None:
            if self.best_individual:
                new_params = self.best_individual.params
            elif self.population:
                new_params = self.population[0].params
            else:
                # Load from deployed state
                state = load_json(STATE_FILE) or {}
                new_params = state.get("evolution_params", BASE_PARAMETERS)

        if new_fitness is not None:
            child = Individual(new_params, new_fitness, self.generation + 1,
                               parent_id=self.best_individual.id if self.best_individual else None)
            self.population.append(child)

            # Elitism: keep best
            if self.best_individual is None or new_fitness > (self.best_individual.fitness or float('-inf')):
                self.best_individual = child

        self.generation += 1
        self.save_state()

        # Get top 3 performers for reference
        sorted_pop = sorted(self.population, key=lambda x: x.fitness or 0, reverse=True)
        top_performers = [
            {"rank": i + 1, "fitness": ind.fitness, "params": ind.params}
            for i, ind in enumerate(sorted_pop[:3])
        ]

        return {
            "generation": self.generation,
            "best_fitness": self.best_individual.fitness if self.best_individual else None,
            "best_params": self.best_individual.params if self.best_individual else BASE_PARAMETERS,
            "population_size": len(self.population),
            "top_performers": top_performers,
        }

    def get_status(self) -> dict:
        """Get full evolution status."""
        return {
            "generation": self.generation,
            "population_size": len(self.population),
            "best_individual": self.best_individual.to_dict() if self.best_individual else None,
            "base_parameters": BASE_PARAMETERS,
            "mutation_space": list(PARAMETER_MUTATIONS.keys()),
        }


# ─── CLI ──────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="NEXUS Evolution Loop")
    parser.add_argument("--run", action="store_true", help="Run evolution loop")
    parser.add_argument("--suggest", type=int, nargs="?", const=3, default=None,
                        help="Suggest N mutations (default: 3)")
    parser.add_argument("--deploy", help="Deploy parameters from JSON file")
    parser.add_argument("--advance", action="store_true", help="Force advance generation")
    parser.add_argument("--fitness-file", help="JSON file with eval scores for fitness")
    parser.add_argument("--cost", type=float, default=0.0, help="Cost for fitness calc")
    parser.add_argument("--latency", type=float, help="Latency in ms for fitness calc")
    parser.add_argument("--status", action="store_true", help="Show evolution status")
    parser.add_argument("--history", action="store_true", help="Show full evolution history")

    args = parser.parse_args()
    evo = EvolutionLoop()

    if args.status:
        status = evo.get_status()
        print(json.dumps(status, indent=2))
        sys.exit(0)

    if args.history:
        print(f"Evolution History ({len(evo.history)} entries):")
        for entry in evo.history[-20:]:
            gen = entry.get("generation", "?")
            fitness = entry.get("fitness", "N/A")
            action = entry.get("action", "?")
            print(f"  Gen {gen}: fitness={fitness} [{action}]")
        sys.exit(0)

    if args.suggest is not None:
        suggestions = evo.suggest_mutation(top_n=args.suggest)
        print(f"Suggested mutations for generation {evo.generation + 1}:")
        for s in suggestions:
            print(f"\n  Suggestion {s['suggestion_id']}:")
            print(f"    Mutations: {', '.join(s['mutations'])}")
            print(f"    Params: {json.dumps(s['params'])}")
        sys.exit(0)

    if args.deploy:
        params = load_json(Path(args.deploy))
        if params:
            deployed = evo.deploy_parameters(params)
            print(f"Deployed parameters: {json.dumps(deployed)}")
        else:
            print(f"Could not load params from {args.deploy}")
        sys.exit(0)

    if args.advance:
        # Load fitness if file provided
        fitness = None
        if args.fitness_file:
            scores = load_json(Path(args.fitness_file))
            if scores:
                fitness = evo.compute_fitness(scores, args.cost, args.latency)
                print(f"Computed fitness from {args.fitness_file}: {fitness}")

        result = evo.advance_generation(new_fitness=fitness)
        print(f"Generation advanced to {result['generation']}")
        print(f"Best fitness: {result['best_fitness']}")
        print(f"Population: {result['population_size']}")
        sys.exit(0)

    if args.run:
        # Full loop: suggest → deploy → benchmark → advance
        print(f"=== Evolution Loop: Generation {evo.generation} ===")

        # 1. Suggest
        suggestions = evo.suggest_mutation(top_n=3)
        print(f"\n[1/4] Suggested {len(suggestions)} mutations")

        # 2. Deploy best suggestion
        best_suggestion = suggestions[0] if suggestions else None
        if best_suggestion:
            deployed = evo.deploy_parameters(best_suggestion["params"])
            print(f"[2/4] Deployed: {', '.join(best_suggestion['mutations'])}")

        # 3. Benchmark (requires --fitness-file for actual scores)
        fitness = None
        if args.fitness_file:
            scores = load_json(Path(args.fitness_file))
            if scores:
                fitness = evo.record_benchmark(
                    best_suggestion["params"] if best_suggestion else BASE_PARAMETERS,
                    scores, args.cost, args.latency
                )
                print(f"[3/4] Benchmark fitness: {fitness}")

        # 4. Advance
        result = evo.advance_generation(
            new_params=best_suggestion["params"] if best_suggestion else None,
            new_fitness=fitness
        )
        print(f"[4/4] Advanced to generation {result['generation']}")
        print(f"\nResult: {json.dumps(result, indent=2)}")
        sys.exit(0)

    print("No action specified. Use --run, --suggest, --status, --history, or --advance")
