"""Component Executor — iterates over CompositionTree execution order,
calling LLM for each component with TCA-managed context.

Flow:
  1. Load Tier 1 + Tier 2 context for current component
  2. Include prerequisite component outputs
  3. Call LLM to generate component implementation
  4. Verify contracts (pre/post/invariant)
  5. Store output and checkpoint state
  6. Advance to next component

Crash recovery: checkpoints after each component so the executor
can resume from where it left off.
"""

import logging
from typing import Optional
from datetime import datetime, timezone

from llm import LLMClient
from state import StateStore

from .context import TCAContextManager
from .decomposer import ComponentNode, CompositionTree
from .pie import PIEFinding, ProductionIntuitionEngine
from .verifier import CompositionVerifier

logger = logging.getLogger(__name__)

_COMPONENT_PROMPT = """You are implementing a component in a larger system.

Your task: implement the component described below.

{context}

Component to implement:
{component_description}

Interface:
{interface}

Respond with a complete implementation that satisfies the interface contract.
Focus on correctness, edge cases, and adherence to the contract.
"""


class ComponentExecutor:
    """Executes each component in the composition tree via LLM.

    Maintains a checkpoint state for crash recovery. On resume, skips
    already-completed components.
    """

    def __init__(self, tree: CompositionTree, llm: LLMClient,
                 state_store: Optional[StateStore] = None):
        """Initialize with a composition tree, LLM client, and optional state store."""
        self.tree = tree
        self.llm = llm
        self.state_store = state_store
        self.tca = TCAContextManager(tree)
        self.verifier = CompositionVerifier(tree)
        self.pie = ProductionIntuitionEngine(llm)
        self.pie_findings: dict[str, list[PIEFinding]] = {}
        self.outputs: dict[str, str] = {}
        self.verification_results: dict[str, dict] = {}
        self.execution_log: list[dict] = []

    def run(self) -> dict[str, str]:
        """Execute all components in the composition tree.

        Returns a dict mapping component IDs to their implementation outputs.
        Skips components that were already completed (crash recovery).
        """
        completed = self._load_checkpoint()
        logger.info(f"Executing {len(self.tree.execution_order)} components "
                    f"({len(completed)} already completed)")

        for i, component_id in enumerate(self.tree.execution_order):
            if component_id == "root":
                continue
            if component_id in completed:
                logger.info(f"[{i+1}/{len(self.tree.execution_order)}] {component_id} (already completed)")
                continue

            node = self._find_node(component_id)
            if node is None:
                logger.warning(f"Component {component_id} not found in tree")
                continue

            logger.info(f"[{i+1}/{len(self.tree.execution_order)}] {node.name} ({component_id})")

            context = self.tca.get_context(component_id, self.outputs)
            interface_str = self._format_interface(node)

            prompt = _COMPONENT_PROMPT.format(
                context=context,
                component_description=node.description,
                interface=interface_str,
            )

            try:
                output = self.llm.chat(
                    messages=[{"role": "user", "content": prompt}],
                    system="You are an expert software engineer implementing system components precisely.",
                )
                content = output.content
                tokens_used = output.total_tokens
            except Exception as e:
                logger.error(f"LLM call failed for {component_id}: {e}")
                content = f"ERROR: {e}"
                tokens_used = 0

            self.tca.tier3_store(component_id, content)
            self.outputs[component_id] = content

            comp_result = self.verifier.verify_component(component_id, content)
            int_result = self.verifier.verify_integration(component_id, self.outputs)

            pie_findings = self.pie.analyze(node.name, node.description, content)
            self.pie_findings[component_id] = pie_findings
            pie_score = self.pie.score(pie_findings)

            entry = {
                "component_id": component_id,
                "name": node.name,
                "component_verification": comp_result.to_dict(),
                "integration_verification": int_result.to_dict(),
                "pie_score": pie_score,
                "pie_findings": [f.to_dict() for f in pie_findings],
                "passed": comp_result.passed and int_result.passed,
                "tokens_used": tokens_used,
            }
            self.execution_log.append(entry)
            self.verification_results[component_id] = {
                "component": comp_result.to_dict(),
                "integration": int_result.to_dict(),
            }

            self._save_checkpoint()

        logger.info("Component execution complete")
        return self.outputs

    def get_summary(self) -> dict:
        """Return a summary of execution results."""
        total = len(self.execution_log)
        passed = sum(1 for e in self.execution_log if e["passed"])
        
        pie_scores = [e.get("pie_score", 0) for e in self.execution_log if "pie_score" in e and e.get("pie_score") is not None]
        avg_pie_score = sum(pie_scores) / len(pie_scores) if pie_scores else 0.0
        
        return {
            "total_components": total,
            "passed": passed,
            "failed": total - passed,
            "pass_rate": round(passed / total * 100, 1) if total > 0 else 0,
            "avg_pie_score": avg_pie_score,
            "log": self.execution_log,
            "verification_results": self.verification_results,
        }

    def _find_node(self, component_id: str) -> Optional[ComponentNode]:
        """Look up a component node by ID using the cached node map."""
        for node in self.tree.flatten():
            if node.id == component_id:
                return node
        return None

    def _format_interface(self, node: ComponentNode) -> str:
        """Format a component's interface contract as a readable string."""
        lines = []
        if node.interface.provides:
            lines.append("  Provides: " + ", ".join(node.interface.provides))
        if node.interface.requires:
            lines.append("  Requires: " + ", ".join(node.interface.requires))
        if node.interface.preconditions:
            lines.append("  Pre: " + ", ".join(node.interface.preconditions))
        if node.interface.postconditions:
            lines.append("  Post: " + ", ".join(node.interface.postconditions))
        if node.interface.invariants:
            lines.append("  Inv: " + ", ".join(node.interface.invariants))
        return "\n".join(lines)

    def _load_checkpoint(self) -> set[str]:
        """Load the set of already-completed component IDs from state store.

        Enables crash recovery: if the executor was interrupted, it can
        resume from the last checkpoint.
        """
        if not self.state_store:
            return set()
        raw = self.state_store.get("executor_checkpoint", {})
        completed = set(raw.get("completed", []))
        stored_outputs = raw.get("outputs", {})
        for cid, content in stored_outputs.items():
            self.outputs[cid] = content
            self.tca.tier3_store(cid, content)
        return completed

    def _save_checkpoint(self):
        """Save the current execution state to enable crash recovery."""
        if not self.state_store:
            return
        self.state_store.set("executor_checkpoint", {
            "completed": list(self.outputs.keys()),
            "outputs": {k: v[:1000] for k, v in self.outputs.items()},
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })
