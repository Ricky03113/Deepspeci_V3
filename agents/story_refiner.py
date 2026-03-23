import json
from llm.model_adapter import generate_response, extract_json_from_response

def refine_stories(stories: list, critique: dict = None) -> list:
    """Improves clarity and completeness of User Stories."""
    feedback = critique.get("feedback", "") if critique else ""
    prompt = f"""Refine the following user stories to improve clarity, remove vague language, and ensure robust acceptance criteria.
{"Pay special attention to these critique points: " + feedback if feedback else ""}

IMPORTANT RULES:
- Each story MUST use: "As a [role], I want [action], So that [benefit]"
- Each acceptance criterion MUST use BDD Given/When/Then format with numbered IDs:
  "AC1: Given [context], When [action], Then [measurable outcome]"
  "AC2: Given [context], When [action], Then [measurable outcome]"
- Always number acceptance criteria as AC1, AC2, AC3, etc.
- Improve ONLY where issues are identified. Do NOT add new features or assumptions.
- Preserve original story intent and ALL acceptance criteria.
- Do NOT introduce new requirements beyond the given context.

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
{json.dumps([{k: (v[:300] if isinstance(v, str) and k == "description" else v) for k, v in s.items()} if isinstance(s, dict) else str(s)[:200] for s in stories], indent=1)}
"""
    response_text = generate_response(prompt, model_config={"temperature": 0.2, "task": "story_refinement"})
    try:
        extracted = extract_json_from_response(response_text)
        if not extracted:
            print("Story refinement: empty JSON extraction, keeping original stories")
            return stories
        data = json.loads(extracted)
        if isinstance(data, list):
            return data if data else stories
        return data.get("user_stories", stories)
    except Exception as e:
        print(f"Story refinement parse error: {e}")
        return stories
