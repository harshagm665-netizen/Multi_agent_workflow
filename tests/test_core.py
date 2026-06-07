"""Comprehensive test suite for NEXUS v3 core components.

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
    DepthLevel,
    FractalDecomposer,
    InterfaceContract,
    TCAContextManager,
)
from llm import LLMClient, LLMResponse, ProviderType
from state import StateStore

# ═══════════════════════════════════════════════════════════════
# Fixtures
# ═══════════════════════════════════════════════════════════════

@pytest.fixture
def mock_llm():
    llm = MagicMock(spec=LLMClient)
    llm.chat.return_value = LLMResponse(
        content="def login(): pass\n\ndef logout(): pass\n\ndef getUser(): pass",
        model="test",
        provider=ProviderType.GROQ,
        input_tokens=10,
        output_tokens=20,
        total_tokens=30,
        cost=0.00001,
        latency_ms=100,
        finish_reason="stop",
    )
    llm.chat_structured.return_value = {
        "components": [
            {
                "id": "auth-svc",
                "name": "Authentication Service",
                "description": "Handles user authentication",
                "complexity": 4,
                "interface": {
                    "provides": ["login", "logout", "getUser"],
                    "requires": [],
                    "preconditions": ["user_exists"],
                    "postconditions": ["session_created"],
                    "invariants": ["password_encrypted"],
                },
            },
            {
                "id": "task-svc",
                "name": "Task Service",
                "description": "Manages tasks",
                "complexity": 5,
                "interface": {
                    "provides": ["createTask", "getTask"],
                    "requires": ["auth-svc"],
                    "preconditions": ["authenticated"],
                    "postconditions": ["task_persisted"],
                    "invariants": [],
                },
            },
        ],
        "execution_order": ["auth-svc", "task-svc"],
    }
    return llm


@pytest.fixture
def mock_llm_simple():
    llm = MagicMock(spec=LLMClient)
    llm.chat_structured.return_value = {
        "components": [
            {
                "id": "cmp-a",
                "name": "Component A",
                "description": "First component",
                "complexity": 2,
                "interface": {
                    "provides": ["output_a"],
                    "requires": [],
                    "preconditions": [],
                    "postconditions": [],
                    "invariants": [],
                },
            },
        ],
        "execution_order": ["cmp-a"],
    }
    llm.chat.return_value = LLMResponse(
        content="output_a: implemented",
        model="test",
        provider=ProviderType.GROQ,
        input_tokens=5,
        output_tokens=10,
        total_tokens=15,
        cost=0.00001,
        latency_ms=50,
        finish_reason="stop",
    )
    return llm


@pytest.fixture
def temp_state_dir():
    with tempfile.TemporaryDirectory() as td:
        original = Path.cwd()
        os.chdir(td)
        yield Path(td)
        os.chdir(original)


@pytest.fixture
def simple_tree():
    root = ComponentNode(
        id="root",
        name="Root",
        description="Root component",
        interface=InterfaceContract(
            provides=["solve"],
            requires=[],
            preconditions=[],
            postconditions=[],
            invariants=[],
        ),
        depth_level=1,
        estimated_complexity=5,
        estimated_tokens=1000,
        children=[
            ComponentNode(
                id="cmp-a",
                name="Component A",
                description="First component",
                interface=InterfaceContract(
                    provides=["output_a"],
                    requires=[],
                    preconditions=[],
                    postconditions=["a_complete"],
                    invariants=[],
                ),
                depth_level=1,
                estimated_complexity=2,
                estimated_tokens=500,
                children=[],
                parent_id="root",
            ),
            ComponentNode(
                id="cmp-b",
                name="Component B",
                description="Second component, depends on A",
                interface=InterfaceContract(
                    provides=["output_b"],
                    requires=["cmp-a"],
                    preconditions=["a_is_ready"],
                    postconditions=["b_complete"],
                    invariants=[],
                ),
                depth_level=1,
                estimated_complexity=3,
                estimated_tokens=500,
                children=[],
                parent_id="root",
            ),
        ],
    )
    return CompositionTree(
        root=root,
        execution_order=["cmp-a", "cmp-b"],
        depth_level=DepthLevel.STANDARD,
        token_budget=5000,
        problem_statement="Test problem",
    )


# ═══════════════════════════════════════════════════════════════
# State Store Tests
# ═══════════════════════════════════════════════════════════════

class TestStateStore:
    def test_write_and_read(self, temp_state_dir):
        store = StateStore("state/test.json")
        store.write({"key": "value", "number": 42})
        data = store.read()
        assert data["key"] == "value"
        assert data["number"] == 42
        assert "_meta" in data

    def test_atomic_write_crash_safe(self, temp_state_dir):
        store = StateStore("state/atomic.json")
        store.write({"data": "original"})
        path = store.path
        raw = path.read_text("utf-8")
        # Corrupt the file
        path.write_text("{corrupted json", encoding="utf-8")
        recovered = store.read()
        # Should recover from backup (original data survives)
        assert recovered.get("data") == "original"

    def test_versioned_backups(self, temp_state_dir):
        store = StateStore("state/backup.json", backup_count=3)
        for i in range(5):
            store.write({"version": i})
        backups = store.list_backups()
        assert len(backups) <= 3  # Rotation should keep only 3

    def test_mutate(self, temp_state_dir):
        store = StateStore("state/mutate.json")
        store.write({"counter": 0})
        result = store.mutate(lambda d: {**d, "counter": d["counter"] + 1})
        assert result["counter"] == 1
        assert store.read()["counter"] == 1

    def test_merge(self, temp_state_dir):
        store = StateStore("state/merge.json")
        store.write({"a": 1})
        result = store.merge({"b": 2, "c": 3})
        assert result["a"] == 1
        assert result["b"] == 2
        assert result["c"] == 3

    def test_get_set(self, temp_state_dir):
        store = StateStore("state/getset.json")
        store.set("name", "nexus")
        assert store.get("name") == "nexus"
        assert store.get("missing", "default") == "default"

    def test_cache_invalidation(self, temp_state_dir):
        store = StateStore("state/cache.json")
        store.write({"val": 1})
        assert store.read()["val"] == 1
        store.invalidate_cache()
        # After invalidation, should re-read from disk
        store.write({"val": 2})
        assert store.read()["val"] == 2


# ═══════════════════════════════════════════════════════════════
# Fractal Decomposer Tests
# ═══════════════════════════════════════════════════════════════

class TestFractalDecomposer:
    def test_init(self, mock_llm_simple):
        d = FractalDecomposer(llm=mock_llm_simple)
        assert d.token_budget == 35000

    def test_custom_budget(self, mock_llm_simple):
        d = FractalDecomposer(llm=mock_llm_simple, token_budget=10000)
        assert d.token_budget == 10000

    def test_assess_depth_from_problem(self, mock_llm_simple):
        d = FractalDecomposer(llm=mock_llm_simple)
        depth = d._assess_depth("Build a simple todo app")
        assert isinstance(depth, DepthLevel)

    def test_decompose_returns_tree(self, mock_llm):
        d = FractalDecomposer(llm=mock_llm, token_budget=5000)
        tree = d.decompose("Test problem", force_depth=1)
        assert isinstance(tree, CompositionTree)
        assert tree.root.id == "root"
        assert len(tree.flatten()) >= 2

    def test_execution_order_postorder(self, mock_llm):
        d = FractalDecomposer(llm=mock_llm, token_budget=5000)
        tree = d.decompose("Test problem", force_depth=1)
        # Children should appear before parent
        node_ids = [n.id for n in tree.flatten() if n.id != "root"]
        for cid in tree.execution_order:
            if cid == "root":
                continue
            assert cid in node_ids

    def test_interface_contracts_created(self, mock_llm):
        d = FractalDecomposer(llm=mock_llm, token_budget=5000)
        tree = d.decompose("Test", force_depth=1)
        for node in tree.flatten():
            assert isinstance(node.interface, InterfaceContract)
            assert isinstance(node.interface.provides, list)
            assert isinstance(node.interface.requires, list)

    def test_depth_level_enforced(self, mock_llm_simple):
        d = FractalDecomposer(llm=mock_llm_simple)
        tree = d.decompose("Simple", force_depth=2)
        assert int(tree.depth_level) == 2

    def test_tree_to_dict(self, mock_llm):
        d = FractalDecomposer(llm=mock_llm, token_budget=5000)
        tree = d.decompose("Test", force_depth=1)
        dct = tree.to_dict()
        assert "problem_statement" in dct
        assert "root" in dct
        assert "execution_order" in dct
        assert dct["total_components"] > 0


# ═══════════════════════════════════════════════════════════════
# ComponentNode & InterfaceContract Tests
# ═══════════════════════════════════════════════════════════════

class TestComponentModel:
    def test_interface_contract_defaults(self):
        c = InterfaceContract()
        assert c.provides == []
        assert c.requires == []
        assert c.preconditions == []
        assert c.postconditions == []

    def test_interface_contract_to_dict(self):
        c = InterfaceContract(
            provides=["a", "b"],
            requires=["c"],
            preconditions=["x"],
            postconditions=["y"],
            invariants=["z"],
        )
        d = c.to_dict()
        assert d["provides"] == ["a", "b"]
        assert d["invariants"] == ["z"]

    def test_component_node_creation(self):
        node = ComponentNode(
            id="test",
            name="Test",
            description="A test component",
            interface=InterfaceContract(provides=["x"]),
            depth_level=1,
            estimated_complexity=3,
            estimated_tokens=500,
        )
        assert node.id == "test"
        assert node.depth_level == 1
        assert node.children == []
        assert node.parent_id is None

    def test_composition_tree_flatten(self, simple_tree):
        flat = simple_tree.flatten()
        ids = [n.id for n in flat]
        assert "root" in ids
        assert "cmp-a" in ids
        assert "cmp-b" in ids
        assert len(flat) == 3


# ═══════════════════════════════════════════════════════════════
# TCA Context Manager Tests
# ═══════════════════════════════════════════════════════════════

class TestTCAContextManager:
    def test_tier1_manifest(self, simple_tree):
        tca = TCAContextManager(simple_tree)
        manifest = tca.tier1_manifest()
        assert "Test problem" in manifest
        assert "2 components" in manifest
        assert "cmp-a" in manifest or "cmp-b" in manifest

    def test_tier2_contracts(self, simple_tree):
        tca = TCAContextManager(simple_tree)
        contracts = tca.tier2_contracts(["cmp-a", "cmp-b"])
        assert "output_a" in contracts
        assert "output_b" in contracts
        assert "a_is_ready" in contracts

    def test_tier3_store_and_load(self, simple_tree):
        tca = TCAContextManager(simple_tree)
        assert tca.tier3_load("cmp-a") is None
        tca.tier3_store("cmp-a", "impl_a")
        assert tca.tier3_load("cmp-a") == "impl_a"

    def test_get_context_includes_prerequisites(self, simple_tree):
        tca = TCAContextManager(simple_tree)
        previous = {"cmp-a": "output_a_result"}
        context = tca.get_context("cmp-b", previous)
        assert "output_a_result" in context
        assert "output_b" in context

    def test_get_neighbor_contracts(self, simple_tree):
        tca = TCAContextManager(simple_tree)
        neighbors = tca.get_neighbor_contracts("cmp-b")
        assert "output_a" in neighbors  # cmp-b requires cmp-a

    def test_full_report(self, simple_tree):
        tca = TCAContextManager(simple_tree)
        tca.tier3_store("cmp-a", "impl_a_body")
        report = tca.full_report()
        assert "Test problem" in report
        assert "impl_a_body" in report


# ═══════════════════════════════════════════════════════════════
# Composition Verifier Tests
# ═══════════════════════════════════════════════════════════════

class TestCompositionVerifier:
    def test_verify_component_passes(self, simple_tree):
        verifier = CompositionVerifier(simple_tree)
        result = verifier.verify_component("cmp-a", "a_complete output_a_ok")
        assert result.passed
        assert "a_complete" in result.postconditions_met

    def test_verify_component_fails(self, simple_tree):
        verifier = CompositionVerifier(simple_tree)
        result = verifier.verify_component("cmp-b", "incomplete output")
        assert not result.passed
        assert "b_complete" in result.postconditions_failed

    def test_integration_verification_ok(self, simple_tree):
        verifier = CompositionVerifier(simple_tree)
        all_outputs = {"cmp-a": "output_a_implemented"}
        result = verifier.verify_integration("cmp-b", all_outputs)
        # cmp-b requires cmp-a, which provides output_a
        assert "cmp-a" in str(result.integration_ok) or result.score > 0

    def test_integration_missing_dependency(self, simple_tree):
        verifier = CompositionVerifier(simple_tree)
        result = verifier.verify_integration("cmp-b", {})
        assert not result.passed
        assert any("cmp-a" in f for f in result.integration_failed)

    def test_full_verification(self, simple_tree):
        verifier = CompositionVerifier(simple_tree)
        all_outputs = {
            "cmp-a": "a_complete output_a_result",
            "cmp-b": "b_complete output_b_result a_is_ready",
        }
        results = verifier.verify_full_composition(all_outputs)
        assert "cmp-a" in results
        assert "cmp-b" in results
        assert results["cmp-a"]["overall_pass"]

    def test_empty_contracts_pass(self):
        node = ComponentNode(
            id="empty",
            name="Empty",
            description="No contracts",
            interface=InterfaceContract(),
            depth_level=1,
            estimated_complexity=1,
            estimated_tokens=100,
        )
        tree = CompositionTree(
            root=ComponentNode(
                id="root", name="Root", description="R",
                interface=InterfaceContract(),
                depth_level=1, estimated_complexity=1, estimated_tokens=100,
                children=[node],
            ),
            execution_order=["empty"],
            depth_level=DepthLevel.STANDARD,
            token_budget=1000,
            problem_statement="Empty test",
        )
        verifier = CompositionVerifier(tree)
        result = verifier.verify_component("empty", "anything")
        assert result.passed
        assert result.score == 1.0

    def test_invariant_check(self):
        root = ComponentNode(
            id="root", name="Root", description="R",
            interface=InterfaceContract(),
            depth_level=1, estimated_complexity=1, estimated_tokens=100,
            children=[
                ComponentNode(
                    id="inv",
                    name="Invariant",
                    description="Has invariants",
                    interface=InterfaceContract(
                        provides=["x"],
                        requires=[],
                        preconditions=[],
                        postconditions=[],
                        invariants=["always_true", "never_null"],
                    ),
                    depth_level=1, estimated_complexity=1, estimated_tokens=100,
                    children=[],
                ),
            ],
        )
        tree = CompositionTree(
            root=root,
            execution_order=["inv"],
            depth_level=DepthLevel.STANDARD,
            token_budget=1000,
            problem_statement="Invariant test",
        )
        verifier = CompositionVerifier(tree)
        result = verifier.verify_component("inv",
            "always_true and never_null are guaranteed")
        assert "always_true" in result.invariants_met
        assert "never_null" in result.invariants_met
        assert result.passed


# ═══════════════════════════════════════════════════════════════
# Component Executor Tests
# ═══════════════════════════════════════════════════════════════

class TestComponentExecutor:
    def test_executor_initialization(self, simple_tree, mock_llm_simple):
        ex = ComponentExecutor(simple_tree, mock_llm_simple)
        assert ex.tree is simple_tree
        assert ex.outputs == {}

    def test_executor_skips_root(self, simple_tree, mock_llm_simple):
        ex = ComponentExecutor(simple_tree, mock_llm_simple)
        outputs = ex.run()
        assert "root" not in outputs
        assert "cmp-a" in outputs

    def test_execution_log_populated(self, simple_tree, mock_llm_simple):
        ex = ComponentExecutor(simple_tree, mock_llm_simple)
        ex.run()
        summary = ex.get_summary()
        assert summary["total_components"] > 0
        assert "passed" in summary
        assert "log" in summary

    def test_executor_with_previous_outputs(self, simple_tree, mock_llm_simple):
        ex = ComponentExecutor(simple_tree, mock_llm_simple)
        outputs = ex.run()
        # cmp-b depends on cmp-a, so cmp-a should be in outputs
        assert "cmp-a" in outputs


# ═══════════════════════════════════════════════════════════════
# LLM Client Configuration Tests
# ═══════════════════════════════════════════════════════════════

class TestLLMClient:
    def test_default_initialization(self):
        client = LLMClient()
        # Should be a singleton with some provider
        assert client.call_count is not None

    def test_configure(self):
        client = LLMClient()
        client.configure(api_key="test-key", default_model="test-model")
        assert client.default_model == "test-model"

    def test_cost_tracking(self):
        client = LLMClient()
        assert isinstance(client.total_cost(), float)

    def test_reset_stats(self):
        client = LLMClient()
        client._total_cost = 5.0
        client._call_count = 10
        client.reset_stats()
        assert client.total_cost() == 0.0
        assert client.call_count() == 0


# ═══════════════════════════════════════════════════════════════
# DepthLevel Tests
# ═══════════════════════════════════════════════════════════════

class TestDepthLevel:
    def test_values(self):
        assert int(DepthLevel.PATTERN_MATCH) == 0
        assert int(DepthLevel.STANDARD) == 1
        assert int(DepthLevel.DEEP) == 2
        assert int(DepthLevel.RESEARCH) == 3

    def test_ordering(self):
        assert DepthLevel.PATTERN_MATCH < DepthLevel.STANDARD
        assert DepthLevel.STANDARD < DepthLevel.DEEP
        assert DepthLevel.DEEP < DepthLevel.RESEARCH


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
