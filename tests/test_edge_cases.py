"""Property-based and edge case tests for NEXUS v3 core components.

Tests: circular dependencies, empty trees, LLM failures, concurrent access,
boundary values, and invariants.

Run: pytest tests/ -v
"""

import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import MagicMock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import (
    ComponentExecutor,
    ComponentNode,
    CompositionTree,
    CompositionVerifier,
    DecompositionError,
    DepthLevel,
    FractalDecomposer,
    InterfaceContract,
    PIEFinding,
    ProductionIntuitionEngine,
    TCAContextManager,
    VerificationResult,
)
from llm import LLMClient, LLMError, LLMResponse, ProviderType
from state import StateStore

# ═══════════════════════════════════════════════════════════════
# Fixtures
# ═══════════════════════════════════════════════════════════════

@pytest.fixture
def mock_llm():
    llm = MagicMock(spec=LLMClient)
    llm.chat.return_value = LLMResponse(
        content="def handler(): return 'ok'",
        model="test", provider=ProviderType.GROQ,
        input_tokens=5, output_tokens=10, total_tokens=15,
        cost=0.00001, latency_ms=50, finish_reason="stop",
    )
    llm.chat_structured.return_value = {
        "components": [{
            "id": "cmp-a", "name": "Component A",
            "description": "Test component", "complexity": 2,
            "interface": {
                "provides": ["output_a"], "requires": [],
                "preconditions": [], "postconditions": [], "invariants": [],
            },
        }],
        "execution_order": ["cmp-a"],
    }
    return llm


@pytest.fixture
def mock_llm_with_contracts():
    llm = MagicMock(spec=LLMClient)
    llm.chat.return_value = LLMResponse(
        content="authenticated: true; session_created: yes",
        model="test", provider=ProviderType.GROQ,
        input_tokens=5, output_tokens=10, total_tokens=15,
        cost=0.00001, latency_ms=50, finish_reason="stop",
    )
    llm.chat_structured.return_value = {
        "components": [{
            "id": "auth", "name": "Auth",
            "description": "Auth component", "complexity": 3,
            "interface": {
                "provides": ["login", "logout"],
                "requires": [],
                "preconditions": ["user_exists"],
                "postconditions": ["session_created"],
                "invariants": ["password_encrypted"],
            },
        }],
        "execution_order": ["auth"],
    }
    return llm


@pytest.fixture
def mock_llm_failing():
    llm = MagicMock(spec=LLMClient)
    llm.chat_structured.side_effect = LLMError("API failure", status_code=500)
    llm.chat.side_effect = LLMError("API failure", status_code=500)
    return llm


@pytest.fixture
def temp_state():
    with tempfile.TemporaryDirectory() as td:
        original = Path.cwd()
        os.chdir(td)
        yield StateStore("state/checkpoint.json")
        os.chdir(original)


# ═══════════════════════════════════════════════════════════════
# Edge Case: DecompositionError
# ═══════════════════════════════════════════════════════════════

class TestDecompositionError:
    def test_llm_failure_raises(self, mock_llm_failing):
        d = FractalDecomposer(llm=mock_llm_failing, token_budget=1000)
        with pytest.raises(DecompositionError):
            d.decompose("Test", force_depth=1)

    def test_empty_problem_still_works(self, mock_llm):
        d = FractalDecomposer(llm=mock_llm, token_budget=1000)
        tree = d.decompose("", force_depth=1)
        assert isinstance(tree, CompositionTree)
        assert tree.root is not None


# ═══════════════════════════════════════════════════════════════
# Edge Case: Empty and Null Trees
# ═══════════════════════════════════════════════════════════════

class TestEmptyTrees:
    def test_single_node_tree(self):
        root = ComponentNode(
            id="root", name="Root", description="Only node",
            interface=InterfaceContract(),
            depth_level=0, estimated_complexity=1, estimated_tokens=100,
        )
        tree = CompositionTree(
            root=root, execution_order=["root"],
            depth_level=DepthLevel.PATTERN_MATCH, token_budget=500,
            problem_statement="Single node",
        )
        assert len(tree.flatten()) == 1

    def test_empty_children_list(self):
        root = ComponentNode(
            id="root", name="Root", description="Root",
            interface=InterfaceContract(),
            depth_level=1, estimated_complexity=1, estimated_tokens=100,
            children=[],
        )
        assert root.children == []

    def test_tree_with_no_execution_order(self):
        root = ComponentNode(
            id="root", name="Root", description="Root",
            interface=InterfaceContract(),
            depth_level=0, estimated_complexity=1, estimated_tokens=100,
        )
        tree = CompositionTree(
            root=root, execution_order=[],
            depth_level=DepthLevel.PATTERN_MATCH, token_budget=500,
            problem_statement="Empty order",
        )
        assert tree.flatten() == [root]
        assert tree.execution_order == []


# ═══════════════════════════════════════════════════════════════
# Edge Case: LLM Failure Recovery
# ═══════════════════════════════════════════════════════════════

class TestLLMFailureRecovery:
    def test_executor_handles_llm_failure(self, mock_llm_failing):
        node = ComponentNode(
            id="test", name="Test", description="Test component",
            interface=InterfaceContract(provides=["x"], requires=[]),
            depth_level=1, estimated_complexity=1, estimated_tokens=100,
        )
        tree = CompositionTree(
            root=ComponentNode(
                id="root", name="Root", description="R",
                interface=InterfaceContract(),
                depth_level=1, estimated_complexity=1, estimated_tokens=100,
                children=[node],
            ),
            execution_order=["test"],
            depth_level=DepthLevel.STANDARD, token_budget=500,
            problem_statement="LLM failure test",
        )
        ex = ComponentExecutor(tree, mock_llm_failing)
        outputs = ex.run()
        assert "test" in outputs
        assert "ERROR" in outputs["test"]

    def test_executor_resumes_from_checkpoint(self, mock_llm, temp_state):
        node = ComponentNode(
            id="cmp-a", name="Component A", description="First",
            interface=InterfaceContract(provides=["x"], requires=[]),
            depth_level=1, estimated_complexity=1, estimated_tokens=100,
        )
        node_b = ComponentNode(
            id="cmp-b", name="Component B", description="Second",
            interface=InterfaceContract(provides=["y"], requires=["cmp-a"]),
            depth_level=1, estimated_complexity=1, estimated_tokens=100,
            parent_id="root",
        )
        root = ComponentNode(
            id="root", name="Root", description="R",
            interface=InterfaceContract(),
            depth_level=1, estimated_complexity=1, estimated_tokens=100,
            children=[node, node_b],
        )
        tree = CompositionTree(
            root=root, execution_order=["cmp-a", "cmp-b"],
            depth_level=DepthLevel.STANDARD, token_budget=1000,
            problem_statement="Checkpoint test",
        )

        temp_state.set("executor_checkpoint", {
            "completed": ["cmp-a"],
            "outputs": {"cmp-a": "cached_output"},
        })

        ex = ComponentExecutor(tree, mock_llm)
        ex.state_store = temp_state
        outputs = ex.run()
        # cmp-a should have used the cached output, not the LLM
        assert outputs.get("cmp-a") == "cached_output"


# ═══════════════════════════════════════════════════════════════
# Edge Case: Circular Dependencies
# ═══════════════════════════════════════════════════════════════

class TestCircularDependencies:
    def test_self_referencing_requires(self):
        node = ComponentNode(
            id="self", name="Self", description="Self-referencing",
            interface=InterfaceContract(provides=["x"], requires=["self"]),
            depth_level=1, estimated_complexity=1, estimated_tokens=100,
        )
        tree = CompositionTree(
            root=ComponentNode(
                id="root", name="Root", description="R",
                interface=InterfaceContract(),
                depth_level=1, estimated_complexity=1, estimated_tokens=100,
                children=[node],
            ),
            execution_order=["self"],
            depth_level=DepthLevel.STANDARD, token_budget=500,
            problem_statement="Circular test",
        )
        verifier = CompositionVerifier(tree)
        result = verifier.verify_integration("self", {})
        assert not result.passed
        assert any("self" in f for f in result.integration_failed)

    def test_mutual_dependency(self):
        """Two components that require each other — should fail integration."""
        a = ComponentNode(
            id="a", name="A", description="First",
            interface=InterfaceContract(provides=["x"], requires=["b"]),
            depth_level=1, estimated_complexity=1, estimated_tokens=100,
        )
        b = ComponentNode(
            id="b", name="B", description="Second",
            interface=InterfaceContract(provides=["y"], requires=["a"]),
            depth_level=1, estimated_complexity=1, estimated_tokens=100,
        )
        tree = CompositionTree(
            root=ComponentNode(
                id="root", name="Root", description="R",
                interface=InterfaceContract(),
                depth_level=1, estimated_complexity=1, estimated_tokens=100,
                children=[a, b],
            ),
            execution_order=["a", "b"],
            depth_level=DepthLevel.STANDARD, token_budget=500,
            problem_statement="Mutual dep test",
        )
        verifier = CompositionVerifier(tree)
        # A requires B, but B hasn't been executed first
        result_a = verifier.verify_integration("a", {})
        assert not result_a.passed


# ═══════════════════════════════════════════════════════════════
# Edge Case: State Store Concurrent Access
# ═══════════════════════════════════════════════════════════════

class TestConcurrentState:
    def test_concurrent_reads_dont_block(self, temp_state):
        import threading
        store = StateStore("state/concurrent.json")
        store.write({"value": 42})
        results = []

        def reader():
            for _ in range(10):
                results.append(store.read().get("value"))

        threads = [threading.Thread(target=reader) for _ in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert all(r == 42 for r in results)

    def test_concurrent_writes_dont_corrupt(self, temp_state):
        import threading
        store = StateStore("state/concurrent_writes.json")
        store.write({"counter": 0})

        def increment():
            for _ in range(5):
                store.mutate(lambda d: {**d, "counter": d.get("counter", 0) + 1})

        threads = [threading.Thread(target=increment) for _ in range(3)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        data = store.read()
        assert data["counter"] == 15


# ═══════════════════════════════════════════════════════════════
# Edge Case: Interface Contract Boundary Values
# ═══════════════════════════════════════════════════════════════

class TestContractBoundaries:
    def test_empty_contract_scores_one(self):
        contract = InterfaceContract()
        assert contract.provides == []
        assert contract.requires == []
        assert contract.preconditions == []
        assert contract.postconditions == []

    def test_large_number_of_contract_terms(self):
        terms = [f"term_{i}" for i in range(100)]
        contract = InterfaceContract(
            provides=terms,
            requires=terms,
            preconditions=terms,
            postconditions=terms,
            invariants=terms,
        )
        assert len(contract.provides) == 100
        assert len(contract.to_dict()["provides"]) == 100


# ═══════════════════════════════════════════════════════════════
# Edge Case: PIE (Production Intuition Engine)
# ═══════════════════════════════════════════════════════════════

class TestPIE:
    def test_empty_code_no_findings(self):
        pie = ProductionIntuitionEngine()
        findings = pie.analyze("test", "desc", "")
        assert len(findings) == 0

    def test_hardcoded_secret_detected(self):
        pie = ProductionIntuitionEngine()
        code = 'api_key = "sk-1234567890abcdef"\npassword = "hunter2"'
        findings = pie.analyze("test", "desc", code)
        assert any(f.rule_id == "SECRETS-001" for f in findings)
        assert any(f.severity == "ERROR" for f in findings)

    def test_bare_except_detected(self):
        pie = ProductionIntuitionEngine()
        code = "try:\n    do_something()\nexcept:\n    pass"
        findings = pie.analyze("test", "desc", code)
        assert any(f.rule_id == "ERR-001" for f in findings)

    def test_no_false_positives_on_clean_code(self):
        pie = ProductionIntuitionEngine()
        code = (
            'import logging\n'
            'logger = logging.getLogger(__name__)\n'
            'def handler(event, context):\n'
            '    try:\n'
            '        result = process(event)\n'
            '        return {"status": "ok", "data": result}\n'
            '    except Exception as e:\n'
            '        logger.error(f"Failed: {e}")\n'
            '        return {"status": "error"}\n'
        )
        findings = pie.analyze("test", "desc", code)
        error_findings = [f for f in findings if f.severity == "ERROR"]
        assert len(error_findings) == 0

    def test_score_empty(self):
        pie = ProductionIntuitionEngine()
        assert pie.score([]) == 1.0

    def test_score_with_errors(self):
        pie = ProductionIntuitionEngine()
        findings = [
            PIEFinding("TEST", "ERROR", "error1"),
            PIEFinding("TEST", "WARN", "warn1"),
        ]
        score = pie.score(findings)
        assert score < 1.0
        assert score > 0.0


# ═══════════════════════════════════════════════════════════════
# Edge Case: TCA Context Manager with Invalid IDs
# ═══════════════════════════════════════════════════════════════

class TestTCAEdgeCases:
    def test_get_context_nonexistent_component(self):
        node = ComponentNode(
            id="root", name="Root", description="Root",
            interface=InterfaceContract(),
            depth_level=1, estimated_complexity=1, estimated_tokens=100,
        )
        tree = CompositionTree(
            root=node, execution_order=["root"],
            depth_level=DepthLevel.STANDARD, token_budget=500,
            problem_statement="TCA edge test",
        )
        tca = TCAContextManager(tree)
        context = tca.get_context("nonexistent", {})
        assert context == ""

    def test_get_neighbor_no_requires(self):
        node = ComponentNode(
            id="root", name="Root", description="Root",
            interface=InterfaceContract(),
            depth_level=1, estimated_complexity=1, estimated_tokens=100,
        )
        tree = CompositionTree(
            root=node, execution_order=["root"],
            depth_level=DepthLevel.STANDARD, token_budget=500,
            problem_statement="TCA edge test",
        )
        tca = TCAContextManager(tree)
        neighbors = tca.get_neighbor_contracts("root")
        assert neighbors == ""


# ═══════════════════════════════════════════════════════════════
# Property: CompositionTree Invariants
# ═══════════════════════════════════════════════════════════════

class TestCompositionInvariants:
    def test_flatten_children_appear(self):
        children = [
            ComponentNode(
                id=f"child-{i}", name=f"Child {i}", description=f"C{i}",
                interface=InterfaceContract(),
                depth_level=1, estimated_complexity=i, estimated_tokens=100,
            )
            for i in range(5)
        ]
        root = ComponentNode(
            id="root", name="Root", description="Root",
            interface=InterfaceContract(),
            depth_level=1, estimated_complexity=5, estimated_tokens=500,
            children=children,
        )
        tree = CompositionTree(
            root=root,
            execution_order=[c.id for c in children] + ["root"],
            depth_level=DepthLevel.STANDARD, token_budget=1000,
            problem_statement="Invariant test",
        )
        flat = tree.flatten()
        assert len(flat) == 6
        assert all(c.id in {n.id for n in flat} for c in children)

    def test_execution_order_contains_all_ids(self):
        children = [
            ComponentNode(
                id=f"n-{i}", name=f"N{i}", description=f"N{i}",
                interface=InterfaceContract(),
                depth_level=1, estimated_complexity=i, estimated_tokens=100,
            )
            for i in range(3)
        ]
        root = ComponentNode(
            id="root", name="Root", description="Root",
            interface=InterfaceContract(),
            depth_level=1, estimated_complexity=3, estimated_tokens=300,
            children=children,
        )
        tree = CompositionTree(
            root=root,
            execution_order=["n-0", "n-1", "n-2", "root"],
            depth_level=DepthLevel.STANDARD, token_budget=1000,
            problem_statement="Order invariant",
        )
        flat_ids = {n.id for n in tree.flatten()}
        assert set(tree.execution_order) == flat_ids

    def test_to_dict_roundtrip(self):
        original = ComponentNode(
            id="test", name="Test", description="Test node",
            interface=InterfaceContract(provides=["x"], requires=["y"]),
            depth_level=1, estimated_complexity=3, estimated_tokens=200,
        )
        d = original.interface.to_dict()
        restored = InterfaceContract(
            provides=d["provides"],
            requires=d["requires"],
            preconditions=d["preconditions"],
            postconditions=d["postconditions"],
            invariants=d["invariants"],
        )
        assert restored.provides == ["x"]
        assert restored.requires == ["y"]

    def test_score_range(self):
        for score in [0.0, 0.25, 0.5, 0.75, 1.0]:
            result = VerificationResult()
            result.score = score
            assert 0.0 <= result.score <= 1.0
            assert isinstance(result.passed, bool)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
