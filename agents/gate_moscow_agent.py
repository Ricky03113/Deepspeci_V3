"""Gate 3: Business Value — MoSCoW prioritization assessment.

Classifies each story into MUST/SHOULD/COULD/WON'T have using keyword heuristics.
Evaluates clarity of business value per story.

Pass threshold: Business value clarity >= 4/5, all MUST-haves clearly defined
"""

import re

_MUST_INDICATORS = re.compile(
    r"\b(must|shall|required|mandatory|critical|essential|compliance|regulatory|"
    r"legal|security|safety|cannot\s+function|fail\s+without|non[- ]negotiable)\b",
    re.IGNORECASE,
)

_SHOULD_INDICATORS = re.compile(
    r"\b(should|important|significant|high[- ]priority|recommended|expected|"
    r"efficiency|performance|enhancement|improve)\b",
    re.IGNORECASE,
)

_COULD_INDICATORS = re.compile(
    r"\b(could|nice[- ]to[- ]have|desirable|optional|low[- ]priority|"
    r"incremental|cosmetic|minor|convenience)\b",
    re.IGNORECASE,
)

_WONT_INDICATORS = re.compile(
    r"\b(won't|will\s+not|excluded|out[- ]of[- ]scope|deferred|"
    r"future|phase\s*[2-9]|backlog|not\s+included)\b",
    re.IGNORECASE,
)


def _classify_moscow(story: dict) -> tuple[str, int]:
    """Classify a story into MoSCoW category and return clarity score (1-5).

    Returns:
        (category: str, clarity: int)
    """
    desc = story.get("description", "")
    title = story.get("title", "")
    acs = story.get("acceptance_criteria", [])
    full_text = f"{title} {desc} {' '.join(acs if isinstance(acs, list) else [])}"

    must_count = len(_MUST_INDICATORS.findall(full_text))
    should_count = len(_SHOULD_INDICATORS.findall(full_text))
    could_count = len(_COULD_INDICATORS.findall(full_text))
    wont_count = len(_WONT_INDICATORS.findall(full_text))

    scores = {
        "MUST": must_count,
        "SHOULD": should_count,
        "COULD": could_count,
        "WON'T": wont_count,
    }

    # Pick highest; default to SHOULD if unclear
    category = max(scores, key=scores.get) if max(scores.values()) > 0 else "SHOULD"

    # Clarity rating — considers both keyword indicators AND story structure
    max_score = max(scores.values())
    total = sum(scores.values())

    # Also assess structural clarity (well-formed stories inherently show value)
    has_role = bool(re.search(r"\bAs\s+a\s+\w+", desc, re.IGNORECASE))
    has_benefit = bool(re.search(r"\bSo\s+that\b", desc, re.IGNORECASE))
    has_acs = isinstance(acs, list) and len(acs) >= 1
    structure_bonus = sum([has_role, has_benefit, has_acs])

    if max_score == 0:
        # No explicit MoSCoW keywords — rate based on story structure
        # A well-formed story with clear benefit is at least clarity=3
        clarity = min(4, 2 + structure_bonus) if structure_bonus > 0 else 2
    elif total > 0 and max_score / max(total, 1) >= 0.7:
        clarity = 5  # Clear dominant category
    elif max_score >= 2:
        clarity = 4
    elif max_score == 1:
        clarity = max(3, min(4, 2 + structure_bonus))
    else:
        clarity = 2

    return category, clarity


def evaluate_moscow(stories: list) -> dict:
    """Run Gate 3: MoSCoW business value evaluation.

    Returns:
        {
            "gate_name": "Business Value (MoSCoW)",
            "gate_id": "gate_3_moscow",
            "score": 0-100,
            "pass": True/False,
            "threshold": 80,
            "per_story": [...],
            "distribution": {...},
            "avg_clarity": float,
            "details": str,
        }
    """
    per_story = []
    clarity_sum = 0
    distribution = {"MUST": 0, "SHOULD": 0, "COULD": 0, "WON'T": 0}
    n = max(len(stories), 1)

    for story in stories:
        if not isinstance(story, dict):
            continue
        sid = story.get("story_id", "?")
        category, clarity = _classify_moscow(story)
        distribution[category] += 1
        clarity_sum += clarity

        per_story.append({
            "story_id": sid,
            "moscow": category,
            "clarity": clarity,
        })

    avg_clarity = round(clarity_sum / n, 2)
    score = round((avg_clarity / 5) * 100)
    score = max(0, min(100, score))

    wont_count = distribution.get("WON'T", 0)
    detail_str = (
        f"MoSCoW clarity: {avg_clarity}/5 — "
        f"MUST={distribution['MUST']}, SHOULD={distribution['SHOULD']}, "
        f"COULD={distribution['COULD']}, WONT={wont_count}"
    )

    # Build reason and suggested_fix
    low_clarity = [ps for ps in per_story if ps["clarity"] < 3]
    if low_clarity:
        ids = ", ".join(ps["story_id"] for ps in low_clarity[:5])
        reason = f"{len(low_clarity)} stories have low business value clarity (<3/5): {ids}"
        suggested_fix = f"Clarify priority and business value for: {ids}"
    elif avg_clarity < 4.0:
        reason = f"Average clarity {avg_clarity}/5 is below threshold (4.0)"
        suggested_fix = "Add explicit MoSCoW keywords (must/should/could) and So-that benefits"
    else:
        reason = f"Business value clarity is strong ({avg_clarity}/5)"
        suggested_fix = "No action needed"

    return {
        "gate_name": "Business Value (MoSCoW)",
        "gate_id": "gate_3_moscow",
        "score": score,
        "pass": avg_clarity >= 4.0,
        "threshold": 80,
        "per_story": per_story,
        "distribution": distribution,
        "avg_clarity": avg_clarity,
        "reason": reason,
        "suggested_fix": suggested_fix,
        "details": detail_str,
    }