"""NEXUS Regression Detection — Baseline comparison with auto-fail.

Compares current eval results against a stored baseline.
If scores drop below configurable thresholds, the build fails.

Usage:
    python regression.py --baseline .agent/eval/baselines/phase-01.json --current output.json
    python regression.py --update-baseline --phase 01 --score 0.85
    python regression.py --status
"""

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
BASELINE_DIR = BASE_DIR / "eval" / "baselines"
REGRESSION_LOG = BASE_DIR / "eval" / "regression_log.jsonl"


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


class Baseline:
    """A stored baseline for a phase's evaluation scores."""

    def __init__(self, phase_num: str, scores: dict = None,
                 source: str = "manual", timestamp: str = None):
        self.phase = phase_num
        self.scores = scores or {}
        self.source = source
        self.timestamp = timestamp or datetime.now(timezone.utc).isoformat()

    def to_dict(self) -> dict:
        return {
            "phase": self.phase,
            "scores": self.scores,
            "source": self.source,
            "timestamp": self.timestamp,
        }

    @classmethod
    def load(cls, phase_num: str) -> "Baseline":
        path = BASELINE_DIR / f"phase-{phase_num}.json"
        data = load_json(path)
        if data:
            return cls(data["phase"], data["scores"], data.get("source", "unknown"), data.get("timestamp"))
        return None

    def save(self):
        path = BASELINE_DIR / f"phase-{self.phase}.json"
        save_json(path, self.to_dict())


class RegressionResult:
    """Result of a regression comparison."""

    def __init__(self, phase_num: str, baseline: dict, current: dict):
        self.phase = phase_num
        self.baseline = baseline
        self.current = current
        self.deltas: dict[str, float] = {}
        self.regressions: list[str] = []
        self.improvements: list[str] = []
        self.overall: str = "PASS"

    def compute(self, thresholds: dict = None):
        if thresholds is None:
            thresholds = {
                "t1_schema_pass": -0.01,  # Boolean: any regression is fail
                "t2_judge_score": -0.15,  # Drop more than 0.15 is fail
                "t4_empirical_pass": -0.01,
            }

        for metric, threshold in thresholds.items():
            b = self.baseline.get(metric)
            c = self.current.get(metric)

            if b is None and c is None:
                continue

            # Handle boolean metrics
            if isinstance(b, bool) or isinstance(c, bool):
                b_val = 1.0 if b else 0.0
                c_val = 1.0 if c else 0.0
            else:
                b_val = b if b is not None else 0.0
                c_val = c if c is not None else 0.0

            delta = c_val - b_val
            self.deltas[metric] = round(delta, 4)

            if delta < threshold:
                self.regressions.append(
                    f"{metric}: {b_val:.2f} → {c_val:.2f} (delta: {delta:.3f}, threshold: {threshold})"
                )
            elif delta > abs(threshold) if threshold < 0 else delta > threshold:
                self.improvements.append(
                    f"{metric}: {b_val:.2f} → {c_val:.2f} (delta: {delta:.3f})"
                )

        if self.regressions:
            self.overall = "FAIL"
        elif self.improvements:
            self.overall = "IMPROVED"
        else:
            self.overall = "PASS"

    def to_dict(self) -> dict:
        return {
            "phase": self.phase,
            "baseline_scores": self.baseline,
            "current_scores": self.current,
            "deltas": self.deltas,
            "regressions": self.regressions,
            "improvements": self.improvements,
            "overall": self.overall,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def should_fail_build(self) -> bool:
        return self.overall == "FAIL"


class RegressionEngine:
    """Engine that manages baselines and runs regression comparisons."""

    def __init__(self):
        self.baselines: dict[str, Baseline] = {}
        self._load_all()

    def _load_all(self):
        if not BASELINE_DIR.exists():
            return
        for path in BASELINE_DIR.glob("phase-*.json"):
            phase = path.stem.replace("phase-", "")
            bl = Baseline.load(phase)
            if bl:
                self.baselines[phase] = bl

    def get_baseline(self, phase_num: str) -> Baseline:
        if phase_num in self.baselines:
            return self.baselines[phase_num]
        return Baseline.load(phase_num)

    def update_baseline(self, phase_num: str, scores: dict, source: str = "auto"):
        bl = Baseline(phase_num, scores, source)
        bl.save()
        self.baselines[phase_num] = bl
        return bl

    def compare(self, phase_num: str, current_scores: dict,
                thresholds: dict = None) -> RegressionResult:
        baseline = self.get_baseline(phase_num)
        if not baseline:
            # No baseline exists — auto-create from current
            self.update_baseline(phase_num, current_scores, source="auto_first")
            result = RegressionResult(phase_num, current_scores, current_scores)
            result.overall = "BASELINE_SET"
            return result

        result = RegressionResult(phase_num, baseline.scores, current_scores)
        result.compute(thresholds)

        # Log the comparison
        append_jsonl(REGRESSION_LOG, result.to_dict())

        return result

    def get_status(self) -> dict:
        """Get status of all baselines."""
        status = {}
        for phase, bl in self.baselines.items():
            status[phase] = {
                "scores": bl.scores,
                "source": bl.source,
                "timestamp": bl.timestamp,
            }
        return status

    def list_regressions(self, limit: int = 20) -> list[dict]:
        """List recent regression entries from log."""
        if not REGRESSION_LOG.exists():
            return []
        results = []
        with open(REGRESSION_LOG) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                results.append(json.loads(line))
        return results[-limit:]


# ─── CLI ──────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="NEXUS Regression Detection")
    parser.add_argument("--compare", nargs=2, metavar=("PHASE", "SCORES_FILE"),
                        help="Compare phase output against baseline")
    parser.add_argument("--update-baseline", nargs=2, metavar=("PHASE", "SCORES_FILE"),
                        help="Update baseline scores from file")
    parser.add_argument("--set-baseline", nargs=3, metavar=("PHASE", "METRIC", "VALUE"),
                        help="Set a single baseline metric")
    parser.add_argument("--status", action="store_true", help="Show all baselines")
    parser.add_argument("--history", action="store_true", help="Show recent regression history")
    parser.add_argument("--fail-on-regression", action="store_true",
                        help="Exit with code 1 if regression detected")
    parser.add_argument("--threshold-t2", type=float, default=-0.15,
                        help="T2 score drop threshold (default: -0.15)")

    args = parser.parse_args()
    engine = RegressionEngine()

    if args.status:
        status = engine.get_status()
        if not status:
            print("No baselines set. Use --update-baseline to create one.")
        else:
            print("Registered Baselines:")
            for phase, info in sorted(status.items()):
                scores = ", ".join(f"{k}={v}" for k, v in info["scores"].items())
                print(f"  Phase {phase}: {scores}")
                print(f"    Source: {info['source']} | {info['timestamp']}")
        sys.exit(0)

    if args.history:
        entries = engine.list_regressions()
        if not entries:
            print("No regression history.")
        else:
            print(f"Recent regression entries ({len(entries)}):")
            for e in entries:
                overall = e.get("overall", "UNKNOWN")
                marker = "REGRESSION" if overall == "FAIL" else "OK"
                print(f"  [{marker}] Phase {e['phase']}: {overall}")
                for r in e.get("regressions", []):
                    print(f"    ↓ {r}")
                for i in e.get("improvements", []):
                    print(f"    ↑ {i}")
        sys.exit(0)

    if args.update_baseline:
        phase, filepath = args.update_baseline
        scores = load_json(Path(filepath))
        if scores:
            engine.update_baseline(phase, scores, source="manual")
            print(f"Baseline updated for Phase {phase}: {scores}")
        else:
            print(f"Could not load scores from {filepath}")
            sys.exit(1)
        sys.exit(0)

    if args.set_baseline:
        phase, metric, value = args.set_baseline
        try:
            value = float(value)
        except ValueError:
            pass  # Keep as string for non-numeric
        bl = engine.get_baseline(phase)
        scores = bl.scores if bl else {}
        scores[metric] = value
        engine.update_baseline(phase, scores, source="manual")
        print(f"Baseline Phase {phase}: {metric} = {value}")
        sys.exit(0)

    if args.compare:
        phase, filepath = args.compare
        current = load_json(Path(filepath))
        if not current:
            print(f"Could not load current scores from {filepath}")
            sys.exit(1)

        thresholds = {"t2_judge_score": args.threshold_t2}
        result = engine.compare(phase, current, thresholds)

        print(f"Regression check for Phase {phase}: {result.overall}")
        print()

        if result.overall == "BASELINE_SET":
            print("No prior baseline. Current scores saved as baseline.")
            print(json.dumps(current, indent=2))
            sys.exit(0)

        print("Deltas:")
        for metric, delta in sorted(result.deltas.items()):
            arrow = "↑" if delta > 0 else ("↓" if delta < 0 else "=")
            print(f"  {metric}: {arrow} {delta:+.4f}")

        if result.regressions:
            print(f"\nREGRESSIONS ({len(result.regressions)}):")
            for r in result.regressions:
                print(f"  FAIL: {r}")

        if result.improvements:
            print(f"\nIMPROVEMENTS ({len(result.improvements)}):")
            for i in result.improvements:
                print(f"  PASS: {i}")

        if args.fail_on_regression and result.should_fail_build():
            print("\nBUILD FAILED: Regression detected.")
            sys.exit(1)

        if result.overall == "FAIL":
            print(f"\nResult: FAIL — {len(result.regressions)} regression(s)")
            sys.exit(1)
        elif result.overall == "IMPROVED":
            print(f"\nResult: IMPROVED — {len(result.improvements)} improvement(s)")
            sys.exit(0)
        else:
            print("\nResult: PASS — no regressions")
            sys.exit(0)

    print("No action specified. Use --compare, --update-baseline, --status, or --history")
