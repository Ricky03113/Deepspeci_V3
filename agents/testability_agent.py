import json
from llm.model_adapter import generate_response, extract_json_from_response


def _compact_stories(stories: list) -> str:
    """Serialise stories compactly for testability analysis."""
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


def analyze_testability(stories: list, domain: str = "General software") -> list:
    """Analyze testability of user stories and their acceptance criteria."""
    stories_text = _compact_stories(stories)
    prompt = f"""You are a QA engineering expert in the '{domain}' domain.
Analyze each user story for testability. Check whether acceptance criteria are measurable, specific, and automatable.

Return ONLY a JSON object with this exact schema:
{{
  "testability": [
    {{
      "story_id": "US-001",
      "score": 0.8,
      "issues": ["Criteria 2 is not measurable — add specific threshold"],
      "suggestions": ["Add response time SLA: under 2 seconds"]
    }}
  ]
}}

Stories:
{stories_text}
"""
    response_text = generate_response(prompt, model_config={"temperature": 0.1, "task": "testability_analysis"})
    try:
        data = json.loads(extract_json_from_response(response_text))
        return data.get("testability", [])
    except Exception as e:
        print(f"Testability analysis parse error: {e}")
        return []
