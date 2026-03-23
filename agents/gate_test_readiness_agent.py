"""Gate 8: Test Readiness — 4-dimension deterministic scoring.

Dimensions:
  - AC Quality    (30%): Well-formed Given/When/Then, measurable criteria
  - Test Data     (25%): References to data sets, test inputs, boundaries
  - Environment   (20%): Integration points, platform, infra mentions
  - Automation    (25%): Testable assertions, API/UI element references

Formula: (AC×0.30 + Data×0.25 + Env×0.20 + Auto×0.25) × 20
Pass threshold: ≥ 80
"""

import re

_AC_PATTERN = re.compile(
    r"\b(given|when|then|and|should|expect|verify|assert|validate)\b", re.IGNORECASE
)
_DATA_PATTERN = re.compile(
    r"\b(test data|sample|dataset|boundary|edge case|input|output|mock|stub|fixture|seed)\b",
    re.IGNORECASE,
)
_ENV_PATTERN = re.compile(
    r"\b(environment|staging|production|dev|ci/cd|docker|kubernetes|cloud|server|deploy|infrastructure|browser|mobile|api endpoint)\b",
    re.IGNORECASE,
)
_AUTO_PATTERN = re.compile(
    r"\b(automat|api|endpoint|response code|status code|ui element|button|form|field|click|submit|request|response|selenium|cypress|playwright|jest|pytest)\b",
    re.IGNORECASE,
)


def evaluate_test_readiness(stories: list, testability_report: dict = None) -> dict:
    """Run Gate 8: Test readiness evaluation.

    Args:
        stories: List of user story dicts
        testability_report: Existing testability analysis (optional integration)

    Returns:
        Standardized gate result dict
    """
    per_story = []

    for s in stories:
        if not isinstance(s, dict):
            continue

        text = " ".join(filter(None, [
            s.get("description", ""),
            s.get("title", ""),
            " ".join(s.get("acceptance_criteria", [])) if isinstance(s.get("acceptance_criteria"), list) else str(s.get("acceptance_criteria", "")),
        ]))

        ac_score = _score_ac_quality(text, s.get("acceptance_criteria", []))
        data_score = _score_dimension(text, _DATA_PATTERN)
        env_score = _score_dimension(text, _ENV_PATTERN)
        auto_score = _score_dimension(text, _AUTO_PATTERN)

        weighted = (
            ac_score * 0.30
            + data_score * 0.25
            + env_score * 0.20
            + auto_score * 0.25
        )
        final = round(weighted * 20)

        per_story.append({
            "story_id": s.get("story_id", "?"),
            "ac_quality": ac_score,
            "test_data": data_score,
            "environment": env_score,
            "automation": auto_score,
            "score": final,
        })

    avg_score = round(sum(ps["score"] for ps in per_story) / max(len(per_story), 1))

    # Build reason and suggested_fix from weakest dimension averages
    dim_names = {"ac_quality": "AC Quality", "test_data": "Test Data", "environment": "Environment", "automation": "Automation"}
    dim_avgs = {}
    for dk in dim_names:
        dim_avgs[dk] = round(sum(ps.get(dk, 0) for ps in per_story) / max(len(per_story), 1), 1)
    weakest = min(dim_avgs, key=dim_avgs.get) if dim_avgs else "ac_quality"
    weak_stories = [ps["story_id"] for ps in per_story if ps.get(weakest, 0) <= 2][:5]
    if dim_avgs.get(weakest, 5) <= 3:
        reason = f"Weakest dimension: {dim_names[weakest]} (avg {dim_avgs[weakest]}/5)"
        if weak_stories:
            suggested_fix = f"Improve {dim_names[weakest].lower()} for: {', '.join(weak_stories)}"
        else:
            suggested_fix = f"Improve {dim_names[weakest].lower()} across all stories"
    else:
        reason = f"All test readiness dimensions adequate (avg {avg_score}/100)"
        suggested_fix = "No action needed"

    return {
        "gate_name": "Test Readiness",
        "gate_id": "gate_8_test_readiness",
        "score": avg_score,
        "pass": avg_score >= 80,
        "threshold": 80,
        "per_story": per_story,
        "reason": reason,
        "suggested_fix": suggested_fix,
        "details": f"Average test readiness: {avg_score}/100 (4 dimensions: AC, Data, Env, Automation)",
    }


def _score_ac_quality(text: str, acceptance_criteria) -> int:
    """Score acceptance criteria quality (1-5)."""
    score = 1

    # Check for Given/When/Then structure
    gwt_count = len(re.findall(r"\b(given|when|then)\b", text, re.IGNORECASE))
    if gwt_count >= 3:
        score += 2
    elif gwt_count >= 1:
        score += 1

    # Check for measurability
    measurable = len(re.findall(
        r"\b(within \d|at least \d|no more than|exactly \d|maximum|minimum|\d+\s*%|\d+\s*seconds?|\d+\s*ms)\b",
        text, re.IGNORECASE,
    ))
    if measurable >= 2:
        score += 1
    if measurable >= 1:
        score += 0.5

    # Check AC count
    ac_list = acceptance_criteria if isinstance(acceptance_criteria, list) else []
    if len(ac_list) >= 3:
        score += 0.5

    return min(5, round(score))


def _score_dimension(text: str, pattern: re.Pattern) -> int:
    """Score a dimension 1-5 based on keyword density."""
    matches = len(pattern.findall(text))
    if matches >= 5:
        return 5
    elif matches >= 3:
        return 4
    elif matches >= 2:
        return 3
    elif matches >= 1:
        return 2
    return 1
