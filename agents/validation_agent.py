import json
from llm.model_adapter import generate_response

def validate_stories(stories: list) -> dict:
    """Performs final validation checks (ambiguity, conflict, missing AC, INVEST, testability)."""
    prompt = f"""Perform a final rigorous validation on these user stories.
Check for:
1. Ambiguity detection
2. Logical conflict detection
3. Missing acceptance criteria
4. INVEST compliance
5. Testability validation

Return ONLY a JSON object with this exact schema:
{{
  "passed": true,
  "ambiguity_report": ["Issue 1"] or [],
  "conflict_report": ["Conflict 1"] or []
}}

Stories:
{json.dumps(stories, indent=2)}
"""
    response_text = generate_response(prompt, model_config={"temperature": 0.1})
    try:
        if "```json" in response_text:
            response_text = response_text.split("```json")[1].split("```")[0]
        data = json.loads(response_text.strip())
        return {
            "passed": data.get("passed", False),
            "ambiguity_report": data.get("ambiguity_report", []),
            "conflict_report": data.get("conflict_report", [])
        }
    except Exception as e:
        print(f"Validation parse error: {e}")
        return {"passed": False, "ambiguity_report": [f"Parse error: {e}"], "conflict_report": []}
