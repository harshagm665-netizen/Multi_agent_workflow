"""NEXUS Judge Base — Abstract framework for LLM-as-Judge evaluation.

Each judge implements a scoring rubric loaded from a markdown file.
The base class handles:
- Rubric loading and caching
- Prompt formatting with phase output
- Score extraction from LLM responses
- Inter-rater reliability tracking (when multiple judges run)

Usage:
    from judge_base import JudgeBase
    
    class CompletenessJudge(JudgeBase):
        def __init__(self):
            super().__init__("completeness-v1.md")
        
        def extract_score(self, llm_response: str) -> dict:
            # Parse LLM response to extract score
            ...
"""

import json
import re
from pathlib import Path
from typing import Optional

JUDGES_DIR = Path(__file__).resolve().parent


class JudgeBase:
    """Base class for all NEXUS evaluation judges."""

    def __init__(self, rubric_file: str):
        self.rubric_file = rubric_file
        self.rubric_path = JUDGES_DIR / rubric_file
        self._rubric: Optional[str] = None
        self._metadata: dict = {}

    @property
    def name(self) -> str:
        return self.rubric_file.replace("-v1.md", "").replace("-v2.md", "")

    def load_rubric(self) -> str:
        if self._rubric is not None:
            return self._rubric
        if not self.rubric_path.exists():
            raise FileNotFoundError(f"Judge rubric not found: {self.rubric_path}")
        with open(self.rubric_path) as f:
            self._rubric = f.read()
        # Extract metadata from rubric
        self._parse_metadata()
        return self._rubric

    def _parse_metadata(self):
        """Extract scale and bias guards from rubric markdown."""
        rubric = self._rubric or ""
        # Extract scale definitions
        scale_match = re.search(r"## Scale\n(.*?)(?=##|$)", rubric, re.DOTALL)
        if scale_match:
            self._metadata["scale"] = scale_match.group(1).strip()

        # Extract bias guards
        guards_match = re.search(r"## Bias Guards\n(.*?)(?=##|$)", rubric, re.DOTALL)
        if guards_match:
            self._metadata["bias_guards"] = guards_match.group(1).strip()

    def format_prompt(self, phase_output: dict, phase_num: str,
                      context: Optional[dict] = None) -> str:
        """Format the complete judge prompt for LLM submission."""
        rubric = self.load_rubric()

        context_block = ""
        if context:
            context_block = f"""
## Additional Context
```json
{json.dumps(context, indent=2)}
```
"""

        return f"""{rubric}

## Phase Output to Evaluate
Phase: {phase_num}
{context_block}
```json
{json.dumps(phase_output, indent=2)}
```

Evaluate this phase output according to the rubric above.
Respond EXACTLY in this JSON format (no other text):
{{"score": 0.0|0.5|1.0, "rationale": "...", ...}}
"""

    def extract_score(self, llm_response: str) -> dict:
        """Extract structured score from LLM response.
        
        Override this in subclasses for judge-specific parsing.
        Expected return: {"score": 0.0|0.5|1.0, "rationale": "...", ...}
        """
        # Try to parse JSON directly
        json_match = re.search(r'\{[^{}]*\}', llm_response, re.DOTALL)
        if json_match:
            try:
                return json.loads(json_match.group())
            except json.JSONDecodeError:
                pass
        return {"score": 0.0, "rationale": "Could not parse LLM response", "raw": llm_response[:200]}

    def validate_score(self, result: dict) -> bool:
        """Validate that the judge output has required fields."""
        required = ["score", "rationale"]
        for field in required:
            if field not in result:
                return False
        if result["score"] not in (0.0, 0.5, 1.0):
            return False
        return True

    def evaluate(self, phase_output: dict, phase_num: str,
                 llm_response: Optional[str] = None,
                 context: Optional[dict] = None) -> dict:
        """Run the judge evaluation.
        
        If llm_response is provided, parse it. Otherwise return the prompt.
        """
        prompt = self.format_prompt(phase_output, phase_num, context)

        if llm_response:
            result = self.extract_score(llm_response)
            result["valid"] = self.validate_score(result)
            result["judge"] = self.name
            return result

        return {
            "judge": self.name,
            "prompt": prompt,
            "score": None,
            "rationale": None,
            "status": "pending_llm",
        }


class CompletenessJudge(JudgeBase):
    """T2 Judge: Does the phase output address ALL requirements?"""

    def __init__(self):
        super().__init__("completeness-v1.md")

    def extract_score(self, llm_response: str) -> dict:
        result = super().extract_score(llm_response)
        # Ensure missing_fields is present
        if "missing_fields" not in result:
            result["missing_fields"] = []
        return result


class GroundednessJudge(JudgeBase):
    """T2 Judge: Is every claim grounded in evidence?"""

    def __init__(self):
        super().__init__("groundedness-v1.md")

    def extract_score(self, llm_response: str) -> dict:
        result = super().extract_score(llm_response)
        if "ungrounded_claims" not in result:
            result["ungrounded_claims"] = []
        return result


class ActionabilityJudge(JudgeBase):
    """T2 Judge: Can the next phase execute directly?"""

    def __init__(self):
        super().__init__("actionability-v1.md")

    def extract_score(self, llm_response: str) -> dict:
        result = super().extract_score(llm_response)
        if "concrete_artifacts" not in result:
            result["concrete_artifacts"] = 0
        if "ambiguous_statements" not in result:
            result["ambiguous_statements"] = 0
        return result


# Judge registry for dynamic loading
JUDGE_REGISTRY = {
    "completeness": CompletenessJudge,
    "groundedness": GroundednessJudge,
    "actionability": ActionabilityJudge,
}


def get_judge(name: str) -> JudgeBase:
    """Factory: get a judge instance by name."""
    cls = JUDGE_REGISTRY.get(name)
    if not cls:
        raise ValueError(f"Unknown judge: {name}. Available: {list(JUDGE_REGISTRY.keys())}")
    return cls()
