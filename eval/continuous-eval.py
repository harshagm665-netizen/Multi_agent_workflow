"""Continuous Evaluation Loop (CEL) — System 11 orchestrator.

Ties all validation subsystems together:
1. Pre-flight: security scan + schema checks
2. Baseline: regression comparison
3. Tier eval: T1 (schema) → T2 (AI judge) → T4 (empirical)
4. Multi-agent: debate benchmark (1-vs-3-vs-5)
5. RAG A/B: no-RAG vs RAG accuracy/cost
6. Evolution: mutate → deploy → benchmark → keep best
7. Report: aggregate metrics → verdict → alert

Usage:
    python continuous-eval.py --run           # full pipeline
    python continuous-eval.py --status        # current state
    python continuous-eval.py --pass-threshold 0.85
"""

import argparse
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

BASE_DIR = Path(__file__).resolve().parent.parent
STATE_FILE = BASE_DIR / "state" / "workflow_state.json"
CEL_LOG = BASE_DIR / "self-improvement" / "cel.log"
CEL_REPORT = BASE_DIR / "self-improvement" / "cel-report.json"

# Subsystems (relative to BASE_DIR)
SUBSYSTEMS = {
    "scan": BASE_DIR / "guardrails" / "scanner.py",
    "eval": BASE_DIR / "eval" / "eval-runner.py",
    "regression": BASE_DIR / "eval" / "regression.py",
    "debate": BASE_DIR / "agents" / "debate" / "benchmark.py",
    "rag": BASE_DIR / "knowledge" / "rag-benchmark.py",
    "evolution": BASE_DIR / "self-improvement" / "evolution-loop.py",
}

DEFAULT_PASS_THRESHOLD = 0.75  # overall score needed to pass


def run_python(script: Path, args: list[str] = None,
               timeout_s: int = 120) -> dict:
    """Run a Python subsystem and capture output/result."""
    cmd = [sys.executable or "python", str(script)]
    if args:
        cmd.extend(args)
    start = time.time()
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout_s,
            cwd=BASE_DIR
        )
        elapsed = time.time() - start
        return {
            "success": result.returncode == 0,
            "returncode": result.returncode,
            "stdout": result.stdout[-2000:] if result.stdout else "",
            "stderr": result.stderr[:500] if result.stderr else "",
            "elapsed_s": round(elapsed, 2),
        }
    except subprocess.TimeoutExpired:
        return {
            "success": False,
            "returncode": -1,
            "stdout": "",
            "stderr": f"Timed out after {timeout_s}s",
            "elapsed_s": timeout_s,
        }
    except FileNotFoundError:
        return {
            "success": False,
            "returncode": -2,
            "stdout": "",
            "stderr": f"Script not found: {script}",
            "elapsed_s": 0,
        }


class ContinuousEvalLoop:
    """Orchestrates all validation subsystems."""

    def __init__(self, pass_threshold: float = DEFAULT_PASS_THRESHOLD):
        self.pass_threshold = pass_threshold
        self.results: dict[str, Any] = {}
        self.scores: dict[str, float] = {}
        self.failures: list[str] = []

    def run(self) -> dict:
        print("\n=== Continuous Evaluation Loop ===")
        self.results["timestamp"] = datetime.now(timezone.utc).isoformat()
        self.results["threshold"] = self.pass_threshold

        # 1. Security scan
        self._step("scan", ["--run-probes"],
                   step_name="Security Scan")

        # 2. Eval runner (T1-T4)
        self._step("eval", ["--phase", "01"],
                   step_name="Eval Runner (T1-T4)")

        # 3. Regression check
        reg = self._step("regression", [],
                         step_name="Regression Check")

        # 4. Debate benchmark
        self._step("debate", ["--run", "--task", "Should NEXUS use RAG for knowledge retrieval?",
                              "--golden", "yes"],
                   step_name="Debate Benchmark (1v3v5)")

        # 5. RAG A/B quickcheck
        self._step("rag", ["--quickcheck", "--trials", "2"],
                   step_name="RAG A/B Quickcheck")

        # 6. Evolution suggestion (non-destructive)
        self._step("evolution", ["--suggest", "2"],
                   step_name="Evolution Suggestion")

        # 7. Composite score
        self._compute_composite()
        self._save_report()

        print("\n" + self.format_report())
        return self.results

    def _step(self, key: str, args: list[str],
              step_name: str = "") -> Optional[dict]:
        script = SUBSYSTEMS.get(key)
        if not script:
            print(f"  [SKIP] {step_name}: no script registered")
            self.results[key] = {"skipped": True}
            return None

        print(f"\n[{step_name}]")
        result = run_python(script, args)

        # Compute a score 0.0–1.0 for this step
        score = self._compute_step_score(key, result)
        self.scores[key] = score
        self.results[key] = {
            "success": result["success"],
            "returncode": result["returncode"],
            "elapsed_s": result["elapsed_s"],
            "score": score,
        }

        if not result["success"]:
            msg = f"{step_name} FAILED (rc={result['returncode']})"
            print(f"    {msg}")
            self.failures.append(msg)
        else:
            print(f"    Score: {score:.3f}")

        return result

    def _compute_step_score(self, key: str, result: dict) -> float:
        """Extract real score from subsystem output, or fall back to heuristics."""
        if not result["success"]:
            return 0.0
        if result.get("skipped"):
            return 0.5

        if key == "eval":
            return self._parse_eval_score(result.get("stdout", ""))
        elif key == "scan":
            return 1.0 if result["returncode"] == 0 else 0.0
        elif key == "regression":
            return 1.0 if result["returncode"] == 0 else 0.0
        elif key == "debate":
            return 1.0 if result["returncode"] == 0 else 0.0
        elif key == "rag":
            return 1.0 if result["returncode"] == 0 else 0.0
        elif key == "evolution":
            return 1.0 if result["returncode"] == 0 else 0.0
        return 0.5

    def _parse_eval_score(self, stdout: str) -> float:
        """Parse T2 average score from eval-runner JSON output."""
        try:
            for line in stdout.strip().split("\n"):
                line = line.strip()
                if line.startswith("{") or line.startswith("["):
                    data = json.loads(line)
                    if "t2_results" in data:
                        scores = [
                            j.get("score", 0.5)
                            for j in data["t2_results"].values()
                        ]
                        return (sum(scores) / len(scores)) if scores else 0.5
                    if "average_score" in data:
                        return float(data["average_score"])
        except (json.JSONDecodeError, ValueError, TypeError):
            pass
        # Fallback: returncode-based
        return 0.5

    def _compute_composite(self) -> dict:
        """Weighted composite score across all subsystems."""
        weights = {
            "scan": 0.10,
            "eval": 0.25,
            "regression": 0.20,
            "debate": 0.15,
            "rag": 0.10,
            "evolution": 0.05,
        }

        composite = 0.0
        details = {}
        for key, weight in weights.items():
            score = self.scores.get(key, 0.0)
            composite += score * weight
            details[key] = {
                "score": score,
                "weight": weight,
                "weighted": round(score * weight, 4),
            }

        # Penalty for failures
        failure_penalty = min(len(self.failures) * 0.05, 0.2)
        composite = max(0.0, composite - failure_penalty)

        self.results["composite"] = {
            "score": round(composite, 4),
            "weighted_details": details,
            "failure_penalty": round(failure_penalty, 4),
            "num_failures": len(self.failures),
        }

        verdict = "PASS" if composite >= self.pass_threshold else "FAIL"
        self.results["verdict"] = {
            "pass": composite >= self.pass_threshold,
            "threshold": self.pass_threshold,
            "verdict": verdict,
            "summary": (
                f"{verdict}: composite {composite:.3f} vs threshold {self.pass_threshold}"
            ),
        }
        return self.results["composite"]

    def _save_report(self):
        CEL_REPORT.parent.mkdir(parents=True, exist_ok=True)
        with open(CEL_REPORT, "w") as f:
            json.dump(self.results, f, indent=2)

    def format_report(self) -> str:
        lines = []
        lines.append("=== CEL Report ===")
        lines.append(f"Threshold: {self.pass_threshold}")
        lines.append("")

        for key, info in self.results.items():
            if key in ("timestamp", "threshold", "composite", "verdict"):
                continue
            if isinstance(info, dict):
                status = "OK" if info.get("success") else "FAIL"
                score = info.get("score", "?")
                elapsed = info.get("elapsed_s", "?")
                lines.append(f"  {key:<20} {status:<4} score={score:<6} {elapsed}s")

        lines.append("")
        c = self.results.get("composite", {})
        lines.append(f"Composite Score: {c.get('score', '?'):.4f} "
                      f"(penalty: {c.get('failure_penalty', 0):.3f})")

        v = self.results.get("verdict", {})
        lines.append(f"Verdict: {v.get('verdict', 'N/A')}")
        lines.append("")

        if self.failures:
            lines.append("Failures:")
            for f in self.failures:
                lines.append(f"  - {f}")

        return "\n".join(lines)

    def get_status(self) -> dict:
        if CEL_REPORT.exists():
            with open(CEL_REPORT) as f:
                return json.load(f)
        return {"last_report": None}

    def status_short(self) -> str:
        report = self.get_status()
        if not report.get("composite"):
            return "CEL: No report yet"
        c = report.get("composite", {})
        v = report.get("verdict", {})
        return (f"CEL: score={c.get('score', '?'):.3f} "
                f"verdict={v.get('verdict', 'N/A')} "
                f"failures={c.get('num_failures', 0)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Continuous Evaluation Loop")
    parser.add_argument("--run", action="store_true", help="Run full CEL pipeline")
    parser.add_argument("--status", action="store_true", help="Show last CEL report")
    parser.add_argument("--pass-threshold", type=float, default=DEFAULT_PASS_THRESHOLD,
                        help=f"Minimum composite score to pass (default: {DEFAULT_PASS_THRESHOLD})")

    args = parser.parse_args()
    cel = ContinuousEvalLoop(pass_threshold=args.pass_threshold)

    if args.status:
        status = cel.status_short()
        print(json.dumps(cel.get_status(), indent=2))
        print(f"\n{status}")
        sys.exit(0)

    if args.run:
        cel.run()
        sys.exit(0)

    print("Specify --run or --status")
