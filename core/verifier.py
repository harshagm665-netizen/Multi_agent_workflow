"""Composition Verifier — checks interface contracts between components.

Verifies:
  - Preconditions: inputs valid, dependencies complete
  - Postconditions: outputs satisfy interface contracts
  - Invariants: system-level properties maintained
  - Integration: downstream components can consume upstream outputs

Uses LLM-as-judge for contract verification when available, falls back
to structural checks for empty contracts.
"""

import logging
from typing import Optional

from llm import LLMClient, LLMError

from .decomposer import ComponentNode, CompositionTree

logger = logging.getLogger(__name__)

_VERIFICATION_PROMPT = """You are verifying whether a component implementation satisfies its interface contract.

Component: {component_name}
Description: {component_description}

Contract to verify:
{contract}

Implementation:
{implementation}

For each contract clause below, determine if the implementation SATISFIES it.
A clause is satisfied if the implementation actually performs what the clause
describes, not just mentions it.

{clauses}

Respond with a JSON object:
{{
  "results": [
    {{"clause": "clause text", "type": "precondition|postcondition|invariant", "satisfied": true/false, "evidence": "quote from implementation"}}
  ],
  "overall_pass": true/false
}}
"""


class VerificationResult:
    """Structured result of a contract verification check.

    Tracks which clauses passed, which failed, the overall score,
    and whether the component passed verification.
    """

    def __init__(self):
        self.preconditions_met: list[str] = []
        self.preconditions_failed: list[str] = []
        self.postconditions_met: list[str] = []
        self.postconditions_failed: list[str] = []
        self.invariants_met: list[str] = []
        self.invariants_failed: list[str] = []
        self.integration_ok: list[str] = []
        self.integration_failed: list[str] = []
        self.score: float = 1.0

    @property
    def passed(self) -> bool:
        """Return True if no clause of any type failed."""
        return (not self.preconditions_failed
                and not self.postconditions_failed
                and not self.invariants_failed
                and not self.integration_failed)

    def to_dict(self) -> dict:
        """Serialize the verification result to a dictionary."""
        return {
            "passed": self.passed,
            "score": self.score,
            "preconditions_met": self.preconditions_met,
            "preconditions_failed": self.preconditions_failed,
            "postconditions_met": self.postconditions_met,
            "postconditions_failed": self.postconditions_failed,
            "invariants_met": self.invariants_met,
            "invariants_failed": self.invariants_failed,
            "integration_ok": self.integration_ok,
            "integration_failed": self.integration_failed,
        }


class CompositionVerifier:
    """Verifies component outputs against interface contracts.

    Uses LLM-as-judge for semantic contract verification when a real LLM
    client is available. Falls back to structural checks (substring matching
    with clear warnings) for unit test contexts.
    """

    def __init__(self, tree: CompositionTree, llm: Optional[LLMClient] = None):
        """Initialize with a composition tree and optional LLM client.

        If llm is provided, uses LLM-as-judge for semantic verification.
        Without an LLM, uses structural substring matching (weaker).
        """
        self.tree = tree
        self._node_map = {n.id: n for n in tree.flatten()}
        self._llm = llm

    def verify_component(self, component_id: str,
                         component_output: str) -> VerificationResult:
        """Verify a single component's output against its interface contract.

        Uses LLM-as-judge if available, otherwise falls back to
        structural substring matching.
        """
        node = self._node_map.get(component_id)
        if node is None:
            return VerificationResult()

        has_contracts = (node.interface.preconditions
                         or node.interface.postconditions
                         or node.interface.invariants)

        if self._llm and has_contracts:
            return self._verify_with_llm(node, component_output)

        return self._verify_structural(node, component_output)

    def verify_integration(self, component_id: str,
                           all_outputs: dict[str, str]) -> VerificationResult:
        """Verify that a component's dependencies are satisfied by upstream outputs.

        Checks that every 'requires' entry has a corresponding 'provides'
        in the dependency's output.
        """
        node = self._node_map.get(component_id)
        if node is None:
            return VerificationResult()

        result = VerificationResult()

        for req in node.interface.requires:
            provider_output = all_outputs.get(req)
            if provider_output is None:
                result.integration_failed.append(
                    f"Missing dependency: {req}"
                )
                continue
            provider_node = self._node_map.get(req)
            if provider_node is None:
                continue
            for provides in provider_node.interface.provides:
                if self._llm:
                    satisfied = self._check_provision(req, provides, provider_output)
                else:
                    satisfied = provides.lower() in provider_output.lower()
                if satisfied:
                    result.integration_ok.append(
                        f"{req} -> {provides}"
                    )
                else:
                    result.integration_failed.append(
                        f"{req} should provide '{provides}'"
                    )

        result.score = self._compute_score(result)
        return result

    def verify_full_composition(self,
                                all_outputs: dict[str, str]) -> dict[str, dict]:
        """Verify all components in the composition tree.

        Returns a dict mapping component IDs to their verification results
        (both component and integration checks).
        """
        results = {}
        for component_id in self.tree.execution_order:
            if component_id == "root":
                continue
            output = all_outputs.get(component_id, "")
            comp_result = self.verify_component(component_id, output)
            int_result = self.verify_integration(component_id, all_outputs)

            results[component_id] = {
                "component": comp_result.to_dict(),
                "integration": int_result.to_dict(),
                "overall_pass": comp_result.passed and int_result.passed,
                "overall_score": (comp_result.score + int_result.score) / 2,
            }

        return results

    def _verify_with_llm(self, node: ComponentNode,
                         output: str) -> VerificationResult:
        """Verify contracts using LLM-as-judge for semantic understanding."""
        result = VerificationResult()

        clauses = []
        for pre in node.interface.preconditions:
            clauses.append(f"  - Precondition: {pre}")
        for post in node.interface.postconditions:
            clauses.append(f"  - Postcondition: {post}")
        for inv in node.interface.invariants:
            clauses.append(f"  - Invariant: {inv}")

        contract_str = self._format_contract(node)
        clauses_str = "\n".join(clauses)

        prompt = _VERIFICATION_PROMPT.format(
            component_name=node.name,
            component_description=node.description,
            contract=contract_str,
            implementation=output,
            clauses=clauses_str,
        )

        try:
            response = self._llm.chat_structured(
                messages=[{"role": "user", "content": prompt}],
                output_schema={
                    "type": "object",
                    "properties": {
                        "results": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "clause": {"type": "string"},
                                    "type": {"type": "string", "enum": ["precondition", "postcondition", "invariant"]},
                                    "satisfied": {"type": "boolean"},
                                    "evidence": {"type": "string"},
                                },
                            },
                        },
                        "overall_pass": {"type": "boolean"},
                    },
                },
                system="You are a rigorous contract verification system. Be strict: a clause is only satisfied if the implementation actively ensures it, not if it merely mentions it.",
            )
        except LLMError as e:
            logger.warning(f"LLM verification failed, falling back to structural: {e}")
            return self._verify_structural(node, output)

        for clause_result in response.get("results", []):
            clause = clause_result.get("clause", "")
            ctype = clause_result.get("type", "")
            satisfied = clause_result.get("satisfied", False)

            if ctype == "precondition":
                if satisfied:
                    result.preconditions_met.append(clause)
                else:
                    result.preconditions_failed.append(clause)
            elif ctype == "postcondition":
                if satisfied:
                    result.postconditions_met.append(clause)
                else:
                    result.postconditions_failed.append(clause)
            elif ctype == "invariant":
                if satisfied:
                    result.invariants_met.append(clause)
                else:
                    result.invariants_failed.append(clause)

        result.score = self._compute_score(result)
        return result

    def _verify_structural(self, node: ComponentNode,
                           output: str) -> VerificationResult:
        """Verify contracts using structural substring matching.

        Note: This is a weaker check than LLM-as-judge. It may produce
        false positives (matching comments, not behavior) or false negatives
        (missing synonyms). Only used when no LLM client is available.
        """
        result = VerificationResult()

        for pre in node.interface.preconditions:
            if pre.lower() in output.lower():
                result.preconditions_met.append(pre)
            else:
                result.preconditions_failed.append(pre)

        for post in node.interface.postconditions:
            if post.lower() in output.lower():
                result.postconditions_met.append(post)
            else:
                result.postconditions_failed.append(post)

        for inv in node.interface.invariants:
            if inv.lower() in output.lower():
                result.invariants_met.append(inv)
            else:
                result.invariants_failed.append(inv)

        result.score = self._compute_score(result)
        return result

    def _check_provision(self, component_id: str, provides: str,
                         output: str) -> bool:
        """Check whether a component's output provides a specific capability.

        Uses LLM for semantic check if available, otherwise structural.
        """
        if not self._llm:
            return provides.lower() in output.lower()

        try:
            response = self._llm.chat_structured(
                messages=[{"role": "user", "content": (
                    f"Does the following implementation provide '{provides}'?\n\n{output[:2000]}"
                )}],
                output_schema={
                    "type": "object",
                    "properties": {
                        "provides": {"type": "boolean"},
                        "evidence": {"type": "string"},
                    },
                },
                system="You are a strict API compliance checker.",
            )
            return response.get("provides", False)
        except LLMError:
            return provides.lower() in output.lower()

    def _compute_score(self, result: VerificationResult) -> float:
        """Compute a verification score from 0.0 to 1.0.

        Score = passed / total clauses. Empty contracts score 1.0.
        """
        total = (len(result.preconditions_met) + len(result.preconditions_failed)
                 + len(result.postconditions_met) + len(result.postconditions_failed)
                 + len(result.invariants_met) + len(result.invariants_failed)
                 + len(result.integration_ok) + len(result.integration_failed))
        if total == 0:
            return 1.0
        passed = (len(result.preconditions_met) + len(result.postconditions_met)
                  + len(result.invariants_met) + len(result.integration_ok))
        return round(passed / total, 2)

    def _format_contract(self, node: ComponentNode) -> str:
        """Format a node's interface contract as a human-readable string."""
        lines = []
        if node.interface.provides:
            lines.append("Provides: " + ", ".join(node.interface.provides))
        if node.interface.requires:
            lines.append("Requires: " + ", ".join(node.interface.requires))
        if node.interface.preconditions:
            lines.append("Preconditions: " + ", ".join(node.interface.preconditions))
        if node.interface.postconditions:
            lines.append("Postconditions: " + ", ".join(node.interface.postconditions))
        if node.interface.invariants:
            lines.append("Invariants: " + ", ".join(node.interface.invariants))
        return "\n".join(lines)
