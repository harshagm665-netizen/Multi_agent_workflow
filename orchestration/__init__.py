"""NEXUS Orchestration — v3 Fractal Pipeline Bridge.

Wires FractalDecomposer → TCA Context Manager → Component Executor → Composition Verifier.
Replaces fixed DAG templates with dynamic decomposition trees.
"""

from .fractal_orchestrator import FractalOrchestrator

__all__ = ["FractalOrchestrator"]
