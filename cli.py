"""NEXUS v3 CLI — `/nexus` commands for end-to-end pipeline orchestration.

Usage:
  nexus decomposer "build a task manager" --depth 2
  nexus executor "build a task manager"
  nexus verify "build a task manager"
  nexus run "build a task manager" --depth 3 --report
"""

import argparse
import json
import logging
import os
import sys
import time
from typing import Optional

from llm import LLMClient, ProviderType
from orchestration import FractalOrchestrator
from state import StateStore

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("nexus.cli")


def _get_api_key() -> Optional[str]:
    # Look for any known api key
    key = os.environ.get("GROQ_API_KEY")
    if not key:
        key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        key = os.environ.get("OPENAI_API_KEY")
    if not key:
        key = os.environ.get("NEXUS_API_KEY")
    if not key:
        print("ERROR: API key not found in environment. Set GROQ_API_KEY or NEXUS_API_KEY.", file=sys.stderr)
        sys.exit(1)
    return key


def _get_llm() -> LLMClient:
    api_key = os.environ.get("NEXUS_API_KEY")
    return LLMClient(api_key=api_key)


def _get_state() -> StateStore:
    return StateStore("state/nexus_cli_state.json")


def _validate_depth(depth) -> Optional[int]:
    if depth is None:
        return None
    if not isinstance(depth, int) or depth < 0 or depth > 3:
        print("ERROR: --depth must be an integer between 0 and 3", file=sys.stderr)
        sys.exit(1)
    return depth


def _validate_problem(problem: str) -> str:
    if not problem or not problem.strip():
        print("ERROR: problem statement cannot be empty", file=sys.stderr)
        sys.exit(1)
    return problem.strip()


def cmd_run(args: argparse.Namespace) -> None:
    llm = _get_llm()
    state = _get_state()
    orch = FractalOrchestrator(llm=llm, state_store=state, token_budget=35000)

    logger.info(f"Running pipeline: {args.problem}")
    t0 = time.time()
    results = orch.run(problem=args.problem, context=args.context, force_depth=args.depth)
    elapsed = time.time() - t0

    if args.report:
        print(orch.get_report_text())
    else:
        _print_summary(results, elapsed)


def cmd_decompose(args: argparse.Namespace) -> None:
    llm = _get_llm()
    orch = FractalOrchestrator(llm=llm, token_budget=35000)

    logger.info(f"Decomposing: {args.problem}")
    t0 = time.time()
    results = orch.run(problem=args.problem, context=args.context, force_depth=args.depth)
    elapsed = time.time() - t0

    execution_order = results.get("execution_summary", {}).get("execution_order", [])
    print(f"Depth Level: {results.get('depth_level', '?')}")
    print(f"Components: {len(execution_order)}")
    print(f"Execution order: {', '.join(execution_order)}")
    print(f"Time: {elapsed:.1f}s")
    if args.output:
        with open(args.output, "w") as f:
            json.dump(results, f, indent=2)
        print(f"Full tree written to {args.output}")


def cmd_execute(args: argparse.Namespace) -> None:
    llm = _get_llm()
    state = _get_state()
    orch = FractalOrchestrator(llm=llm, state_store=state, token_budget=35000)

    saved = state.read().get("fractal_orchestrator", {})
    if "composition_tree" not in saved and "pipeline_results" not in saved:
        logger.error("No saved pipeline state found. Run decomposition first.")
        sys.exit(1)

    logger.info(f"Resuming/executing: {args.problem}")
    t0 = time.time()
    from core.decomposer import CompositionTree
    tree_dict = saved.get("composition_tree")
    orch.tree = CompositionTree.from_dict(tree_dict) if tree_dict else None
    
    from core.executor import ComponentExecutor
    orch.executor = ComponentExecutor(tree=orch.tree, llm=llm, state_store=state)
    execution_summary = orch.executor.run()
    
    elapsed = time.time() - t0
    
    results = {
        "problem_statement": args.problem,
        "depth_level": saved.get("depth_level"),
        "composition_tree": orch.tree.to_dict() if orch.tree else None,
        "execution_summary": execution_summary,
    }
    state.set("fractal_orchestrator", results)
    _print_summary(results, elapsed)


def cmd_verify(args: argparse.Namespace) -> None:
    llm = _get_llm()
    state = _get_state()
    orch = FractalOrchestrator(llm=llm, state_store=state, token_budget=35000)

    saved = state.read().get("fractal_orchestrator", {})
    if "composition_tree" not in saved:
        logger.error("No saved pipeline state found. Run decomposition first.")
        sys.exit(1)

    t0 = time.time()
    from core.decomposer import CompositionTree
    tree_dict = saved.get("composition_tree")
    orch.tree = CompositionTree.from_dict(tree_dict) if tree_dict else None
    
    from core.verifier import CompositionVerifier
    orch.verifier = CompositionVerifier(tree=orch.tree, llm=llm)
    
    # We need the execution outputs to verify
    execution_summary = saved.get("pipeline_results", {}).get("execution_summary", {})
    outputs = execution_summary.get("outputs", {})
    if not execution_summary and not outputs:
        # Check if they are stored in the execution_summary of fractal_orchestrator
        execution_summary = saved.get("execution_summary", {})
        outputs = execution_summary.get("outputs", {})
    
    if not outputs and hasattr(orch, "executor") and orch.executor:
        outputs = orch.executor.outputs

    if not outputs:
        logger.error("No execution summary found. Run execute first.")
        sys.exit(1)
        
    verification_results = orch.verifier.verify_full_composition(outputs)
    elapsed = time.time() - t0
    
    print(f"VERIFICATION COMPLETE in {elapsed:.1f}s")


def _print_summary(results: dict, elapsed: float) -> None:
    summary = results.get("execution_summary", {})
    ver = results.get("verification", {})
    ver_passed = sum(1 for v in ver.values() if v.get("overall_pass"))
    ver_total = len(ver)
    passed = summary.get("passed", 0)
    total = summary.get("total_components", 0)
    pass_rate = summary.get("pass_rate", 0)

    print(f"PIPELINE SUMMARY ({elapsed:.1f}s)")
    print(f"  Execution:   {passed}/{total} passed ({pass_rate}%)")
    print(f"  Verification: {ver_passed}/{ver_total} passed")
    print(f"  Overall:     {'PASS' if results.get('overall_pass') else 'INCOMPLETE'}")
    pie_score = summary.get("avg_pie_score")
    if pie_score is not None:
        print(f"  PIE Score:   {pie_score:.2f}")


def _add_depth_arg(parser) -> None:
    parser.add_argument("--depth", type=int, default=None,
                        help="Force decomposition depth (0-3)")


def _add_context_arg(parser) -> None:
    parser.add_argument("--context", default="",
                        help="Additional context for decomposition")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="nexus",
        description="NEXUS v3 — Fractal Engineering Mind CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            '  nexus run "build a task management api" --report\n'
            '  nexus decomposer "design auth system" --depth 2 --output tree.json\n'
            '  nexus execute "complete the impl" --context "user auth done"\n'
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True)

    run_p = sub.add_parser("run", help="Full pipeline: decompose + execute + verify")
    run_p.add_argument("problem", help="Problem statement to decompose")
    _add_depth_arg(run_p)
    _add_context_arg(run_p)
    run_p.add_argument("--report", action="store_true", help="Print detailed report")
    run_p.set_defaults(func=cmd_run)

    dec_p = sub.add_parser("decomposer", help="Phase 1: decompose problem into components")
    dec_p.add_argument("problem", help="Problem statement to decompose")
    _add_depth_arg(dec_p)
    _add_context_arg(dec_p)
    dec_p.add_argument("--output", default=None, help="Write tree JSON to file")
    dec_p.set_defaults(func=cmd_decompose)

    exec_p = sub.add_parser("execute", help="Phase 2: execute components (LLM + TCA + verify)")
    exec_p.add_argument("problem", help="Problem statement (from saved state)")
    _add_depth_arg(exec_p)
    _add_context_arg(exec_p)
    exec_p.set_defaults(func=cmd_execute)

    ver_p = sub.add_parser("verify", help="Phase 3: full composition verification report")
    ver_p.add_argument("problem", help="Problem statement")
    _add_depth_arg(ver_p)
    _add_context_arg(ver_p)
    ver_p.set_defaults(func=cmd_verify)

    return parser


def main(argv: Optional[list[str]] = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    args.depth = _validate_depth(getattr(args, "depth", None))
    args.problem = _validate_problem(getattr(args, "problem", ""))
    args.func(args)


if __name__ == "__main__":
    main()
