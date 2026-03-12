import json
from llm.model_adapter import generate_response

def refine_stories(stories: list, critique: dict = None) -> list:
    """Improves clarity and completeness of User Stories."""
    feedback = critique.get("feedback", "") if critique else ""
    prompt = f"""Refine the following user stories to improve clarity, remove vague language, and ensure robust acceptance criteria.
{"Pay special attention to these critique points: " + feedback if feedback else ""}

Return ONLY a JSON object with this schema:
{{
  "user_stories": [
    {{
      "story_id": "US-001",
      "title": "Short title",
      "description": "As a [role], I want [action], So that [benefit]",
      "acceptance_criteria": ["Criteria 1", "Criteria 2"]
    }}
  ]
}}

Stories to refine:
{json.dumps(stories, indent=2)}
"""
    response_text = generate_response(prompt, model_config={"temperature": 0.2})
    try:
        if "```json" in response_text:
            response_text = response_text.split("```json")[1].split("```")[0]
        data = json.loads(response_text.strip())
        return data.get("user_stories", stories)
    except Exception as e:
        print(f"Story refinement parse error: {e}")
        return stories
