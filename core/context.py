"""Token-Compiled Architecture (TCA) Context Manager.

Three-tier context system:
  Tier 1: Architecture Manifest (~150 tokens, always in context)
  Tier 2: Contract Surface (~50 tokens/component, loaded on demand)
  Tier 3: Implementation Body (loaded only when actively working on a component)

Usage:
    tca = TCAContextManager(tree)
    context = tca.get_context("component-id", previous_outputs)
"""

import logging
from typing import Optional

from .decomposer import CompositionTree

logger = logging.getLogger(__name__)


class TCAContextManager:
    """Three-tier context for component execution.

    Builds LLM prompt context by composing architecture manifest (Tier 1),
    interface contracts (Tier 2), and cached implementation bodies (Tier 3).
    """

    def __init__(self, tree: CompositionTree):
        """Initialize with a composition tree and pre-build the node lookup map."""
        self.tree = tree
        self._node_map = {n.id: n for n in tree.flatten()}
        self._impl_cache: dict[str, str] = {}
        self._active_component: Optional[str] = None

    def tier1_manifest(self) -> str:
        """Return the high-level architecture manifest (~150 tokens).

        Includes: system purpose, component count, execution order, token budget,
        and research direction if applicable.
        """
        lines = [
            f"System: {self.tree.problem_statement[:120]}",
            f"Architecture: {len(self.tree.flatten()) - 1} components across {int(self.tree.depth_level)} depth levels",
            f"Execution order: {' -> '.join(self.tree.execution_order)}",
            f"Total estimated tokens: {sum(n.estimated_tokens for n in self.tree.flatten())}",
        ]
        if self.tree.research_direction:
            lines.append(f"Research: {self.tree.research_direction[:100]}")
        return "\n".join(lines)

    def tier2_contracts(self, component_ids: list[str]) -> str:
        """Return interface contracts for the given component IDs.

        Each contract shows provides, requires, preconditions, postconditions,
        and invariants.
        """
        lines = []
        for cid in component_ids:
            node = self._node_map.get(cid)
            if node is None:
                continue
            lines.append(f"=== {node.name} ({node.id}) ===")
            if node.interface.provides:
                lines.append(f"  Provides: {', '.join(node.interface.provides)}")
            if node.interface.requires:
                lines.append(f"  Requires: {', '.join(node.interface.requires)}")
            if node.interface.preconditions:
                lines.append(f"  Pre: {', '.join(node.interface.preconditions)}")
            if node.interface.postconditions:
                lines.append(f"  Post: {', '.join(node.interface.postconditions)}")
            if node.interface.invariants:
                lines.append(f"  Inv: {', '.join(node.interface.invariants)}")
            lines.append("")
        return "\n".join(lines)

    def tier3_load(self, component_id: str) -> Optional[str]:
        """Load a previously stored implementation body for a component.

        Returns None if the component hasn't been implemented yet.
        """
        return self._impl_cache.get(component_id)

    def tier3_store(self, component_id: str, content: str):
        """Cache the implementation body for a component."""
        self._impl_cache[component_id] = content

    def get_context(self, component_id: str,
                    previous_outputs: dict[str, str]) -> str:
        """Assemble the full LLM context for executing a component.

        Combines:
        - Tier 1: Architecture manifest
        - Tier 2: This component's interface contract
        - Prerequisite outputs from upstream components
        - Previous implementation if re-executing
        """
        node = self._node_map.get(component_id)
        if node is None:
            return ""

        parts = []
        parts.append("=== ARCHITECTURE MANIFEST (Tier 1) ===")
        parts.append(self.tier1_manifest())
        parts.append("")

        parts.append("=== COMPONENT CONTRACT (Tier 2) ===")
        parts.append(self.tier2_contracts([component_id]))
        parts.append("")

        if node.interface.requires:
            parts.append("=== PREREQUISITE OUTPUTS ===")
            for req in node.interface.requires:
                provider_id = None
                provider_name = req
                for cid, cnode in self._node_map.items():
                    if req == cid or req in cnode.interface.provides:
                        provider_id = cid
                        provider_name = cnode.name
                        break
                if not provider_id:
                    req_lower = req.lower()
                    for cid, cnode in self._node_map.items():
                        if any(req_lower in p.lower() for p in cnode.interface.provides) or req_lower in cnode.name.lower():
                            provider_id = cid
                            provider_name = cnode.name
                            break
                            
                lookup_key = provider_id if provider_id else req
                prev_output = previous_outputs.get(lookup_key)
                if prev_output:
                    parts.append(f"From {provider_name} (providing '{req}'):")
                    parts.append(prev_output[:2000])
                    parts.append("")
            parts.append("")

        prev_impl = self._impl_cache.get(component_id)
        if prev_impl:
            parts.append("=== PREVIOUS IMPLEMENTATION ===")
            parts.append(prev_impl)
            parts.append("")

        self._active_component = component_id
        return "\n".join(parts)

    def get_neighbor_contracts(self, component_id: str) -> str:
        """Return contracts for all components that this one depends on."""
        node = self._node_map.get(component_id)
        if node is None:
            return ""

        neighbor_ids = []
        for req in node.interface.requires:
            found = False
            for cid, cnode in self._node_map.items():
                if req == cid or req in cnode.interface.provides:
                    neighbor_ids.append(cid)
                    found = True
                    break
            if not found:
                req_lower = req.lower()
                for cid, cnode in self._node_map.items():
                    if any(req_lower in p.lower() for p in cnode.interface.provides) or req_lower in cnode.name.lower():
                        neighbor_ids.append(cid)
                        break
        return self.tier2_contracts(neighbor_ids)

    def full_report(self) -> str:
        """Generate a complete report of all implemented components.

        Each component shows its name, ID, and the first 300 chars of its
        implementation body.
        """
        lines = []
        lines.append(self.tier1_manifest())
        lines.append("")

        for cid in self.tree.execution_order:
            if cid == "root":
                continue
            node = self._node_map.get(cid)
            if node is None:
                continue
            impl = self._impl_cache.get(cid, "[NOT IMPLEMENTED]")
            lines.append(f"--- {node.name} ({cid}) ---")
            if len(impl) > 300:
                lines.append(impl[:300] + "...")
            else:
                lines.append(impl)
            lines.append("")
        return "\n".join(lines)
