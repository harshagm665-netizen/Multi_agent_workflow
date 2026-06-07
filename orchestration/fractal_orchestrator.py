"""FractalOrchestrator — full v3 pipeline entry point.

Wires: Problem -> FractalDecomposer -> CompositionTree
     -> ComponentExecutor (TCA + LLM + Verifier)
     -> Composition Verification Report
"""

import logging
from typing import Optional

from core import (
    ComponentExecutor,
    CompositionTree,
    FractalDecomposer,
)
from llm import LLMClient
from state import StateStore

logger = logging.getLogger(__name__)


class FractalOrchestrator:
    def __init__(self, llm: LLMClient,
                 state_store: Optional[StateStore] = None,
                 token_budget: int = 35000):
        self.llm = llm
        self.state_store = state_store
        self.decomposer = FractalDecomposer(
            llm=llm,
            token_budget=token_budget,
        )
        self.tree: Optional[CompositionTree] = None
        self.executor: Optional[ComponentExecutor] = None
        self.results: dict = {}

    def run(self, problem: str, context: str = "",
            depth: Optional[int] = None,
            force_depth: Optional[int] = None) -> dict:
        log = []

        # Phase 1: Fractal Decomposition
        logger.info("Phase 1: Fractal Decomposition")
        try:
            self.tree = self.decomposer.decompose(
                problem=problem,
                context=context,
                force_depth=force_depth,
            )
        except Exception as e:
            logger.error(f"Decomposition failed: {e}")
            self.results = {
                "problem": problem,
                "error": str(e),
                "overall_pass": False
            }
            return self.results

        log.append({
            "phase": "decomposition",
            "components": len(self.tree.flatten()),
            "execution_order": self.tree.execution_order,
            "depth_level": int(self.tree.depth_level),
        })
        logger.info(f"Decomposed into {len(self.tree.flatten())} components "
                    f"at depth {int(self.tree.depth_level)}")

        # Save tree state
        if self.state_store:
            self.state_store.set("composition_tree", self.tree.to_dict())

        # Phase 2: Component Execution
        logger.info("Phase 2: Component Execution")
        self.executor = ComponentExecutor(
            tree=self.tree,
            llm=self.llm,
            state_store=self.state_store,
        )
        outputs = self.executor.run()
        summary = self.executor.get_summary()
        log.append({
            "phase": "execution",
            **summary,
        })
        logger.info(f"Execution: {summary['passed']}/{summary['total_components']} "
                    f"components passed ({summary['pass_rate']}%)")

        # Phase 3: Composition Verification
        logger.info("Phase 3: Composition Verification")
        full_verification = self.executor.verifier.verify_full_composition(outputs)
        ver_passed = sum(
            1 for v in full_verification.values() if v["overall_pass"]
        )
        ver_total = len(full_verification)
        log.append({
            "phase": "verification",
            "components_verified": ver_total,
            "passed": ver_passed,
            "failed": ver_total - ver_passed,
        })
        logger.info(f"Verification: {ver_passed}/{ver_total} passed")

        # Build results
        self.results = {
            "problem": problem,
            "depth_level": int(self.tree.depth_level),
            "tree": self.tree.to_dict(),
            "execution_summary": summary,
            "verification": full_verification,
            "component_outputs": {
                k: v[:500] + ("..." if len(v) > 500 else "")
                for k, v in outputs.items()
            },
            "log": log,
            "overall_pass": all(
                v["overall_pass"] for v in full_verification.values()
            ) if full_verification else False,
        }

        # Save results
        if self.state_store:
            self.state_store.set("pipeline_results", self.results)

        return self.results

    def get_report_text(self) -> str:
        if not self.results:
            return "No results yet. Run the pipeline first."

        lines = []
        lines.append("=" * 60)
        lines.append("NEXUS v3 PIPELINE REPORT")
        lines.append("=" * 60)
        lines.append(f"Problem: {self.results['problem'][:100]}")
        lines.append(f"Depth Level: {self.results['depth_level']}")
        lines.append("")

        if self.tree:
            lines.append("COMPOSITION TREE:")
            self._print_tree(self.tree.root, lines, indent=0)
            lines.append("")

        ver = self.results.get("verification", {})
        if ver:
            lines.append("VERIFICATION RESULTS:")
            for cid, v in ver.items():
                status = "PASS" if v["overall_pass"] else "FAIL"
                lines.append(f"  [{status}] {cid} "
                           f"(score: {v['overall_score']})")
            lines.append("")

        exec_sum = self.results.get("execution_summary", {})
        if exec_sum:
            lines.append("EXECUTION SUMMARY:")
            lines.append(f"  {exec_sum.get('passed', 0)}/{exec_sum.get('total_components', 0)} "
                       f"passed ({exec_sum.get('pass_rate', 0)}%)")
            lines.append("")

        lines.append(f"Overall: {'PASS' if self.results.get('overall_pass') else 'INCOMPLETE'}")
        lines.append("=" * 60)
        return "\n".join(lines)

    def _print_tree(self, node, lines, indent=0):
        prefix = "  " * indent + "-> " if indent > 0 else ""
        lines.append(f"{prefix}{node.name} ({node.id})")
        for child in node.children:
            self._print_tree(child, lines, indent + 1)
