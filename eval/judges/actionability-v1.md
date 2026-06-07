# Judge: Actionability
## Definition
Can the next phase execute directly from this output without additional clarification?
Output is actionable if it provides: specific file paths, function signatures, exact values.
## Scale
- PASS (1.0): Next phase can proceed immediately. All decisions are concrete.
- BORDERLINE (0.5): Some ambiguity. 1-2 decisions need clarification before next phase.
- FAIL (0.0): Vague or aspirational. No concrete details. Next phase would hallucinate.
## Scoring Protocol
1. Count concrete artifacts: file paths, function signatures, types, values, references
2. Count ambiguous statements: "we should", "consider", "maybe", "optionally"
3. If concrete > ambiguous → 1.0. If roughly equal → 0.5. If ambiguous dominates → 0.0.
## Bias Guards
- Planning phases (P01, P02) need fewer concrete artifacts than implementation phases (P06)
- Output: {"score": 0.0|0.5|1.0, "rationale": "...", "concrete_artifacts": N, "ambiguous_statements": N}
