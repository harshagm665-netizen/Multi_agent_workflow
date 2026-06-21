"""Production Intuition Engine (PIE).

A rules engine that encodes production best practices and applies them
during component execution. Each rule checks for common anti-patterns,
security issues, performance problems, and correctness concerns.

Rules are tiered by severity:
  - ERROR: Must fix before deployment
  - WARN: Should fix
  - INFO: Consider fixing

Usage:
    pie = ProductionIntuitionEngine(llm)
    findings = pie.analyze("component_name", "component_description", implementation_code)
"""

import logging
import re
from typing import Optional

from llm import LLMClient, LLMError

logger = logging.getLogger(__name__)


class PIEFinding:
    """A single production intuition finding."""

    def __init__(self, rule_id: str, severity: str, message: str,
                 line: Optional[int] = None, suggestion: str = ""):
        self.rule_id = rule_id
        self.severity = severity
        self.message = message
        self.line = line
        self.suggestion = suggestion

    def to_dict(self) -> dict:
        return {
            "rule_id": self.rule_id,
            "severity": self.severity,
            "message": self.message,
            "line": self.line,
            "suggestion": self.suggestion,
        }

    def __repr__(self):
        return f"[{self.severity}] {self.rule_id}: {self.message}"


class ProductionIntuitionEngine:
    """Production rules engine that analyzes component implementations.

    Applies both structural rules (regex-based, zero LLM cost) and
    semantic rules (LLM-guided, used for complex patterns).
    """

    def __init__(self, llm: Optional[LLMClient] = None):
        self._llm = llm

    def analyze(self, component_name: str, description: str,
                implementation: str) -> list[PIEFinding]:
        """Run all production intuition rules against an implementation.

        Returns a list of findings sorted by severity (ERROR first).
        """
        findings = []

        findings.extend(self._check_hardcoded_secrets(implementation))
        findings.extend(self._check_sql_injection(implementation))
        findings.extend(self._check_bare_excepts(implementation))
        findings.extend(self._check_missing_error_handling(implementation))
        findings.extend(self._check_hardcoded_config(implementation))
        findings.extend(self._check_print_statements(implementation))
        findings.extend(self._check_todo_comments(implementation))
        findings.extend(self._check_large_functions(implementation))

        if self._llm:
            try:
                semantic = self._check_semantic(component_name, description, implementation)
                findings.extend(semantic)
            except Exception as e:
                logger.warning(f"PIE semantic check failed: {e}")

        findings.sort(key=lambda f: {"ERROR": 0, "WARN": 1, "INFO": 2}.get(f.severity, 3))
        return findings

    def score(self, findings: list[PIEFinding]) -> float:
        """Compute a production readiness score from 0.0 to 1.0."""
        if not findings:
            return 1.0
        error_penalty = sum(0.3 for f in findings if f.severity == "ERROR")
        warn_penalty = sum(0.1 for f in findings if f.severity == "WARN")
        info_penalty = sum(0.02 for f in findings if f.severity == "INFO")
        return max(0.0, 1.0 - error_penalty - warn_penalty - info_penalty)

    def _check_hardcoded_secrets(self, code: str) -> list[PIEFinding]:
        """Check for hardcoded API keys, tokens, or passwords."""
        findings = []
        patterns = [
            (r'(api[_-]?key|apikey|secret|password|token|credential)\s*[=:]\s*["\'][^"\']+["\']',
             "Hardcoded secret detected", "Use environment variables or a secrets manager"),
        ]
        for pattern, msg, suggestion in patterns:
            for match in re.finditer(pattern, code, re.IGNORECASE):
                line = code[:match.start()].count("\n") + 1
                findings.append(PIEFinding(
                    "SECRETS-001", "ERROR", msg, line, suggestion
                ))
        return findings

    def _check_sql_injection(self, code: str) -> list[PIEFinding]:
        """Check for raw SQL string concatenation."""
        findings = []
        if re.search(r'execute\s*\(\s*f["\']', code) or re.search(r'cursor\.execute\(.*\+', code):
            findings.append(PIEFinding(
                "SEC-002", "ERROR",
                "Possible SQL injection via f-string or concatenation",
                suggestion="Use parameterized queries (?, %s, or :param)"
            ))
        return findings

    def _check_bare_excepts(self, code: str) -> list[PIEFinding]:
        """Check for bare 'except:' clauses that catch everything."""
        findings = []
        for match in re.finditer(r'^\s*except\s*:', code, re.MULTILINE):
            line = code[:match.start()].count("\n") + 1
            findings.append(PIEFinding(
                "ERR-001", "ERROR",
                "Bare except clause catches all exceptions",
                line, "Use 'except Exception as e:' instead"
            ))
        return findings

    def _check_missing_error_handling(self, code: str) -> list[PIEFinding]:
        """Check for missing error handling around risky operations."""
        findings = []
        risky_patterns = [
            (r'\bopen\(', "File open without try/finally or context manager"),
            (r'\bjson\.loads?\b', "JSON parsing without try/except"),
            (r'\bsubprocess\.', "Subprocess call without error handling"),
        ]
        for pattern, msg in risky_patterns:
            matches = list(re.finditer(pattern, code))
            try_blocks = len(re.findall(r'\btry\b', code))
            if len(matches) > try_blocks:
                findings.append(PIEFinding(
                    "ERR-002", "WARN", msg,
                    suggestion="Wrap in try/except or use a context manager"
                ))
        return findings

    def _check_hardcoded_config(self, code: str) -> list[PIEFinding]:
        """Check for hardcoded URLs, hosts, or ports."""
        findings = []
        url_pattern = r'(https?://localhost|https?://127\.0\.0\.1|https?://0\.0\.0\.0)'
        for match in re.finditer(url_pattern, code, re.IGNORECASE):
            line = code[:match.start()].count("\n") + 1
            findings.append(PIEFinding(
                "CONFIG-001", "INFO",
                f"Hardcoded URL: {match.group()}",
                line, "Move to environment variable or config file"
            ))
        return findings

    def _check_print_statements(self, code: str) -> list[PIEFinding]:
        """Check for print statements (should use logging)."""
        findings = []
        for match in re.finditer(r'^\s*print\s*\(', code, re.MULTILINE):
            line = code[:match.start()].count("\n") + 1
            findings.append(PIEFinding(
                "LOGGING-001", "INFO",
                "Print statement instead of logging",
                line, "Use logger.info() or logger.debug() instead"
            ))
        return findings

    def _check_todo_comments(self, code: str) -> list[PIEFinding]:
        """Check for TODO and FIXME comments."""
        findings = []
        for match in re.finditer(r'(TODO|FIXME|HACK|XXX)\b', code, re.IGNORECASE):
            line = code[:match.start()].count("\n") + 1
            findings.append(PIEFinding(
                "QUALITY-001", "INFO",
                f"Unresolved {match.group()} comment",
                line, "Resolve before marking complete"
            ))
        return findings

    def _check_large_functions(self, code: str) -> list[PIEFinding]:
        """Flag functions over 50 lines."""
        findings = []
        func_pattern = re.compile(r'def\s+\w+\s*\(.*?\)\s*:')
        for match in func_pattern.finditer(code):
            func_start = match.start()
            func_end = self._find_block_end(code, func_start)
            if func_end:
                lines = code[func_start:func_end].count("\n")
                if lines > 50:
                    findings.append(PIEFinding(
                        "DESIGN-001", "WARN",
                        f"Function '{match.group()}' is {lines} lines (max 50)",
                        suggestion="Consider breaking into smaller functions"
                    ))
        return findings

    def _check_semantic(self, component_name: str, description: str,
                        implementation: str) -> list[PIEFinding]:
        """Use LLM for high-level semantic production checks.

        Only runs when an LLM client is available. Checks for:
        - Design pattern violations
        - Missing error boundaries
        - Concurrency issues
        - Missing input validation
        """
        if not self._llm:
            return []

        prompt = (
            f"Review this implementation of '{component_name}' for production readiness.\n"
            f"Description: {description}\n\n"
            f"Implementation:\n{implementation[:3000]}\n\n"
            "Identify the top 3 production issues. For each, specify:\n"
            "- severity: ERROR, WARN, or INFO\n"
            "- message: brief description\n"
            "- suggestion: how to fix it\n\n"
            "Return JSON: {\"findings\": [{\"severity\": \"...\", \"message\": \"...\", \"suggestion\": \"...\"}]}"
        )

        try:
            response = self._llm.chat_structured(
                messages=[{"role": "user", "content": prompt}],
                output_schema={
                    "type": "object",
                    "properties": {
                        "findings": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "severity": {"type": "string", "enum": ["ERROR", "WARN", "INFO"]},
                                    "message": {"type": "string"},
                                    "suggestion": {"type": "string"},
                                },
                            },
                        },
                    },
                },
                system="You are a senior production engineer reviewing code for deployment readiness.",
            )
            return [
                PIEFinding("PIE-SEMANTIC", f.get("severity", "INFO"),
                          f.get("message", ""), suggestion=f.get("suggestion", ""))
                for f in response.get("findings", [])
            ]
        except (LLMError, Exception) as e:
            logger.warning(f"PIE semantic analysis failed: {e}")
            return []

    def _find_block_end(self, code: str, start: int) -> Optional[int]:
        """Find the end of an indented block starting at position start."""
        lines = code[start:].split("\n")
        if not lines:
            return None
        first_indent = len(lines[0]) - len(lines[0].lstrip())
        for i, line in enumerate(lines[1:], 1):
            if line.strip() == "":
                continue
            current_indent = len(line) - len(line.lstrip())
            if current_indent <= first_indent and line.strip():
                return start + sum(len(l) + 1 for l in lines[:i])
        return len(code)
