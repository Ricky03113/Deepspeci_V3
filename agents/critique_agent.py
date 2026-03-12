import json
from llm.model_adapter import generate_response

def critique_stories(stories: list) -> dict:
    """Checks for clarity, ambiguity, completeness, and INVEST compliance."""
    prompt = f"""Critique the following user stories.
Check for: clarity, ambiguity, completeness, and INVEST compliance.
Assign a quality score from 0.0 to 1.0. If the score is below 0.8, provide specific feedback to fix them.

Return ONLY a JSON object with this exact schema:
{{
  "quality_score": 0.9,
  "feedback": "Specific feedback for improvement or 'All good'"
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
             "quality_score": float(data.get("quality_score", 0.0)),
             "feedback": data.get("feedback", "No feedback provided")
        }
    except Exception as e:
        print(f"Critique parse error: {e}")
        return {"quality_score": 0.0, "feedback": f"Parse error: {e}"}
