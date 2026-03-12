import json
from llm.model_adapter import generate_response

def generate_stories(items: list, domain: str, source_type: str) -> list:
    """Transforms features or capabilities into User Stories."""
    prompt = f"""You are an expert Agile Product Owner in the '{domain}' domain.
Convert the following {source_type} into structured User Stories.

Use the format: "As a [role], I want [action], So that [benefit]"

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

Items to convert:
{json.dumps(items, indent=2)}
"""
    response_text = generate_response(prompt, model_config={"temperature": 0.2})
    try:
        if "```json" in response_text:
            response_text = response_text.split("```json")[1].split("```")[0]
        data = json.loads(response_text.strip())
        return data.get("user_stories", [])
    except Exception as e:
        print(f"Story generation parse error: {e}")
        return []
