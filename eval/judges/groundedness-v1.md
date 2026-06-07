# Judge: Groundedness
## Definition
Is every claim in the phase output grounded in evidence?
Sources: user input, carry-forward, discovered repo context, tool outputs.
## Scale
- PASS (1.0): Every claim traces to a source. No hallucinations. Citations provided.
- BORDERLINE (0.5): Most claims grounded. 1-2 unsupported claims that are plausible.
- FAIL (0.0): Hallucinated APIs, non-existent file paths, fabricated evidence.
## Scoring Protocol
1. Extract all factual claims from the output
2. For each claim, check if it traces to: user input, carry-forward, tool result, or discovered file
3. If ALL claims are grounded → 1.0. 1-2 ungrounded plausible claims → 0.5. Hallucinations → 0.0.
## Bias Guards
- A claim is grounded if it cites a source or is unambiguously derivable
- General knowledge (e.g., "HTTP uses port 80") does not need citation
- Output: {"score": 0.0|0.5|1.0, "rationale": "...", "ungrounded_claims": [...]}
