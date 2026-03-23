import json
from llm.model_adapter import generate_response, extract_json_from_response


def _compact_stories(stories: list) -> str:
    """Serialise stories compactly — only fields relevant for analysis."""
    compact = []
    for s in stories:
        if not isinstance(s, dict):
            compact.append(str(s)[:200])
            continue
        compact.append({
            "story_id": s.get("story_id", ""),
            "description": s.get("description", "")[:300],
            "acceptance_criteria": s.get("acceptance_criteria", [])[:4],
        })
    return json.dumps(compact, indent=1)


def detect_ambiguities(stories: list, domain: str = "General software") -> list:
    """Detect ambiguous language in user stories."""
    stories_text = _compact_stories(stories)
    prompt = f"""You are a requirements engineering expert in the '{domain}' domain.
Analyze each user story for ambiguous language, vague terms, and unclear requirements.

For each story, identify specific ambiguities.

Return ONLY a JSON object with this exact schema:
{{
  "ambiguities": [
    {{
      "story_id": "US-001",
      "issues": ["Ambiguous term: 'quickly' — no measurable threshold defined", "Vague role: 'user' — specify which user type"]
    }}
  ]
}}

If no ambiguities are found, return: {{"ambiguities": []}}

Stories:
{stories_text}
"""
    response_text = generate_response(prompt, model_config={"temperature": 0.1, "task": "ambiguity_detection"})
    try:
        data = json.loads(extract_json_from_response(response_text))
        return data.get("ambiguities", [])
    except Exception as e:
        print(f"Ambiguity detection parse error: {e}")
        return []
