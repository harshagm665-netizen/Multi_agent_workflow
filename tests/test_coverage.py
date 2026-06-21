"""Tests for orchestration, verifier LLM paths, PIE edge cases, and CLI.

Target: raise coverage of core modules to 85%+.
"""

import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import (
    ComponentNode,
    CompositionTree,
    CompositionVerifier,
    DepthLevel,
    InterfaceContract,
    PIEFinding,
    ProductionIntuitionEngine,
    VerificationResult,
)
from llm import LLMClient, LLMError, LLMResponse, ProviderType
from orchestration import FractalOrchestrator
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
        "results": [
            {"clause": "user_exists", "type": "precondition", "satisfied": True, "evidence": "checks user DB"},
            {"clause": "session_created", "type": "postcondition", "satisfied": True, "evidence": "creates session"},
            {"clause": "password_encrypted", "type": "invariant", "satisfied": True, "evidence": "uses hash"},
        ],
        "overall_pass": True,
    }
    return llm


@pytest.fixture
def simple_tree():
    return CompositionTree(
        root=ComponentNode(
            id="root", name="Root", description="Root",
            interface=InterfaceContract(),
            depth_level=1, estimated_complexity=1, estimated_tokens=100,
            children=[
                ComponentNode(
                    id="cmp-a", name="Component A", description="Auth component",
                    interface=InterfaceContract(
                        provides=["login"],
                        requires=[],
                        preconditions=["user_exists"],
                        postconditions=["session_created"],
                        invariants=["password_encrypted"],
                    ),
                    depth_level=1, estimated_complexity=2, estimated_tokens=200,
                ),
                ComponentNode(
                    id="cmp-b", name="Component B", description="Data component",
                    interface=InterfaceContract(
                        provides=["data"],
                        requires=["cmp-a"],
                    ),
                    depth_level=1, estimated_complexity=2, estimated_tokens=200,
                ),
            ],
        ),
        execution_order=["cmp-a", "cmp-b"],
        depth_level=DepthLevel.STANDARD, token_budget=1000,
        problem_statement="test",
    )


@pytest.fixture
def temp_state():
    with tempfile.TemporaryDirectory() as td:
        original = Path.cwd()
        os.chdir(td)
        yield StateStore("state/checkpoint.json")
        os.chdir(original)


# ═══════════════════════════════════════════════════════════════
# CompositionVerifier — LLM paths
# ═══════════════════════════════════════════════════════════════

class TestVerifierLLMPaths:
    def test_verify_with_llm_judge(self, mock_llm_with_contracts, simple_tree):
        verifier = CompositionVerifier(simple_tree, llm=mock_llm_with_contracts)
        result = verifier.verify_component("cmp-a", "authenticated: true\nsession_created: yes")
        assert result.passed
        assert "session_created" in result.postconditions_met

    def test_verify_with_llm_failure_falls_back(self, mock_llm, simple_tree):
        mock_llm.chat_structured.side_effect = LLMError("LLM down", status_code=503)
        verifier = CompositionVerifier(simple_tree, llm=mock_llm)
        result = verifier.verify_component("cmp-a", "user_exists session_created password_encrypted")
        assert result.passed
        assert "user_exists" in result.preconditions_met

    def test_verify_integration_with_llm(self, mock_llm_with_contracts, simple_tree):
        mock_llm_with_contracts.chat_structured.return_value = {"provides": True, "evidence": "yes"}
        verifier = CompositionVerifier(simple_tree, llm=mock_llm_with_contracts)
        result = verifier.verify_integration("cmp-b", {"cmp-a": "provides login"})
        assert result.passed
        assert any("cmp-a" in ok for ok in result.integration_ok)

    def test_verify_integration_llm_fallback_structural(self, mock_llm, simple_tree):
        mock_llm.chat_structured.side_effect = LLMError("timeout", status_code=408)
        verifier = CompositionVerifier(simple_tree, llm=mock_llm)
        result = verifier.verify_integration("cmp-b", {"cmp-a": "login data output"})
        assert result.passed
        assert any("cmp-a" in ok for ok in result.integration_ok)

    def test_full_composition_verification(self, mock_llm_with_contracts, simple_tree):
        verifier = CompositionVerifier(simple_tree, llm=mock_llm_with_contracts)
        outputs = {"cmp-a": "login works", "cmp-b": "data processing"}
        results = verifier.verify_full_composition(outputs)
        assert "cmp-a" in results
        assert "cmp-b" in results
        assert results["cmp-a"]["overall_pass"]
        assert results["cmp-b"]["overall_score"] >= 0

    def test_verify_component_nonexistent(self, mock_llm, simple_tree):
        verifier = CompositionVerifier(simple_tree, llm=mock_llm)
        result = verifier.verify_component("nonexistent", "")
        assert isinstance(result, VerificationResult)
        assert result.passed

    def test_verify_integration_missing_req(self, simple_tree):
        verifier = CompositionVerifier(simple_tree)
        result = verifier.verify_integration("cmp-b", {})
        assert not result.passed
        assert any("Missing dependency" in f for f in result.integration_failed)


# ═══════════════════════════════════════════════════════════════
# FractalOrchestrator
# ═══════════════════════════════════════════════════════════════

class TestFractalOrchestrator:
    def test_run_returns_dict(self, mock_llm, temp_state):
        orch = FractalOrchestrator(llm=mock_llm, state_store=temp_state, token_budget=1000)
        results = orch.run(problem="test problem")
        assert isinstance(results, dict)
        assert "problem" in results
        assert "execution_summary" in results
        assert results["problem"] == "test problem"

    def test_run_saves_state(self, mock_llm, temp_state):
        orch = FractalOrchestrator(llm=mock_llm, state_store=temp_state, token_budget=1000)
        orch.run(problem="state test")
        saved = temp_state.read()
        assert "composition_tree" in saved or "pipeline_results" in saved

    def test_run_includes_verification(self, mock_llm, temp_state):
        orch = FractalOrchestrator(llm=mock_llm, state_store=temp_state, token_budget=1000)
        results = orch.run(problem="verify test")
        assert "verification" in results
        assert "execution_summary" in results

    def test_get_report_text_before_run(self):
        orch = FractalOrchestrator(llm=MagicMock(spec=LLMClient))
        report = orch.get_report_text()
        assert "No results yet" in report

    def test_get_report_text_after_run(self, mock_llm, temp_state):
        orch = FractalOrchestrator(llm=mock_llm, state_store=temp_state, token_budget=1000)
        orch.run(problem="report test")
        report = orch.get_report_text()
        assert "NEXUS v3 PIPELINE REPORT" in report
        assert "report test" in report

    def test_run_saves_to_state(self, mock_llm, temp_state):
        orch = FractalOrchestrator(llm=mock_llm, state_store=temp_state, token_budget=1000)
        orch.run(problem="final test")
        saved = temp_state.get("pipeline_results")
        assert saved is not None
        assert "problem" in saved
        assert saved["problem"] == "final test"

    def test_depth_level_in_results(self, mock_llm, temp_state):
        orch = FractalOrchestrator(llm=mock_llm, state_store=temp_state, token_budget=1000)
        results = orch.run(problem="depth test", force_depth=2)
        assert results["depth_level"] == 2

    def test_tree_built_and_has_components(self, mock_llm, temp_state):
        orch = FractalOrchestrator(llm=mock_llm, state_store=temp_state, token_budget=1000)
        results = orch.run(problem="tree test")
        tree = results.get("tree", {})
        assert "problem_statement" in tree
        assert "execution_order" in tree
        assert len(tree["execution_order"]) >= 1


# ═══════════════════════════════════════════════════════════════
# PIE — uncovered edge cases
# ═══════════════════════════════════════════════════════════════

class TestPIEEdgeCases:
    def test_large_function_detected(self):
        pie = ProductionIntuitionEngine()
        code = "def huge():\n" + "    pass\n" * 55
        findings = pie.analyze("test", "desc", code)
        assert any(f.rule_id == "DESIGN-001" for f in findings)

    def test_small_function_not_detected(self):
        pie = ProductionIntuitionEngine()
        code = "def small():\n    pass\n"
        findings = pie.analyze("test", "desc", code)
        assert not any(f.rule_id == "DESIGN-001" for f in findings)

    def test_sql_injection_detected(self):
        pie = ProductionIntuitionEngine()
        code = 'cursor.execute(f"SELECT * FROM users WHERE id = {uid}")'
        findings = pie.analyze("test", "desc", code)
        assert any(f.rule_id == "SEC-002" for f in findings)

    def test_sql_injection_concat_detected(self):
        pie = ProductionIntuitionEngine()
        code = "cursor.execute('SELECT * FROM users WHERE id = ' + uid)"
        findings = pie.analyze("test", "desc", code)
        assert any(f.rule_id == "SEC-002" for f in findings)

    def test_todo_detected(self):
        pie = ProductionIntuitionEngine()
        code = "# TODO: implement retry logic\ndef f(): pass"
        findings = pie.analyze("test", "desc", code)
        assert any(f.rule_id == "QUALITY-001" for f in findings)

    def test_fixme_detected(self):
        pie = ProductionIntuitionEngine()
        code = "# FIXME: this is broken"
        findings = pie.analyze("test", "desc", code)
        assert any(f.rule_id == "QUALITY-001" for f in findings)

    def test_print_detected(self):
        pie = ProductionIntuitionEngine()
        code = "print('hello world')"
        findings = pie.analyze("test", "desc", code)
        assert any(f.rule_id == "LOGGING-001" for f in findings)

    def test_hardcoded_url_detected(self):
        pie = ProductionIntuitionEngine()
        code = 'url = "http://localhost:8080/api"'
        findings = pie.analyze("test", "desc", code)
        assert any(f.rule_id == "CONFIG-001" for f in findings)

    def test_multiple_findings_scored(self):
        pie = ProductionIntuitionEngine()
        code = 'api_key = "secret"\nprint("hi")\n# TODO: clean\n'
        findings = pie.analyze("test", "desc", code)
        score = pie.score(findings)
        assert 0.0 < score < 1.0
        assert score < 0.7

    def test_empty_code_no_print_false_positive(self):
        pie = ProductionIntuitionEngine()
        findings = pie.analyze("test", "desc", "")
        assert not any(f.rule_id == "LOGGING-001" for f in findings)

    def test_semantic_analysis_called_with_llm(self):
        llm = MagicMock(spec=LLMClient)
        llm.chat_structured.return_value = {
            "findings": [{"severity": "WARN", "message": "no input validation", "suggestion": "add validation"}]
        }
        pie = ProductionIntuitionEngine(llm=llm)
        findings = pie.analyze("test", "desc", "def f(x): return x")
        assert any(f.rule_id == "PIE-SEMANTIC" for f in findings)
        llm.chat_structured.assert_called_once()

    def test_semantic_analysis_fallback_on_failure(self):
        llm = MagicMock(spec=LLMClient)
        llm.chat_structured.side_effect = LLMError("timeout")
        pie = ProductionIntuitionEngine(llm=llm)
        findings = pie.analyze("test", "desc", "def f(x): return x")
        semantic = [f for f in findings if f.rule_id == "PIE-SEMANTIC"]
        assert len(semantic) == 0

    def test_finding_repr(self):
        f = PIEFinding("TEST", "ERROR", "something bad", line=5)
        assert "ERROR" in repr(f)
        assert "TEST" in repr(f)

    def test_score_never_negative(self):
        pie = ProductionIntuitionEngine()
        findings = [
            PIEFinding("A", "ERROR", "e1"),
            PIEFinding("B", "ERROR", "e2"),
            PIEFinding("C", "ERROR", "e3"),
            PIEFinding("D", "ERROR", "e4"),
        ]
        assert pie.score(findings) == 0.0

    def test_find_block_end_edge_cases(self):
        pie = ProductionIntuitionEngine()
        code = "def f():\n  pass\n"
        end = pie._find_block_end(code, 0)
        assert end == len(code)

    def test_find_block_end_empty_lines(self):
        pie = ProductionIntuitionEngine()
        code = "def f():\n  pass\n\n\ndef g():\n  pass\n"
        end = pie._find_block_end(code, 0)
        assert end is not None
        assert end < len(code)

    def test_missing_error_handling_open(self):
        pie = ProductionIntuitionEngine()
        code = "open('file.txt')\nopen('file2.txt')\n"
        findings = pie.analyze("test", "desc", code)
        assert any(f.rule_id == "ERR-002" for f in findings)

    def test_missing_error_handling_json(self):
        pie = ProductionIntuitionEngine()
        code = "json.loads(data)\njson.loads(more)\n"
        findings = pie.analyze("test", "desc", code)
        assert any(f.rule_id == "ERR-002" for f in findings)

    def test_subprocess_detected(self):
        pie = ProductionIntuitionEngine()
        code = "subprocess.run(['rm', '-rf', '/'])\nsubprocess.call(['ls'])\n"
        findings = pie.analyze("test", "desc", code)
        assert any(f.rule_id == "ERR-002" for f in findings)


# ═══════════════════════════════════════════════════════════════
# CLI
# ═══════════════════════════════════════════════════════════════

class TestCLI:
    def test_parser_builds(self):
        from cli import build_parser
        parser = build_parser()
        assert parser.prog == "nexus"

    def test_run_command_help(self):
        from cli import build_parser
        parser = build_parser()
        with pytest.raises(SystemExit):
            parser.parse_args(["run", "--help"])

    def test_validate_empty_problem(self):
        from cli import _validate_problem
        with pytest.raises(SystemExit):
            _validate_problem("")

    def test_validate_whitespace_problem(self):
        from cli import _validate_problem
        with pytest.raises(SystemExit):
            _validate_problem("   ")

    def test_validate_good_problem(self):
        from cli import _validate_problem
        result = _validate_problem("  build an api  ")
        assert result == "build an api"

    def test_validate_depth_none(self):
        from cli import _validate_depth
        assert _validate_depth(None) is None

    def test_validate_depth_ok(self):
        from cli import _validate_depth
        assert _validate_depth(2) == 2

    def test_validate_depth_too_low(self):
        from cli import _validate_depth
        with pytest.raises(SystemExit):
            _validate_depth(-1)

    def test_validate_depth_too_high(self):
        from cli import _validate_depth
        with pytest.raises(SystemExit):
            _validate_depth(5)

    def test_get_api_key_missing(self):
        from cli import _get_api_key
        with patch.dict(os.environ, {}, clear=True):
            with pytest.raises(SystemExit):
                _get_api_key()

    def test_get_api_key_from_groq(self):
        from cli import _get_api_key
        with patch.dict(os.environ, {"GROQ_API_KEY": "gsk_test"}, clear=True):
            assert _get_api_key() == "gsk_test"

    def test_get_api_key_from_nexus(self):
        from cli import _get_api_key
        with patch.dict(os.environ, {"NEXUS_API_KEY": "nexus_key"}, clear=True):
            assert _get_api_key() == "nexus_key"

    def test_get_api_key_groq_preferred(self):
        from cli import _get_api_key
        with patch.dict(os.environ, {"GROQ_API_KEY": "gsk_preferred", "NEXUS_API_KEY": "nexus_fallback"}):
            assert _get_api_key() == "gsk_preferred"

    def test_print_summary_basic_output(self, capsys):
        from cli import _print_summary
        results = {
            "execution_summary": {"passed": 5, "total_components": 7, "pass_rate": 71, "avg_pie_score": 0.85},
            "verification": {"a": {"overall_pass": True}, "b": {"overall_pass": False}},
            "overall_pass": False,
        }
        _print_summary(results, 3.5)
        captured = capsys.readouterr()
        assert "5/7" in captured.out
        assert "1/2" in captured.out
        assert "PIE Score" in captured.out
        assert "INCOMPLETE" in captured.out
