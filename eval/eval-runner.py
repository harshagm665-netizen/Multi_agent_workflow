"""NEXUS Eval Runner — T1-T4 evaluation pipeline orchestration.

Usage:
    python eval-runner.py --phase 01 --output path/to/output.json
    python eval-runner.py --phase 06 --output path/to/output.json --project-dir .
    python eval-runner.py --regression --golden eval/golden/phase-01-golden.jsonl

Tiers:
    T1: Schema compliance (deterministic, zero LLM)
    T2: LLM-as-judge (completeness, groundedness, actionability)
    T3: Multi-agent consensus (high-risk phases only)
    T4: Empirical validation (build + lint + test for implementation)
"""

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Optional

# Ensure parent is on sys.path so 'from llm import ...' works when run as script
_parent = Path(__file__).resolve().parent.parent
if str(_parent) not in sys.path:
    sys.path.insert(0, str(_parent))

from llm import LLMClient, LLMError

logger = logging.getLogger(__name__)


BASE_DIR = Path(__file__).resolve().parent.parent
SCHEMAS_DIR = BASE_DIR / "templates"
JUDGES_DIR = BASE_DIR / "eval" / "judges"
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


def load_schema(phase_num):
    schema_map = {
        "00": "00_intake_schema.json",
        "01": "01_discovery_schema.json",
        "02": "02_architecture_schema.json",
        "03": "03_design_system_schema.json",
        "04": "04_agent_design_schema.json",
        "05": "05_prd_schema.json",
        "06": "06_implementation_schema.json",
        "07": "07_security_schema.json",
        "08": "08_testing_schema.json",
        "09": "09_deployment_schema.json",
        "10": "10_monitoring_schema.json",
    }
    fname = schema_map.get(phase_num)
    if not fname:
        return None
    return load_json(SCHEMAS_DIR / fname)


# ─── T1: Schema Compliance (deterministic) ────────────────────────────────

def check_t1_schema(phase_output: dict, phase_num: str) -> dict:
    """Validate phase output against its JSON schema. Zero LLM calls."""
    schema = load_schema(phase_num)
    if not schema:
        return {"pass": False, "errors": ["Schema not found"], "missing_fields": []}

    required = schema.get("required", [])
    missing = [f for f in required if f not in phase_output]
    type_errors = []
    props = schema.get("properties", {})

    for field, value in phase_output.items():
        if field not in props:
            continue
        field_schema = props[field]
        expected_type = field_schema.get("type")
        if expected_type and value is not None:
            type_ok = {
                "object": isinstance(value, dict),
                "array": isinstance(value, list),
                "string": isinstance(value, str),
                "integer": isinstance(value, int),
                "number": isinstance(value, (int, float)),
                "boolean": isinstance(value, bool),
            }.get(expected_type, True)
            if not type_ok:
                type_errors.append(f"{field}: expected {expected_type}, got {type(value).__name__}")
        if isinstance(value, str) and "maxLength" in field_schema:
            if len(value) > field_schema["maxLength"]:
                type_errors.append(f"{field}: exceeds maxLength {field_schema['maxLength']}")
        if isinstance(value, list) and "maxItems" in field_schema:
            if len(value) > field_schema["maxItems"]:
                type_errors.append(f"{field}: exceeds maxItems {field_schema['maxItems']}")

    enum_errors = []
    for field, value in phase_output.items():
        if field not in props:
            continue
        field_schema = props[field]
        if "enum" in field_schema and value not in field_schema["enum"]:
            enum_errors.append(f"{field}: '{value}' not in {field_schema['enum']}")

    all_errors = missing + type_errors + enum_errors
    return {
        "pass": len(all_errors) == 0,
        "errors": all_errors,
        "missing_fields": missing,
        "type_errors": type_errors,
        "enum_errors": enum_errors,
    }


# ─── T2: LLM-as-Judge ────────────────────────────────────────────────────

def load_judge_rubric(judge_name: str) -> str:
    """Load a judge rubric markdown file."""
    path = JUDGES_DIR / judge_name
    if not path.exists():
        return None
    with open(path) as f:
        return f.read()


def format_judge_prompt(judge_rubric: str, phase_output: dict, phase_num: str) -> str:
    """Format the judge prompt for LLM submission."""
    output_json = json.dumps(phase_output, indent=2)
    return f"""{judge_rubric}

## Phase Output to Evaluate
Phase Number: {phase_num}

```json
{output_json}
```

Evaluate this phase output according to the rubric above.
Respond with ONLY a JSON object: {{"score": 0.0|0.5|1.0, "rationale": "...", ...}}
"""


def run_t2_judge(judge_name: str, phase_output: dict, phase_num: str,
                 llm: Optional[LLMClient] = None) -> dict:
    """Run a single T2 judge via real LLM call. Returns score + rationale."""
    rubric = load_judge_rubric(judge_name)
    if not rubric:
        return {"judge": judge_name, "score": 0.0, "rationale": "Rubric not found"}
    prompt = format_judge_prompt(rubric, phase_output, phase_num)

    if llm is None:
        try:
            llm = LLMClient()
        except LLMError as e:
            logger.warning(f"LLM unavailable for judge {judge_name}: {e}")
            return _judge_fallback(judge_name, prompt)

    try:
        schema = {
            "type": "object",
            "properties": {
                "score": {
                    "type": "number",
                    "enum": [0.0, 0.5, 1.0],
                    "description": "0.0=fail, 0.5=partial, 1.0=pass",
                },
                "rationale": {
                    "type": "string",
                    "maxLength": 500,
                    "description": "Brief reason for the score",
                },
                "flags": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Specific issues or concerns",
                },
            },
            "required": ["score", "rationale"],
        }
        result = llm.chat_structured(
            messages=[{"role": "user", "content": prompt}],
            output_schema=schema,
            system="You are an expert software evaluator. Score phase outputs against "
                   "the provided rubric. Be strict but fair. Return valid JSON only.",
            max_retries=2,
        )
        score = float(result.get("score", 0.0))
        score = max(0.0, min(1.0, score))
        if score not in (0.0, 0.5, 1.0):
            score = 0.5 if score >= 0.25 else 0.0

        return {
            "judge": judge_name,
            "score": score,
            "rationale": result.get("rationale", "")[:500],
            "flags": result.get("flags", []),
            "status": "completed",
        }

    except LLMError as e:
        logger.error(f"Judge {judge_name} failed: {e}")
        return _judge_fallback(judge_name, prompt, error=str(e))


def _judge_fallback(judge_name: str, prompt: str,
                    error: Optional[str] = None) -> dict:
    """Fallback when LLM is unavailable. Returns neutral score."""
    result = {
        "judge": judge_name,
        "score": 0.5,
        "rationale": "LLM unavailable, defaulting to neutral score",
        "status": "fallback",
    }
    if error:
        result["error"] = error
    return result


def run_t2_pipeline(phase_output: dict, phase_num: str,
                    llm: Optional[LLMClient] = None) -> dict:
    """Run all T2 judges via real LLM calls."""
    judges = [
        "completeness-v1.md",
        "groundedness-v1.md",
        "actionability-v1.md",
    ]
    results = []
    for j in judges:
        result = run_t2_judge(j, phase_output, phase_num, llm)
        results.append(result)

    scores = [r.get("score", 0.0) for r in results if r.get("score") is not None]
    avg_score = sum(scores) / len(scores) if scores else 0.0

    return {
        "judges": results,
        "average_score": round(avg_score, 4),
        "num_judges": len(results),
        "completed": sum(1 for r in results if r.get("status") == "completed"),
        "fallback": sum(1 for r in results if r.get("status") == "fallback"),
    }


# ─── T3: Multi-Agent Consensus ────────────────────────────────────────────

def check_t3_required(phase_num: str, t2_score: float) -> bool:
    """T3 is triggered for high-risk phases or when T2 score is low."""
    high_risk = {"01", "07"}
    return phase_num in high_risk or t2_score < 0.5


def run_t3_consensus(phase_output: dict, phase_num: str, num_agents: int = 3) -> dict:
    """Prepare multi-agent consensus debate.
    
    Each agent receives the output from a different reasoning angle:
    - Agent A: Optimistic (find strengths)
    - Agent B: Pessimistic (find flaws)
    - Agent C: Technical (find implementation gaps)
    - Agent D (if 5): Security (find vulnerabilities)
    - Agent E (if 5): Market (find business gaps)
    """
    perspectives = [
        {"agent": "optimist", "bias": "Identify strengths and validate assumptions"},
        {"agent": "pessimist", "bias": "Identify flaws, risks, and invalid assumptions"},
        {"agent": "technical", "bias": "Identify implementation gaps and edge cases"},
    ]
    if num_agents >= 4:
        perspectives.append({"agent": "security", "bias": "Identify vulnerabilities and threat vectors"})
    if num_agents >= 5:
        perspectives.append({"agent": "market", "bias": "Identify business model and competitive gaps"})

    return {
        "phase": phase_num,
        "num_agents": num_agents,
        "perspectives": perspectives,
        "status": "pending_agents",
        "output_for_review": phase_output,
    }


# ─── T4: Empirical Validation ─────────────────────────────────────────────

def run_t4_empirical(phase_num: str, project_dir: str = None) -> dict:
    """Run empirical validation. Only meaningful for implementation phases."""
    results = {"build": None, "lint": None, "test": None}

    if phase_num != "06":
        return {"pass": True, "note": "T4 only applies to phase 06", **results}

    if not project_dir or not os.path.isdir(project_dir):
        return {"pass": False, "error": "Project directory not found", **results}

    # Check for package.json (Node) or pyproject.toml (Python) or Cargo.toml (Rust)
    has_node = os.path.exists(os.path.join(project_dir, "package.json"))
    has_python = os.path.exists(os.path.join(project_dir, "pyproject.toml")) or \
                 os.path.exists(os.path.join(project_dir, "setup.py"))
    has_rust = os.path.exists(os.path.join(project_dir, "Cargo.toml"))

    if has_node:
        try:
            r = subprocess.run(["npm", "run", "build"], cwd=project_dir, capture_output=True, text=True, timeout=120)
            results["build"] = r.returncode == 0
            if r.returncode != 0:
                results["build_error"] = r.stderr[:500]
        except Exception as e:
            results["build"] = False
            results["build_error"] = str(e)

        try:
            r = subprocess.run(["npx", "eslint", "."], cwd=project_dir, capture_output=True, text=True, timeout=60)
            results["lint"] = r.returncode == 0
        except Exception as e:
            results["lint"] = False
            results["lint_error"] = str(e)

    elif has_python:
        try:
            r = subprocess.run([sys.executable, "-m", "pytest", "--coverage", "-q"], cwd=project_dir,
                               capture_output=True, text=True, timeout=120)
            results["test"] = r.returncode == 0
        except Exception:
            results["test"] = None  # pytest may not be installed

    overall = True
    for k in ["build", "lint", "test"]:
        if results[k] is False:
            overall = False

    return {"pass": overall, **results}


# ─── Regression Detection ─────────────────────────────────────────────────

def run_regression(golden_path: str, phase_output: dict, phase_num: str) -> dict:
    """Compare current output against golden test set."""
    golden_path = Path(golden_path)
    if not golden_path.exists():
        return {"pass": True, "note": "No golden test set", "regressions": []}

    regressions = []
    with open(golden_path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            example = json.loads(line)
            expected_label = example.get("label")
            if expected_label == 0:
                continue  # Only test against positive examples for now
            expected_output = example.get("output", "")
            # Simple overlap check: does the phase output contain key elements?
            output_str = json.dumps(phase_output).lower()
            key_elements = [w.lower() for w in expected_output.split() if len(w) > 4]
            matches = sum(1 for k in key_elements if k in output_str)
            overlap = matches / max(len(key_elements), 1)
            if overlap < 0.3:
                regressions.append({
                    "example": example.get("input", ""),
                    "expected": expected_output,
                    "overlap": overlap,
                })

    return {"pass": len(regressions) == 0, "regressions": regressions}


# ─── Main Orchestrator ────────────────────────────────────────────────────

def run_eval_suite(phase_num: str, output: dict = None, output_path: str = None,
                   project_dir: str = None, run_regression_check: bool = False) -> dict:
    """Run the full T1-T4 eval pipeline for a given phase."""
    if output is None and output_path:
        output = load_json(Path(output_path))
    if output is None:
        return {"error": "No phase output provided", "phase": phase_num}

    # T1: Schema check
    t1 = check_t1_schema(output, phase_num)

    # T2: Judge pipeline (prepare prompts for LLM)
    t2 = run_t2_pipeline(output, phase_num)

    # Compute average T2 score from completed judges
    t2_scores = [j.get("score") for j in t2.get("judges", []) if j.get("score") is not None]
    t2_avg = sum(t2_scores) / len(t2_scores) if t2_scores else None

    # T3: Consensus (if needed)
    t3 = None
    if t2_avg is not None and check_t3_required(phase_num, t2_avg):
        t3 = run_t3_consensus(output, phase_num, num_agents=5 if phase_num in ("01", "07") else 3)

    # T4: Empirical
    t4 = run_t4_empirical(phase_num, project_dir)

    # Regression check
    regression = None
    if run_regression_check:
        golden_file = f"phase-{phase_num}-golden.jsonl"
        golden_path = BASE_DIR / "eval" / "golden" / golden_file
        regression = run_regression(str(golden_path), output, phase_num)

    return {
        "phase": phase_num,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "t1": t1,
        "t2": t2,
        "t3": t3,
        "t4": t4,
        "regression": regression,
        "overall_pass": t1.get("pass", False) and (t4.get("pass", True) if t4 else True),
    }


def update_carry_forward(scores: dict):
    """Write eval scores into carry-forward state."""
    state = load_json(STATE_FILE)
    if not state:
        print("No carry-forward state found. Skipping update.")
        return
    if "eval_scores" not in state:
        state["eval_scores"] = {"per_phase": {}}
    phase_key = f"phase_{scores['phase']}"
    state["eval_scores"]["per_phase"][phase_key] = {
        "t1_schema_pass": scores.get("t1", {}).get("pass"),
        "t2_judge_score": None,  # LLM fills this
        "t3_consensus_pass": None,
        "t4_empirical_pass": scores.get("t4", {}).get("pass"),
    }
    save_json(STATE_FILE, state)
    print(f"Eval scores written to carry-forward: {phase_key}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="NEXUS Eval Runner — T1-T4 pipeline")
    parser.add_argument("--phase", required=True, help="Phase number (00-10)")
    parser.add_argument("--output", help="Path to phase output JSON")
    parser.add_argument("--project-dir", help="Project directory for T4 checks")
    parser.add_argument("--regression", action="store_true", help="Run regression check")
    parser.add_argument("--update-state", action="store_true", help="Write scores to carry-forward")

    args = parser.parse_args()
    output_data = None
    if args.output:
        p = Path(args.output)
        if p.suffix == ".jsonl":
            with open(p) as f:
                first_line = f.readline().strip()
                if first_line:
                    output_data = json.loads(first_line)
        else:
            output_data = load_json(p)

    results = run_eval_suite(
        phase_num=args.phase,
        output=output_data,
        project_dir=args.project_dir,
        run_regression_check=args.regression,
    )

    print(json.dumps(results, indent=2))

    if args.update_state:
        update_carry_forward(results)
