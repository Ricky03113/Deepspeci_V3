import json
from llm.model_adapter import generate_response, extract_json_from_response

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
    response_text = generate_response(prompt, model_config={"temperature": 0.1, "task": "critique"})
    try:
        data = json.loads(extract_json_from_response(response_text))
        raw_score = data.get("quality_score", 0.85)
        # Handle LLM returning score as list, string, or nested structure
        if isinstance(raw_score, list):
            raw_score = raw_score[0] if raw_score else 0.85
        if isinstance(raw_score, dict):
            raw_score = raw_score.get("score", 0.85)
        score = float(raw_score)
        # Clamp to valid range
        score = max(0.0, min(1.0, score))
        # Convert to 0-100 scale
        score_pct = round(score * 100)
        return {
             "quality_score": score_pct,
             "feedback": str(data.get("feedback", "No feedback provided"))
        }
    except Exception as e:
        print(f"Critique parse error: {e}")
        # Return a below-threshold score so the caller knows parsing failed
        return {"quality_score": 0, "feedback": f"Could not parse critique (error: {e})"}
