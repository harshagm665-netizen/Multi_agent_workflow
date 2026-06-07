# Judge: Completeness
## Definition
Does the phase output address ALL requirements specified for that phase?
Check against: phase schema REQUIRED fields, carry-forward constraints, user requirements.
## Scale
- PASS (1.0): All required fields populated. No missing sections. All constraints addressed.
- BORDERLINE (0.5): Most fields populated. 1-2 minor omissions that don't block next phase.
- FAIL (0.0): Critical fields missing. Would cause next phase to fail or hallucinate.
## Scoring Protocol
1. Read the phase schema → identify ALL required fields
2. Check each required field exists and has non-null/non-empty content
3. Check carry-forward constraints are addressed
4. If all pass → score 1.0. If 1-2 minor omissions → 0.5. Otherwise → 0.0.
## Bias Guards
- Do NOT penalize for writing style or formatting
- Do NOT reward for verbosity
- Output: {"score": 0.0|0.5|1.0, "rationale": "...", "missing_fields": [...]}
