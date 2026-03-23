import json
import re
from llm.model_adapter import generate_response, extract_json_from_response


def _extract_ac_id(ac: str) -> str:
    """Extract AC ID prefix (e.g. 'AC1') from a criterion string, or None."""
    m = re.match(r'(?i)^(AC\d+)', ac.strip())
    return m.group(1).upper() if m else None


def _dedup_acs(orig_acs: list, new_acs: list) -> list:
    """Merge original and new ACs, deduplicating by AC ID prefix.

    If the LLM enhanced an existing AC (same ID, different wording),
    keep the enhanced version.  Only append genuinely new ACs.
    """
    if not isinstance(new_acs, list):
        return orig_acs if isinstance(orig_acs, list) else []
    if not isinstance(orig_acs, list) or not orig_acs:
        return new_acs

    orig_ids = {_extract_ac_id(ac) for ac in orig_acs if _extract_ac_id(ac)}
    new_by_id = {}
    new_no_id = []
    for ac in new_acs:
        aid = _extract_ac_id(ac)
        if aid:
            new_by_id[aid] = ac
        else:
            new_no_id.append(ac)

    # Start with new versions of existing ACs (enhanced wording), then add new ones
    result = []
    seen_ids = set()
    for ac in orig_acs:
        aid = _extract_ac_id(ac)
        if aid and aid in new_by_id:
            result.append(new_by_id[aid])  # keep enhanced version
            seen_ids.add(aid)
        else:
            result.append(ac)  # keep original
            if aid:
                seen_ids.add(aid)

    # Append genuinely new ACs (IDs not in originals)
    for aid, ac in new_by_id.items():
        if aid not in seen_ids:
            result.append(ac)
            seen_ids.add(aid)

    # Append any ACs without an AC ID prefix
    for ac in new_no_id:
        if ac not in result:
            result.append(ac)

    return result


def generate_acceptance_criteria(stories: list, domain: str = "General software") -> list:
    """Generate or enhance acceptance criteria for user stories."""
    # Count existing ACs per story for preservation instruction
    ac_counts = []
    for s in stories:
        if isinstance(s, dict):
            acs = s.get("acceptance_criteria", [])
            ac_counts.append(len(acs) if isinstance(acs, list) else 0)

    prompt = f"""You are an expert Agile Product Owner in the '{domain}' domain.
For each user story, generate comprehensive, testable acceptance criteria.

CRITICAL RULES:
1. If a story already has acceptance criteria, you MUST keep ALL of them.
2. Enhance existing criteria by improving wording, adding measurability, and converting to Given/When/Then format.
3. You may ADD new criteria but NEVER remove or reduce the number of existing criteria.
4. Each criterion MUST use BDD Given/When/Then format with numbered IDs (AC1, AC2, AC3...).

Example: "AC1: Given [context], When [action], Then [measurable outcome]"

Return ONLY a JSON object with this exact schema:
{{
  "user_stories": [
    {{
      "story_id": "US-001",
      "title": "Short title",
      "description": "As a [role], I want [action], So that [benefit]",
      "acceptance_criteria": [
        "AC1: Given [context], When [action], Then [expected result]",
        "AC2: Given [context], When [action], Then [expected result]"
      ]
    }}
  ]
}}

Stories:
{json.dumps(stories, indent=2)}
"""
    response_text = generate_response(prompt, model_config={"temperature": 0.2, "task": "story_generation"})
    try:
        data = json.loads(extract_json_from_response(response_text))
        enhanced = data.get("user_stories", stories)

        # Safeguard: deduplicate ACs by ID prefix (handles LLM-enhanced wording)
        if isinstance(enhanced, list):
            orig_map = {s.get("story_id", ""): s for s in stories if isinstance(s, dict)}
            for es in enhanced:
                if not isinstance(es, dict):
                    continue
                sid = es.get("story_id", "")
                orig = orig_map.get(sid)
                if orig:
                    orig_acs = orig.get("acceptance_criteria", [])
                    new_acs = es.get("acceptance_criteria", [])
                    es["acceptance_criteria"] = _dedup_acs(orig_acs, new_acs)

        return enhanced
    except Exception as e:
        print(f"Acceptance criteria generation parse error: {e}")
        return stories
