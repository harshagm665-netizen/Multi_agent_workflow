"""NEXUS DAG Scheduler — Wave-based phase executor with dependency resolution.

This is the runtime engine that:
1. Loads a DAG template
2. Resolves dependency waves (topological ordering)
3. Tracks completed phases
4. Determines what can run next (sequential or parallel)
5. Validates phase completion before advancing

Usage:
    python scheduler.py --template web-app --status
    python scheduler.py --template cli-tool --next
    python scheduler.py --template backend-api --complete phase_06
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Optional

BASE_DIR = Path(__file__).resolve().parent.parent
DAG_DIR = BASE_DIR / "orchestration" / "dag-templates"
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


def load_dag_template(template_name: str) -> dict:
    """Load a DAG template by name."""
    path = DAG_DIR / f"{template_name}.json"
    if not path.exists():
        raise FileNotFoundError(f"DAG template not found: {template_name}. Available: {list_available_templates()}")
    return load_json(path)


def list_available_templates() -> list[str]:
    return [p.stem for p in DAG_DIR.glob("*.json")]


class DAGScheduler:
    """DAG-aware phase scheduler with wave-based execution."""

    def __init__(self, template_name: str):
        self.template = load_dag_template(template_name)
        self.phases = self.template.get("phases", {})
        self.waves = self.template.get("waves", [])
        self.omitted = self.template.get("omitted_phases", [])
        self.completed: set[str] = set()
        self.phase_statuses: dict[str, str] = {}

    def load_state(self):
        """Load completion state from carry-forward."""
        state = load_json(STATE_FILE)
        if state and "active_dag" in state:
            dag = state["active_dag"]
            self.completed = set(dag.get("completed_phases", []))
        if state and "current_phase" in state:
            cp = state["current_phase"]
            phase_key = f"phase_{cp.get('number', 0):02d}"
            for p in self.phases:
                if p == phase_key:
                    self.phase_statuses[p] = cp.get("status", "not_started")
                elif p in self.completed:
                    self.phase_statuses[p] = "complete"
                else:
                    self.phase_statuses[p] = "not_started"

    def save_state(self):
        """Save completion state to carry-forward."""
        state = load_json(STATE_FILE)
        if not state:
            state = {}
        state["active_dag"] = {
            "template": self.template.get("template_name", "unknown"),
            "waves": self.waves,
            "completed_phases": sorted(list(self.completed)),
        }
        save_json(STATE_FILE, state)

    def get_dependencies(self, phase: str) -> list[str]:
        """Get phases that must complete before this one can run."""
        info = self.phases.get(phase, {})
        return info.get("depends_on", [])

    def get_parallel_group(self, phase: str) -> int:
        info = self.phases.get(phase, {})
        return info.get("parallel_group", 0)

    def are_dependencies_met(self, phase: str) -> bool:
        """Check if all dependencies for a phase are completed."""
        deps = self.get_dependencies(phase)
        return all(d in self.completed for d in deps)

    def get_current_wave_index(self) -> int:
        """Determine which wave we're currently on."""
        for i, wave in enumerate(self.waves):
            all_completed = all(p in self.completed or p in self.omitted for p in wave)
            if not all_completed:
                return i
        return len(self.waves)  # All done

    def get_current_wave(self) -> list[str]:
        idx = self.get_current_wave_index()
        if idx >= len(self.waves):
            return []
        return [p for p in self.waves[idx] if p not in self.completed and p not in self.omitted]

    def get_available_phases(self) -> list[str]:
        """Get phases that are ready to execute now."""
        available = []
        wave_idx = self.get_current_wave_index()
        for i in range(wave_idx, min(wave_idx + 2, len(self.waves))):
            for phase in self.waves[i]:
                if phase in self.completed or phase in self.omitted:
                    continue
                if self.are_dependencies_met(phase):
                    available.append(phase)
        return available

    def get_next_phase(self) -> Optional[str]:
        """Get the single next phase to execute (sequential mode)."""
        available = self.get_available_phases()
        if not available:
            return None
        # Return the first available in wave order
        for phase in available:
            return phase
        return None

    def get_parallel_phases(self) -> list[str]:
        """Get phases that can run in parallel (parallel mode)."""
        available = self.get_available_phases()
        if not available:
            return []
        # Group by parallel_group within same wave
        wave_idx = self.get_current_wave_index()
        if wave_idx >= len(self.waves):
            return []
        return [p for p in self.waves[wave_idx] if p not in self.completed and p not in self.omitted]

    def mark_completed(self, phase: str):
        """Mark a phase as completed."""
        self.completed.add(phase)
        self.phase_statuses[phase] = "complete"
        self.save_state()

    def get_remaining_phases(self) -> list[str]:
        """Get all phases not yet completed or omitted."""
        return [
            p for p in self.phases
            if p not in self.completed and p not in self.omitted
        ]

    def get_completion_pct(self) -> float:
        """Get overall completion percentage."""
        total = len([p for p in self.phases if p not in self.omitted])
        done = len(self.completed)
        return round(done / total * 100, 1) if total > 0 else 0

    def validate_dag(self) -> list[str]:
        """Validate the DAG for cycles and missing dependencies."""
        issues = []
        visited = set()

        def dfs(phase, path):
            if phase in path:
                cycle = path[path.index(phase):] + [phase]
                issues.append(f"Cycle detected: {' -> '.join(cycle)}")
                return
            if phase in visited:
                return
            if phase not in self.phases and phase not in self.omitted:
                issues.append(f"Phase '{phase}' referenced but not defined in phases")
                return
            visited.add(phase)
            for dep in self.get_dependencies(phase):
                if dep not in self.phases and dep not in self.omitted:
                    issues.append(f"Dependency '{dep}' for '{phase}' not found in phases")
                dfs(dep, path + [phase])

        for phase in self.phases:
            dfs(phase, [])

        # Check all phases appear in waves
        wave_phases = set()
        for wave in self.waves:
            wave_phases.update(wave)
        for phase in self.phases:
            if phase not in wave_phases:
                issues.append(f"Phase '{phase}' defined but not in any wave")

        # Check all wave phases are defined
        for wave in self.waves:
            for phase in wave:
                if phase not in self.phases and phase not in self.omitted:
                    issues.append(f"Phase '{phase}' in waves but not defined in phases")

        return issues

    def get_phase_name(self, phase_key: str) -> str:
        """Get human-readable phase name."""
        names = {
            "phase_00": "Project Intake",
            "phase_01": "Discovery",
            "phase_02": "Architecture",
            "phase_03": "Design System",
            "phase_04": "Agent Design",
            "phase_05": "PRD",
            "phase_06": "Implementation",
            "phase_07": "Security",
            "phase_08": "Testing",
            "phase_09": "Deployment",
            "phase_10": "Monitoring",
        }
        return names.get(phase_key, phase_key)

    def get_report(self) -> dict:
        """Generate a full status report."""
        wave_idx = self.get_current_wave_index()
        return {
            "template": self.template.get("template_name", "unknown"),
            "description": self.template.get("description", ""),
            "total_phases": len(self.phases),
            "completed": len(self.completed),
            "omitted": len(self.omitted),
            "completion_pct": self.get_completion_pct(),
            "current_wave": wave_idx,
            "total_waves": len(self.waves),
            "current_wave_phases": [{"key": p, "name": self.get_phase_name(p)} for p in self.get_current_wave()],
            "available_phases": [{"key": p, "name": self.get_phase_name(p)} for p in self.get_available_phases()],
            "remaining_phases": [{"key": p, "name": self.get_phase_name(p)} for p in self.get_remaining_phases()],
            "completed_phases": sorted(list(self.completed)),
            "omitted_phases": self.omitted,
            "next_phase": self.get_next_phase(),
            "parallel_phases": self.get_parallel_phases(),
            "phase_statuses": self.phase_statuses,
        }


def format_status_table(report: dict) -> str:
    """Format DAG status as a readable table."""
    lines = []
    lines.append(f"DAG: {report['template']} — {report['description']}")
    lines.append(f"Wave {report['current_wave']}/{report['total_waves']} | "
                 f"{report['completed']}/{report['total_phases']} phases complete "
                 f"({report['completion_pct']}%)")
    lines.append("")

    all_phases = list(report["phase_statuses"].keys())
    if not all_phases:
        all_phases = [f"phase_{i:02d}" for i in range(11)]

    for phase in sorted(all_phases):
        status = report["phase_statuses"].get(phase, "not_started")
        name = phase
        for p in report.get("available_phases", []):
            if p["key"] == phase:
                name = p["name"]
        icons = {
            "complete": "DONE",
            "not_started": "WAIT",
            "in_progress": "RUN ",
        }
        icon = icons.get(status, "????")
        omitted = "[OMITTED]" if phase in report.get("omitted_phases", []) else ""
        lines.append(f"  {icon} {phase} — {name} {omitted}")

    if report.get("available_phases"):
        lines.append("")
        lines.append("Ready to execute:")
        for p in report["available_phases"]:
            lines.append(f"  NEXT {p['key']} — {p['name']}")

    if report.get("next_phase"):
        lines.append("")
        lines.append(f"Next sequential phase: {report['next_phase']}")

    return "\n".join(lines)


# ─── Phase Runner (Phase Execution Orchestrator) ──────────────────────────

def get_phase_workflow(phase_key: str) -> str:
    """Get the workflow file path for a phase."""
    num = phase_key.replace("phase_", "")
    name_map = {
        "00": "nexus-phase-00-intake",
        "01": "nexus-phase-01-discovery",
        "02": "nexus-phase-02-architecture",
        "03": "nexus-phase-03-design-system",
        "04": "nexus-phase-04-agent-design",
        "05": "nexus-phase-05-prd",
        "06": "nexus-phase-06-implementation",
        "07": "nexus-phase-07-security",
        "08": "nexus-phase-08-testing",
        "09": "nexus-phase-09-deployment",
        "10": "nexus-phase-10-monitoring",
    }
    fname = name_map.get(num)
    if not fname:
        return None
    return str(BASE_DIR / "workflows" / f"{fname}.md")


def run_phase_shell(phase_key: str, scheduler: DAGScheduler) -> dict:
    """Shell function: prepare context for a phase execution.
    
    This doesn't execute the phase (that requires an LLM).
    Instead, it prepares the carry-forward context and validates preconditions.
    """
    phase_num = phase_key.replace("phase_", "")

    # Load state
    state = load_json(STATE_FILE) or {}

    # Validate dependencies
    if not scheduler.are_dependencies_met(phase_key):
        deps = scheduler.get_dependencies(phase_key)
        missing = [d for d in deps if d not in scheduler.completed]
        return {"error": f"Dependencies not met: {missing}", "can_run": False}

    # Get workflow file
    workflow = get_phase_workflow(phase_key)
    if not workflow:
        return {"error": f"No workflow for {phase_key}", "can_run": False}

    # Check if phase exists (not omitted)
    if phase_key in scheduler.omitted:
        return {"error": f"{phase_key} is omitted in this template", "can_run": False}

    # Prepare context
    context = {
        "phase_key": phase_key,
        "phase_num": phase_num,
        "template": scheduler.template.get("template_name"),
        "dependencies_met": True,
        "workflow_file": workflow,
        "carry_forward": state,
        "parallel_group": scheduler.get_parallel_group(phase_key),
        "wave_index": scheduler.get_current_wave_index(),
    }

    return {"can_run": True, "context": context}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="NEXUS DAG Scheduler")
    parser.add_argument("--template", help="DAG template name")
    parser.add_argument("--status", action="store_true", help="Show DAG status")
    parser.add_argument("--next", action="store_true", help="Show next phase(s)")
    parser.add_argument("--complete", help="Mark a phase as completed (e.g., phase_06)")
    parser.add_argument("--validate", action="store_true", help="Validate DAG structure")
    parser.add_argument("--list", action="store_true", help="List available templates")

    args = parser.parse_args()

    if args.list:
        print("Available DAG templates:")
        for t in list_available_templates():
            dag = load_dag_template(t)
            desc = dag.get("description", "")
            omits = dag.get("omitted_phases", [])
            omit_str = f" [omits: {', '.join(omits)}]" if omits else ""
            print(f"  {t}: {desc}{omit_str}")
        sys.exit(0)

    if not args.template:
        parser.print_help()
        sys.exit(1)

    scheduler = DAGScheduler(args.template)
    scheduler.load_state()

    if args.validate:
        issues = scheduler.validate_dag()
        if issues:
            print("DAG validation issues:")
            for i in issues:
                print(f"  {i}")
        else:
            print("DAG validation: PASSED")
        sys.exit(0)

    if args.status:
        report = scheduler.get_report()
        print(format_status_table(report))
        sys.exit(0)

    if args.next:
        available = scheduler.get_available_phases()
        if available:
            print("Available phases (can run now):")
            for p in available:
                deps = scheduler.get_dependencies(p)
                print(f"  {p} (deps: {deps})")
            print(f"\nSequential next: {scheduler.get_next_phase()}")
            print(f"Parallel group: {scheduler.get_parallel_phases()}")
        else:
            print("No phases available. Check dependencies.")
        sys.exit(0)

    if args.complete:
        scheduler.mark_completed(args.complete)
        report = scheduler.get_report()
        print(f"Marked {args.complete} as completed.")
        print(format_status_table(report))
        sys.exit(0)

    # Default: show status
    report = scheduler.get_report()
    print(format_status_table(report))
