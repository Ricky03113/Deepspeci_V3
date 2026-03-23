import json
from llm.model_adapter import generate_response, extract_json_from_response


def validate_stories_lightweight(stories: list, existing_reports: dict = None) -> dict:
    """Focused validation: duplication + INVEST only.

    Ambiguity, conflict, and testability reports are reused from the
    parallel quality analysis stage to avoid redundant LLM work.
    """
    reports = existing_reports or {}
    compact = []
    for s in stories:
        if isinstance(s, dict):
            compact.append({
                "story_id": s.get("story_id", ""),
                "description": s.get("description", "")[:300],
                "acceptance_criteria": s.get("acceptance_criteria", [])[:4],
            })
        else:
            compact.append(str(s)[:200])
    stories_text = json.dumps(compact, indent=1)
    prompt = f"""Perform final validation on these user stories.
Check for:
1. **Requirement duplication** — repeated or overlapping stories/features
2. **INVEST compliance** — for each story: Independent, Negotiable, Valuable, Estimable, Small, Testable

Return ONLY a JSON object:
{{
  "passed": true,
  "duplication_report": [],
  "invest_compliance": [
    {{
      "story_id": "US-001",
      "independent": true, "negotiable": true, "valuable": true,
      "estimable": true, "small": true, "testable": true,
      "issues": []
    }}
  ]
}}

Stories:
{stories_text}
"""
    response_text = generate_response(prompt, model_config={"temperature": 0.1, "task": "validation"})
    try:
        data = json.loads(extract_json_from_response(response_text))
        result = {
            "passed": data.get("passed", False),
            "duplication_report": data.get("duplication_report", []),
            "invest_compliance": data.get("invest_compliance", []),
            # Merge in existing quality-analysis reports
            "ambiguity_report": reports.get("ambiguity_report", []),
            "conflict_report": reports.get("conflict_report", []),
            "testability_issues": reports.get("testability_report", []),
        }
        return result
    except Exception as e:
        print(f"Validation parse error: {e}")
        return {
            "passed": False,
            "ambiguity_report": reports.get("ambiguity_report", []),
            "conflict_report": reports.get("conflict_report", []),
            "duplication_report": [],
            "testability_issues": reports.get("testability_report", []),
            "invest_compliance": [],
        }


def validate_stories(stories: list) -> dict:
    """Full validation (legacy interface). Delegates to lightweight version."""
    return validate_stories_lightweight(stories)


def _validate_stories_full(stories: list) -> dict:
    """Original full-prompt validation — kept for reference / fallback."""
    prompt = f"""Perform a final rigorous validation on these user stories.
Check for ALL of the following:

1. **Ambiguity detection** — vague terms, missing definitions
2. **Logical conflict detection** — contradictory requirements
3. **Requirement duplication detection** — repeated or overlapping stories/features
4. **Testability validation** — are acceptance criteria measurable with concrete metrics?
5. **INVEST compliance** — for each story check: Independent, Negotiable, Valuable, Estimable, Small, Testable

Return ONLY a JSON object with this exact schema:
{{
  "passed": true,
  "ambiguity_report": ["Issue 1"] or [],
  "conflict_report": ["Conflict 1"] or [],
  "duplication_report": ["US-001 and US-003 overlap in scope"] or [],
  "testability_issues": ["US-002 acceptance criteria lack measurable metrics"] or [],
  "invest_compliance": [
    {{
      "story_id": "US-001",
      "independent": true,
      "negotiable": true,
      "valuable": true,
      "estimable": true,
      "small": true,
      "testable": true,
      "issues": []
    }}
  ]
}}

Stories:
{json.dumps(stories, indent=2)}
"""
    response_text = generate_response(prompt, model_config={"temperature": 0.1, "task": "validation"})
    try:
        data = json.loads(extract_json_from_response(response_text))
        return {
            "passed": data.get("passed", False),
            "ambiguity_report": data.get("ambiguity_report", []),
            "conflict_report": data.get("conflict_report", []),
            "duplication_report": data.get("duplication_report", []),
            "testability_issues": data.get("testability_issues", []),
            "invest_compliance": data.get("invest_compliance", []),
        }
    except Exception as e:
        print(f"Validation parse error: {e}")
        return {
            "passed": False,
            "ambiguity_report": [f"Parse error: {e}"],
            "conflict_report": [],
            "duplication_report": [],
            "testability_issues": [],
            "invest_compliance": [],
        }
