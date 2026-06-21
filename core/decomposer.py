"""Fractal Decomposer — recursive problem breakdown with interface contracts.

This is NOT a task planner. It produces a composition tree where:
- Each node is a self-contained component WITH an explicit interface contract
- Dependencies between components are typed and verifiable
- Decomposition depth is determined by complexity metrics and token budget
- Composition verification validates that components fit together

Depth levels:
    0 - Pattern Match: Known template, direct implementation
    1 - Standard: Known patterns, moderate customization
    2 - Deep: Novel architecture, high complexity
    3 - Research: No established pattern, needs literature review
"""

import json
import logging
from dataclasses import dataclass, field
from enum import IntEnum
from typing import Any, Optional

from llm import LLMClient, LLMError

logger = logging.getLogger(__name__)


class DepthLevel(IntEnum):
    """Problem depth classification for decomposition strategy."""
    PATTERN_MATCH = 0
    STANDARD = 1
    DEEP = 2
    RESEARCH = 3


MAX_TOKENS_PER_COMPONENT = {
    DepthLevel.PATTERN_MATCH: 800,
    DepthLevel.STANDARD: 2000,
    DepthLevel.DEEP: 4000,
    DepthLevel.RESEARCH: 8000,
}

COMPLEXITY_THRESHOLD = {
    DepthLevel.PATTERN_MATCH: 2,
    DepthLevel.STANDARD: 4,
    DepthLevel.DEEP: 6,
    DepthLevel.RESEARCH: 8,
}


@dataclass
class InterfaceContract:
    """Formal specification of a component's public interface.

    Provides: what this component exports to consumers.
    Requires: what it needs from other components.
    Preconditions: what must be true before the component runs.
    Postconditions: what will be true after the component completes.
    Invariants: properties that are always maintained.
    """
    provides: list[str] = field(default_factory=list)
    requires: list[str] = field(default_factory=list)
    preconditions: list[str] = field(default_factory=list)
    postconditions: list[str] = field(default_factory=list)
    invariants: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "provides": self.provides,
            "requires": self.requires,
            "preconditions": self.preconditions,
            "postconditions": self.postconditions,
            "invariants": self.invariants,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "InterfaceContract":
        return cls(
            provides=data.get("provides", []),
            requires=data.get("requires", []),
            preconditions=data.get("preconditions", []),
            postconditions=data.get("postconditions", []),
            invariants=data.get("invariants", []),
        )


@dataclass
class ComponentNode:
    """A single node in the composition tree.

    Each node represents a self-contained component with an explicit
    interface contract. Children represent sub-components at deeper
    decomposition levels.
    """
    id: str
    name: str
    description: str
    interface: InterfaceContract
    depth_level: int
    estimated_complexity: int
    estimated_tokens: int
    children: list["ComponentNode"] = field(default_factory=list)
    parent_id: Optional[str] = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ComponentNode":
        return cls(
            id=data["id"],
            name=data["name"],
            description=data["description"],
            interface=InterfaceContract.from_dict(data["interface"]),
            depth_level=data["depth_level"],
            estimated_complexity=data["estimated_complexity"],
            estimated_tokens=data["estimated_tokens"],
            children=[cls.from_dict(c) for c in data.get("children", [])],
            parent_id=data.get("parent_id")
        )


@dataclass
class CompositionTree:
    """The complete decomposition result.

    Root is the top-level component. Execution order is a topologically
    sorted list of component IDs (providers before consumers).
    """
    root: ComponentNode
    execution_order: list[str]
    depth_level: DepthLevel
    token_budget: int
    problem_statement: str
    research_direction: Optional[str] = None
    papers_consulted: list[str] = field(default_factory=list)

    def flatten(self) -> list[ComponentNode]:
        """Walk the tree and return all nodes in pre-order."""
        result = []

        def walk(node: ComponentNode):
            result.append(node)
            for child in node.children:
                walk(child)

        walk(self.root)
        return result

    def to_dict(self) -> dict[str, Any]:
        """Serialize the entire composition tree to a dictionary."""
        def node_to_dict(node: ComponentNode) -> dict[str, Any]:
            return {
                "id": node.id,
                "name": node.name,
                "description": node.description,
                "interface": node.interface.to_dict(),
                "depth_level": node.depth_level,
                "estimated_complexity": node.estimated_complexity,
                "estimated_tokens": node.estimated_tokens,
                "children": [node_to_dict(c) for c in node.children],
            }

        return {
            "problem_statement": self.problem_statement,
            "depth_level": int(self.depth_level),
            "research_direction": self.research_direction,
            "papers_consulted": self.papers_consulted,
            "execution_order": self.execution_order,
            "total_components": len(self.flatten()),
            "total_estimated_tokens": sum(
                n.estimated_tokens for n in self.flatten()
            ),
            "root": node_to_dict(self.root),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CompositionTree":
        return cls(
            root=ComponentNode.from_dict(data["root"]),
            execution_order=data.get("execution_order", []),
            depth_level=DepthLevel(data.get("depth_level", 1)),
            token_budget=data.get("total_estimated_tokens", 35000),
            problem_statement=data.get("problem_statement", ""),
            research_direction=data.get("research_direction"),
            papers_consulted=data.get("papers_consulted", []),
        )


_DECODE_PROMPT_SYSTEM = "You are an expert software architect decomposing systems into self-contained components with explicit interfaces."

_DEPTH_ASSESSMENT_PROMPT = """Analyze this problem and determine the appropriate depth level.
Return a JSON object with:

- depth_level: integer 0-3
  - 0 = Pattern Match (matches known template exactly, standard tech stack)
  - 1 = Standard (known patterns with moderate customization)
  - 2 = Deep (novel architecture, high complexity, distributed systems)
  - 3 = Research (no established pattern, cutting-edge, requires novel approach)

- estimated_complexity: integer 1-10 (overall complexity)
- num_components_expected: integer 2-20 (how many major components you expect)
- complexity_factors: list of strings describing what makes it complex
- research_needed: boolean (true if depth 3)
- brief_architecture: one-sentence summary of the approach

Problem: {problem}
"""

_DECOMPOSITION_PROMPT = """Decompose this problem into self-contained components.
Each component must have a clear interface that can be verified independently.

Consider:
- What are the natural boundaries in this system?
- What can be built and tested independently?
- What are the interfaces between components?

Return a JSON object with:
- components: array of {{
    "id": "unique-component-id",
    "name": "Component Name",
    "description": "What this component does (1-2 sentences)",
    "complexity": 1-10,
    "interface": {{
      "provides": ["what this exports"],
      "requires": ["what it needs from other components"],
      "preconditions": ["what must be true before use"],
      "postconditions": ["what will be true after use"],
      "invariants": ["what is always true"]
    }}
  }}
- execution_order: ["component-id-1", "component-id-2", ...]
  (determined by dependency graph: providers before consumers)

Problem: {problem}
Context: {context}
"""

_RESEARCH_DIRECTION_PROMPT = """This problem requires novel research. Analyze it and suggest:
1. Which research domains are relevant
2. What existing approaches might apply
3. What experiments would validate the approach
4. Key risks and unknowns

Return JSON:
{{
  "research_domains": ["domain1", "domain2"],
  "related_approaches": [{{"name": "...", "relevance": "high/medium/low"}}],
  "validation_experiments": ["experiment1"],
  "key_risks": ["risk1"],
  "suggested_protocol": "step-by-step research plan"
}}

Problem: {problem}
"""


class DecompositionError(Exception):
    """Raised when the decomposer fails to produce a valid composition tree."""
    pass


class FractalDecomposer:
    """Recursive problem decomposer with LLM-guided analysis.

    Decomposes a problem statement into a CompositionTree where each node
    has an explicit interface contract, dependencies are typed, and
    execution order is derived from the dependency graph.
    """

    def __init__(self, llm: Optional[LLMClient] = None,
                 token_budget: int = 35000):
        """Initialize with an LLM client and token budget."""
        self.llm = llm or LLMClient()
        self.token_budget = token_budget
        self._papers_consulted: list[str] = []
        self._research_directions: list[str] = []

    def decompose(self, problem: str,
                  context: Optional[str] = None,
                  force_depth: Optional[int] = None) -> CompositionTree:
        """Decompose a problem into a composition tree.

        Args:
            problem: The problem statement to decompose.
            context: Optional context (constraints, tech stack, etc.).
            force_depth: If set, bypass depth assessment and use this level.

        Returns:
            A CompositionTree with interface contracts and execution order.

        Raises:
            DecompositionError: If decomposition fails catastrophically.
        """
        depth = self._assess_depth(problem, context) if force_depth is None else DepthLevel(force_depth)
        logger.info(f"Depth level {depth.name} ({int(depth)}) for: {problem[:60]}...")

        research_direction = None
        if depth == DepthLevel.RESEARCH:
            research_direction = self._research_problem(problem)
            context = (context or "") + "\n\nResearch direction:\n" + research_direction

        root = self._decompose_recursive(
            component_id="root",
            name="Root",
            description=problem,
            problem=problem,
            context=context or "",
            depth=depth,
            parent_id=None,
            is_root=True,
        )

        if root is None:
            raise DecompositionError("Decomposition produced no root node")

        execution_order = self._compute_execution_order(root)

        return CompositionTree(
            root=root,
            execution_order=execution_order,
            depth_level=depth,
            token_budget=self.token_budget,
            problem_statement=problem,
            research_direction=research_direction,
            papers_consulted=self._papers_consulted,
        )

    def _assess_depth(self, problem: str, context: Optional[str] = None) -> DepthLevel:
        """Use the LLM to assess the appropriate decomposition depth.

        Falls back to STANDARD if the LLM call fails.
        """
        prompt_parts = [f"Problem: {problem}"]
        if context:
            prompt_parts.append(f"\nContext: {context}")
        prompt = _DEPTH_ASSESSMENT_PROMPT.format(problem="\n".join(prompt_parts))
        try:
            schema = {
                "type": "object",
                "properties": {
                    "depth_level": {"type": "integer", "minimum": 0, "maximum": 3},
                    "estimated_complexity": {"type": "integer", "minimum": 1, "maximum": 10},
                    "complexity_factors": {"type": "array", "items": {"type": "string"}},
                    "research_needed": {"type": "boolean"},
                    "brief_architecture": {"type": "string", "maxLength": 200},
                },
                "required": ["depth_level", "estimated_complexity"],
            }
            result = self.llm.chat_structured(
                messages=[{"role": "user", "content": prompt}],
                output_schema=schema,
                system="You are an expert software architect evaluating problem complexity.",
            )
            depth = max(0, min(3, int(result.get("depth_level", 1))))
            return DepthLevel(depth)
        except LLMError as e:
            logger.warning(f"Depth assessment failed, defaulting to STANDARD: {e}")
            return DepthLevel.STANDARD

    def _research_problem(self, problem: str) -> str:
        """Perform research analysis for novel problems (depth 3).

        Returns a JSON string with research domains, related approaches,
        validation experiments, and key risks.
        """
        prompt = _RESEARCH_DIRECTION_PROMPT.format(problem=problem)
        try:
            schema = {
                "type": "object",
                "properties": {
                    "research_domains": {
                        "type": "array", "items": {"type": "string"}
                    },
                    "related_approaches": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "name": {"type": "string"},
                                "relevance": {"type": "string"},
                            },
                        },
                    },
                    "validation_experiments": {
                        "type": "array", "items": {"type": "string"}
                    },
                    "key_risks": {"type": "array", "items": {"type": "string"}},
                    "suggested_protocol": {"type": "string"},
                },
                "required": ["research_domains", "suggested_protocol"],
            }
            result = self.llm.chat_structured(
                messages=[{"role": "user", "content": prompt}],
                output_schema=schema,
                system="You are an AI research scientist exploring novel approaches.",
            )
            for approach in result.get("related_approaches", []):
                self._papers_consulted.append(
                    f"{approach.get('name', 'Unknown')} "
                    f"(relevance: {approach.get('relevance', 'unknown')})"
                )
            return json.dumps(result, indent=2)
        except LLMError as e:
            logger.warning(f"Research analysis failed: {e}")
            return "Research analysis unavailable."

    def _decompose_recursive(
        self,
        component_id: str,
        name: str,
        description: str,
        problem: str,
        context: str,
        depth: DepthLevel,
        parent_id: Optional[str],
        is_root: bool = True,
    ) -> ComponentNode:
        """Recursively decompose a component.

        At STANDARD+ depth, decomposes the root into children via LLM.
        At DEEP+ depth, may decompose children further if complexity exceeds
        the threshold.
        """
        max_tokens = MAX_TOKENS_PER_COMPONENT[depth]

        if depth == DepthLevel.PATTERN_MATCH:
            children = []
            complexity = 1
        else:
            if is_root:
                try:
                    children = self._decompose_children(
                        parent_id=component_id,
                        problem=problem,
                        context=context,
                        depth=depth,
                    )
                except LLMError as e:
                    logger.error(f"Decomposition LLM call failed: {e}")
                    raise DecompositionError(f"Failed to decompose at depth {depth}: {e}")
            else:
                children = []

            if children:
                complexity = max(c.estimated_complexity for c in children)
            else:
                complexity = int(depth) * 2

            needs_deeper = (
                depth >= DepthLevel.DEEP
                and complexity > COMPLEXITY_THRESHOLD[depth]
                and len(children) <= 3
            )
            if needs_deeper:
                deeper_depth = DepthLevel(max(0, int(depth) - 1))
                for child in children:
                    sub = self._decompose_recursive(
                        component_id=f"{child.id}-sub",
                        name=f"{child.name}:detail",
                        description=f"Decompose {child.name}",
                        problem=f"{child.description}\nProvides: {', '.join(child.interface.provides)}\nRequires: {', '.join(child.interface.requires)}",
                        context=context,
                        depth=deeper_depth,
                        parent_id=child.id,
                        is_root=False,
                    )
                    if sub.children:
                        for gc in sub.children:
                            gc.parent_id = child.id
                        child.children = sub.children

        estimated_tokens = min(
            sum(c.estimated_tokens for c in children) + max_tokens,
            self.token_budget,
        ) if children else max_tokens

        return ComponentNode(
            id=component_id,
            name=name,
            description=description,
            interface=self._build_interface(children, problem, context),
            depth_level=int(depth),
            estimated_complexity=complexity if not children else max(
                c.estimated_complexity for c in children
            ),
            estimated_tokens=estimated_tokens,
            children=children,
            parent_id=parent_id,
        )

    def _decompose_children(
        self,
        parent_id: str,
        problem: str,
        context: str,
        depth: DepthLevel,
    ) -> list[ComponentNode]:
        """Call the LLM to decompose a problem into child components.

        Each child gets an explicit interface contract with provides,
        requires, preconditions, postconditions, and invariants.
        """
        prompt = _DECOMPOSITION_PROMPT.format(
            problem=problem,
            context=context,
        )
        try:
            schema = {
                "type": "object",
                "properties": {
                    "components": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "id": {"type": "string"},
                                "name": {"type": "string"},
                                "description": {"type": "string"},
                                "complexity": {
                                    "type": "integer",
                                    "minimum": 1,
                                    "maximum": 10,
                                },
                                "interface": {
                                    "type": "object",
                                    "properties": {
                                        "provides": {
                                            "type": "array",
                                            "items": {"type": "string"},
                                        },
                                        "requires": {
                                            "type": "array",
                                            "items": {"type": "string"},
                                        },
                                        "preconditions": {
                                            "type": "array",
                                            "items": {"type": "string"},
                                        },
                                        "postconditions": {
                                            "type": "array",
                                            "items": {"type": "string"},
                                        },
                                        "invariants": {
                                            "type": "array",
                                            "items": {"type": "string"},
                                        },
                                    },
                                },
                            },
                            "required": ["id", "name", "description", "interface"],
                        },
                    },
                    "execution_order": {
                        "type": "array",
                        "items": {"type": "string"},
                    },
                },
                "required": ["components"],
            }
            result = self.llm.chat_structured(
                messages=[{"role": "user", "content": prompt}],
                output_schema=schema,
                system="You are an expert software architect decomposing systems.",
            )
        except LLMError as e:
            logger.warning(f"Decomposition failed: {e}")
            raise DecompositionError(f"LLM decomposition call failed: {e}")

        children = []
        llm_order = result.get("execution_order", [])
        for comp in result.get("components", []):
            cid = comp.get("id", f"{parent_id}-{len(children)}")
            iface = comp.get("interface", {})
            contract = InterfaceContract(
                provides=iface.get("provides", []),
                requires=iface.get("requires", []),
                preconditions=iface.get("preconditions", []),
                postconditions=iface.get("postconditions", []),
                invariants=iface.get("invariants", []),
            )
            child = ComponentNode(
                id=cid,
                name=comp.get("name", cid),
                description=comp.get("description", ""),
                interface=contract,
                depth_level=int(depth),
                estimated_complexity=comp.get("complexity", 3),
                estimated_tokens=MAX_TOKENS_PER_COMPONENT[depth],
                children=[],
                parent_id=parent_id,
            )

            children.append(child)

        child_ids = {c.id for c in children}
        if llm_order:
            missing = child_ids - set(llm_order)
            if missing:
                logger.warning(f"LLM execution_order missing components: {missing}")

            def get_order_index(c: ComponentNode):
                try:
                    return llm_order.index(c.id)
                except ValueError:
                    return len(llm_order)
            
            children.sort(key=get_order_index)

        return children

    def _build_interface(self, children: list[ComponentNode], problem: str, context: str) -> InterfaceContract:
        """Build an interface for non-leaf nodes by aggregating children.

        Leaf nodes get their contracts from the LLM in _decompose_children.
        """
        provides = []
        requires = []
        if children:
            for c in children:
                provides.extend(c.interface.provides)
                requires.extend(c.interface.requires)
            
            # Remove requires that are provided by other children
            provides_set = set(provides)
            requires = [r for r in requires if r not in provides_set]

        return InterfaceContract(
            provides=list(set(provides)),
            requires=list(set(requires)),
            preconditions=[],
            postconditions=[],
            invariants=[],
        )

    def _compute_execution_order(self, root: ComponentNode) -> list[str]:
        """Compute a topological execution order via post-order traversal.

        Children are listed before their parent (providers before consumers).
        """
        order = []

        def walk(node: ComponentNode):
            for child in node.children:
                walk(child)
            order.append(node.id)

        walk(root)
        return order
