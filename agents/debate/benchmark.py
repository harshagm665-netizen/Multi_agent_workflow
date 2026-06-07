"""NEXUS Debate Benchmark — Measures whether multi-agent debate improves outcomes.

Tests the hypothesis: more agents → better decisions?
Runs the same task through:
- 1 agent (single pass, no debate)
- 3 agents (optimist + pessimist + technical)
- 5 agents (optimist + pessimist + technical + security + market)

Measures:
- Accuracy (vs. golden label or self-consistency)
- Variance (do agents agree?)
- Latency (time to consensus)
- Cost (tokens consumed)

Usage:
    python debate/benchmark.py --run --task "Is this a good architecture?" --golden "yes"
    python debate/benchmark.py --report
    python debate/benchmark.py --compare-runs
"""

import argparse
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

BASE_DIR = Path(__file__).resolve().parent.parent.parent
BENCHMARK_DIR = BASE_DIR / "agents" / "debate" / "benchmarks"
BENCHMARK_LOG = BENCHMARK_DIR / "results.jsonl"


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


class BenchmarkConfig:
    """Configuration for a benchmark run."""

    def __init__(self, task: str, golden_answer: str = None,
                 task_type: str = "classification",
                 num_trials: int = 1):
        self.task = task
        self.golden_answer = golden_answer
        self.task_type = task_type
        self.num_trials = num_trials


class BenchmarkResult:
    """Result from a single benchmark configuration."""

    def __init__(self, config: BenchmarkConfig, num_agents: int):
        self.config = config
        self.num_agents = num_agents
        self.run_id = uuid.uuid4().hex[:12]
        self.agent_outputs: list[dict] = []
        self.consensus: Optional[dict] = None
        self.accuracy: Optional[float] = None
        self.variance: Optional[float] = None
        self.latency_ms: Optional[float] = None
        self.tokens_used: Optional[int] = None
        self.timestamp = datetime.now(timezone.utc).isoformat()

    def compute_accuracy(self) -> Optional[float]:
        """Compare consensus against golden answer."""
        if not self.consensus or not self.config.golden_answer:
            return None
        findings = self.consensus.get("top_findings", [])
        golden_lower = self.config.golden_answer.lower()
        match_count = sum(1 for f in findings if golden_lower in f.lower())
        if len(findings) > 0:
            self.accuracy = match_count / len(findings)
        return self.accuracy

    def compute_variance(self) -> Optional[float]:
        """Measure agreement between agents. Lower = better."""
        if len(self.agent_outputs) < 2:
            return None
        confidences = []
        for ao in self.agent_outputs:
            c = ao.get("confidence", "MEDIUM")
            confidences.append({"HIGH": 1.0, "MEDIUM": 0.5, "LOW": 0.0}.get(c, 0.5))

        mean_conf = sum(confidences) / len(confidences)
        variance = sum((c - mean_conf) ** 2 for c in confidences) / len(confidences)
        self.variance = round(variance, 4)
        return self.variance

    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "num_agents": self.num_agents,
            "task": self.config.task,
            "task_type": self.config.task_type,
            "golden_answer": self.config.golden_answer,
            "agent_outputs": self.agent_outputs,
            "consensus": self.consensus,
            "accuracy": self.accuracy,
            "variance": self.variance,
            "latency_ms": self.latency_ms,
            "tokens_used": self.tokens_used,
            "timestamp": self.timestamp,
        }


class DebateBenchmark:
    """Runs benchmarks comparing 1 vs 3 vs 5 agent configurations."""

    AGENT_CONFIGS = {
        1: [{"name": "single", "perspective": "technical", "instruction": "Provide a thorough analysis."}],
        3: [
            {"name": "optimist", "perspective": "optimist",
             "instruction": "Identify strengths and validate assumptions."},
            {"name": "pessimist", "perspective": "pessimist",
             "instruction": "Identify flaws, risks, and invalid assumptions."},
            {"name": "technical", "perspective": "technical",
             "instruction": "Identify implementation gaps and edge cases."},
        ],
        5: [
            {"name": "optimist", "perspective": "optimist",
             "instruction": "Identify strengths and validate assumptions."},
            {"name": "pessimist", "perspective": "pessimist",
             "instruction": "Identify flaws, risks, and invalid assumptions."},
            {"name": "technical", "perspective": "technical",
             "instruction": "Identify implementation gaps and edge cases."},
            {"name": "security", "perspective": "security",
             "instruction": "Identify vulnerabilities and threat vectors."},
            {"name": "market", "perspective": "market",
             "instruction": "Identify business model and competitive gaps."},
        ],
    }

    def __init__(self):
        self.results: list[BenchmarkResult] = []

    def run_configuration(self, config: BenchmarkConfig, num_agents: int) -> BenchmarkResult:
        """Run a benchmark with a specific agent count.
        
        Returns the benchmark config + prompts for LLM injection.
        The actual LLM responses are recorded via record_output().
        """
        result = BenchmarkResult(config, num_agents)
        agents = self.AGENT_CONFIGS.get(num_agents, self.AGENT_CONFIGS[1])

        # Generate prompts for each agent
        for agent in agents:
            prompt = self._format_agent_prompt(agent, config)
            result.agent_outputs.append({
                "agent_name": agent["name"],
                "perspective": agent["perspective"],
                "prompt": prompt,
                "response": None,
                "confidence": None,
                "status": "pending_llm",
            })

        return result

    def _format_agent_prompt(self, agent: dict, config: BenchmarkConfig) -> str:
        return f"""## Role: {agent['name']} ({agent['perspective']})
{agent['instruction']}

## Task
{config.task}

## Task Type
{config.task_type}

## Output Requirements
Provide your analysis in JSON:
{{"analysis": "...", "confidence": "HIGH|MEDIUM|LOW", "key_findings": [...], "recommendations": [...]}}
"""

    def record_output(self, result: BenchmarkResult, agent_name: str,
                      response: str, confidence: str = "MEDIUM"):
        """Record an LLM response for an agent."""
        for ao in result.agent_outputs:
            if ao["agent_name"] == agent_name:
                ao["response"] = response
                ao["confidence"] = confidence
                ao["status"] = "completed"
                break

    def compute_consensus(self, result: BenchmarkResult) -> dict:
        """Compute consensus from agent outputs."""
        completed = [ao for ao in result.agent_outputs if ao["status"] == "completed"]
        if len(completed) < 1:
            return {"consensus": None, "strength": "INSUFFICIENT"}

        # Extract all key findings
        all_findings = []
        confidences = []
        for ao in completed:
            # Try to parse JSON from response
            response = ao.get("response", "")
            try:
                import re
                json_match = re.search(r'\{[^{}]*\}', response, re.DOTALL)
                if json_match:
                    data = json.loads(json_match.group())
                    findings = data.get("key_findings", [])
                    all_findings.extend(findings)
                    confidences.append(data.get("confidence", "MEDIUM"))
            except (json.JSONDecodeError, AttributeError):
                pass

        # Compute strength
        high_count = confidences.count("HIGH")
        total = len(confidences)
        strength = "INSUFFICIENT"
        if total > 0:
            ratio = high_count / total
            if ratio >= 0.8:
                strength = "STRONG"
            elif ratio >= 0.6:
                strength = "MODERATE"
            else:
                strength = "WEAK"

        consensus = {
            "num_responses": len(completed),
            "strength": strength,
            "top_findings": list(set(all_findings))[:5],
            "confidence_distribution": {
                "HIGH": confidences.count("HIGH"),
                "MEDIUM": confidences.count("MEDIUM"),
                "LOW": confidences.count("LOW"),
            },
        }
        result.consensus = consensus

        # Compute derived metrics
        result.compute_accuracy()
        result.compute_variance()

        return consensus

    def run_full_benchmark(self, config: BenchmarkConfig) -> dict:
        """Run 1, 3, and 5 agent configurations on the same task."""
        results = {}
        for num_agents in [1, 3, 5]:
            result = self.run_configuration(config, num_agents)
            results[num_agents] = result
        return results

    def save_results(self, results: dict):
        """Save benchmark results to disk."""
        for num_agents, result in results.items():
            append_jsonl(BENCHMARK_LOG, result.to_dict())

    def generate_report(self, results: dict) -> dict:
        """Generate comparison report across agent counts."""
        report = {
            "task": None,
            "golden_answer": None,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "configurations": {},
            "summary": {},
            "recommendation": None,
        }

        for num_agents, result in results.items():
            report["task"] = result.config.task
            report["golden_answer"] = result.config.golden_answer
            report["configurations"][num_agents] = {
                "num_agents": num_agents,
                "accuracy": result.accuracy,
                "variance": result.variance,
                "consensus_strength": result.consensus.get("strength") if result.consensus else None,
            }

        # Find best configuration
        best = None
        best_score = -1
        for num_agents, cfg in report["configurations"].items():
            acc = cfg.get("accuracy", 0) or 0
            var_penalty = (cfg.get("variance", 0) or 0) * 2
            score = acc - var_penalty
            cfg["score"] = round(score, 4)
            if score > best_score:
                best_score = score
                best = num_agents

        report["summary"] = {
            "best_configuration": f"{best} agents" if best else "unknown",
            "best_score": round(best_score, 4),
            "accuracy_range": {
                "min": min(c.get("accuracy", 0) or 0 for c in report["configurations"].values()),
                "max": max(c.get("accuracy", 0) or 0 for c in report["configurations"].values()),
            },
            "total_configs": len(report["configurations"]),
        }

        # Generate recommendation
        if best == 1:
            report["recommendation"] = "Single agent performs best. Multi-agent adds noise."
        elif best == 3:
            report["recommendation"] = "3 agents is optimal. Good balance of diversity vs. consensus."
        elif best == 5:
            report["recommendation"] = "5 agents delivers best accuracy. Worth the extra cost."

        return report

    def load_history(self) -> list[dict]:
        """Load all benchmark results from disk."""
        if not BENCHMARK_LOG.exists():
            return []
        results = []
        with open(BENCHMARK_LOG) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                results.append(json.loads(line))
        return results

    def get_aggregate_report(self) -> dict:
        """Aggregate statistics across all benchmark runs."""
        history = self.load_history()
        if not history:
            return {"error": "No benchmark history found"}

        by_agent_count = {1: [], 3: [], 5: []}
        for entry in history:
            nac = entry.get("num_agents")
            if nac in by_agent_count:
                by_agent_count[nac].append(entry)

        report = {}
        for nac, entries in by_agent_count.items():
            accuracies = [e.get("accuracy") for e in entries if e.get("accuracy") is not None]
            variances = [e.get("variance") for e in entries if e.get("variance") is not None]

            if accuracies:
                avg_acc = sum(accuracies) / len(accuracies)
                max_acc = max(accuracies)
                report[nac] = {
                    "num_runs": len(entries),
                    "avg_accuracy": round(avg_acc, 4),
                    "max_accuracy": round(max_acc, 4),
                    "avg_variance": round(sum(variances) / len(variances), 4) if variances else None,
                }

        return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="NEXUS Debate Benchmark")
    parser.add_argument("--run", action="store_true", help="Run benchmark on a task")
    parser.add_argument("--task", help="Task description to benchmark")
    parser.add_argument("--golden", help="Expected/golden answer for accuracy check")
    parser.add_argument("--report", action="store_true", help="Show aggregate report from history")
    parser.add_argument("--last-report", action="store_true", help="Show last benchmark report")
    parser.add_argument("--history", action="store_true", help="List all benchmark runs")

    args = parser.parse_args()
    benchmark = DebateBenchmark()

    if args.report:
        report = benchmark.get_aggregate_report()
        print("Aggregate Benchmark Report:")
        print(json.dumps(report, indent=2))

        # Generate recommendation
        if report and "error" not in report:
            best_n = None
            best_acc = -1
            for n, data in report.items():
                if data.get("avg_accuracy", 0) > best_acc:
                    best_acc = data["avg_accuracy"]
                    best_n = n
            if best_n:
                print(f"\nRecommended configuration: {best_n} agents (avg accuracy: {best_acc:.3f})")
        sys.exit(0)

    if args.last_report:
        history = benchmark.load_history()
        if history:
            # Group by run
            runs = {}
            for entry in history:
                task = entry.get("task", "unknown")
                if task not in runs:
                    runs[task] = {}
                runs[task][entry["num_agents"]] = entry

            last_task = list(runs.keys())[-1] if runs else None
            if last_task:
                configs = runs[last_task]
                report = benchmark.generate_report(configs)
                print(json.dumps(report, indent=2))
        else:
            print("No benchmark history found.")
        sys.exit(0)

    if args.history:
        history = benchmark.load_history()
        if not history:
            print("No benchmark runs found.")
        else:
            print(f"Benchmark runs ({len(history)}):")
            for entry in history[-10:]:
                nac = entry.get("num_agents", "?")
                acc = entry.get("accuracy", "N/A")
                task = entry.get("task", "?")[:60]
                print(f"  [{nac} agents] acc={acc} | {task}")
        sys.exit(0)

    if args.run:
        if not args.task:
            print("Error: --task is required with --run")
            sys.exit(1)
        config = BenchmarkConfig(args.task, args.golden)
        results = benchmark.run_full_benchmark(config)
        benchmark.save_results(results)
        report = benchmark.generate_report(results)
        print(json.dumps(report, indent=2))
        sys.exit(0)

    print("No action specified. Use --run, --report, --last-report, or --history")
