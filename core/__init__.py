"""NEXUS v3 Core Engine — Fractal Decomposition, Token-Compiled Context,
Dynamic Depth, Production Intuition Engine."""

from .context import TCAContextManager
from .decomposer import (
    ComponentNode,
    CompositionTree,
    DecompositionError,
    DepthLevel,
    FractalDecomposer,
    InterfaceContract,
)
from .executor import ComponentExecutor
from .pie import PIEFinding, ProductionIntuitionEngine
from .verifier import CompositionVerifier, VerificationResult

__all__ = [
    "FractalDecomposer",
    "CompositionTree",
    "ComponentNode",
    "InterfaceContract",
    "DepthLevel",
    "DecompositionError",
    "TCAContextManager",
    "ComponentExecutor",
    "CompositionVerifier",
    "VerificationResult",
    "ProductionIntuitionEngine",
    "PIEFinding",
]
