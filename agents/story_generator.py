import json
from llm.model_adapter import generate_response, extract_json_from_response

def generate_stories(items: list, domain: str, source_type: str) -> list:
    """Transforms features or capabilities into refined, INVEST-compliant User Stories.

    The prompt includes self-refinement instructions so that the generated
    stories are high quality on the first pass, reducing the need for
    separate refinement iterations.
    """
    prompt = f"""You are an expert Agile Product Owner in the '{domain}' domain.
Convert the following {source_type} into structured, high-quality User Stories.

CRITICAL DECOMPOSITION RULES:
- Create EXACTLY ONE user story per input item — do NOT merge items
- If an item contains multiple sub-requirements, create separate stories for each
- You MUST produce at least {max(len(items), 2)} user stories
- Never collapse the entire list into a single story

QUALITY RULES:
- Each story MUST use: "As a [specific role], I want [concrete action], So that [measurable benefit]"
- Avoid vague words like "quickly", "easily", "various", "etc." — use concrete language.
- Each story must be Independent, Negotiable, Valuable, Estimable, Small, and Testable (INVEST).
- Each acceptance criterion MUST use BDD Given/When/Then format with numbered IDs:
  "AC1: Given [specific context], When [specific action], Then [specific measurable outcome]"
  "AC2: Given [specific context], When [specific action], Then [specific measurable outcome]"
- Always number acceptance criteria as AC1, AC2, AC3, etc.
- Provide at least 2 acceptance criteria per story.

Return ONLY a JSON object with this structure (fill in real values for
every story \u2014 do NOT copy the placeholders):
{{
  "user_stories": [
    {{
      "story_id": "<sequential ID like US-001>",
      "title": "<short descriptive title>",
      "description": "As a [role], I want [action], So that [benefit]",
      "acceptance_criteria": [
        "AC1: Given [context], When [action], Then [expected result]",
        "AC2: Given [context], When [action], Then [expected result]"
      ]
    }}
  ]
}}

Items to convert (create one story per item):
{json.dumps(items[:25], indent=1)}
"""
    response_text = generate_response(prompt, model_config={"temperature": 0.2, "task": "story_generation"})
    try:
        data = json.loads(extract_json_from_response(response_text))
        return data.get("user_stories", [])
    except Exception as e:
        print(f"Story generation parse error: {e}")
        return []
