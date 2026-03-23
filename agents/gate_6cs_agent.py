"""Gate 1: 6Cs Quality Check — deterministic scoring.

Scores each user story on 6 dimensions (1-5 scale):
  C1: Clarity      (20%) — no vague verbs, specific actors, precise conditions
  C2: Completeness (20%) — inputs/outputs, preconditions, error handling, business rules
  C3: Consistency  (15%) — terminology consistent, no conflicting rules
  C4: Correctness  (15%) — reflects business need, domain rules accurate
  C5: Checkable    (15%) — Gherkin AC, verifiable outcomes, test data identifiable
  C6: Context      (15%) — domain context, regulatory env, user roles, integration points

Pass threshold: score >= 85%
Formula: (C1×0.20 + C2×0.20 + C3×0.15 + C4×0.15 + C5×0.15 + C6×0.15) × 20
"""

import re

_VAGUE_WORDS = {
    "quickly", "fast", "easily", "simple", "efficient", "scalable",
    "user-friendly", "intuitive", "flexible", "robust", "seamless",
    "various", "appropriate", "adequate", "reasonable", "significant",
    "optimal", "better", "improved", "enhanced", "good", "nice",
    "proper", "effective", "etc", "timely", "handle", "process",
    "manage", "high-quality", "performant", "modern", "minimal",
    "maximum", "sufficient", "large", "small", "as needed",
}

_VAGUE_RE = re.compile(
    r"\b(" + "|".join(re.escape(w) for w in _VAGUE_WORDS) + r")\b",
    re.IGNORECASE,
)

_GWT_RE = re.compile(r"\bgiven\b.*\bwhen\b.*\bthen\b", re.IGNORECASE | re.DOTALL)
_ROLE_RE = re.compile(r"\bAs\s+a\s+\w+", re.IGNORECASE)
_WANT_RE = re.compile(r"\bI\s+want\b", re.IGNORECASE)
_BENEFIT_RE = re.compile(r"\bSo\s+that\b", re.IGNORECASE)
_MEASURABLE_RE = re.compile(
    r"\b(\d+\s*(%|seconds?|minutes?|ms|MB|GB|items?|rows?|users?|requests?|days?))\b",
    re.IGNORECASE,
)


def _score_clarity(story: dict) -> tuple[int, list]:
    """Score clarity (1-5): no vague verbs, specific actors, precise conditions."""
    desc = story.get("description", "")
    acs = story.get("acceptance_criteria", [])
    full_text = f"{desc} {' '.join(acs if isinstance(acs, list) else [])}"
    issues = []

    vague_matches = _VAGUE_RE.findall(full_text)
    vague_count = len(set(m.lower() for m in vague_matches))

    has_role = bool(_ROLE_RE.search(desc))
    has_want = bool(_WANT_RE.search(desc))

    if vague_count >= 5:
        score = 1
        issues.append(f"Many vague terms ({vague_count})")
    elif vague_count >= 3:
        score = 2
        issues.append(f"Several vague terms ({vague_count})")
    elif vague_count >= 1:
        score = 3
        issues.append(f"Some vague terms: {', '.join(set(m.lower() for m in vague_matches))}")
    elif not has_role or not has_want:
        score = 4
        if not has_role:
            issues.append("No specific actor/role identified")
        if not has_want:
            issues.append("No clear action statement")
    else:
        score = 5

    return score, issues


def _score_completeness(story: dict) -> tuple[int, list]:
    """Score completeness (1-5): all info present, no gaps."""
    desc = story.get("description", "")
    acs = story.get("acceptance_criteria", [])
    issues = []

    has_role = bool(_ROLE_RE.search(desc))
    has_want = bool(_WANT_RE.search(desc))
    has_benefit = bool(_BENEFIT_RE.search(desc))
    ac_count = len(acs) if isinstance(acs, list) else 0

    completeness_count = sum([has_role, has_want, has_benefit, ac_count >= 2])

    if completeness_count == 4:
        # Check for error/edge case handling in ACs
        ac_text = " ".join(acs) if isinstance(acs, list) else ""
        has_negative = any(w in ac_text.lower() for w in ["invalid", "error", "fail", "denied", "reject", "not", "incorrect"])
        if has_negative:
            score = 5
        else:
            score = 4
            issues.append("No negative/error scenarios in acceptance criteria")
    elif completeness_count == 3:
        score = 3
        if not has_benefit:
            issues.append("Missing business benefit (So that...)")
        if ac_count < 2:
            issues.append("Fewer than 2 acceptance criteria")
    elif completeness_count == 2:
        score = 2
        issues.append("Significant gaps in story structure")
    else:
        score = 1
        issues.append("Major missing pieces (role, action, benefit, or criteria)")

    return score, issues


def _score_consistency(story: dict, all_stories: list) -> tuple[int, list]:
    """Score consistency (1-5): no contradictions, consistent terminology."""
    issues = []
    # Check for internal contradictions (enable/disable, allow/block etc.)
    desc = story.get("description", "").lower()
    contradiction_pairs = [
        ("enable", "disable"), ("allow", "block"), ("public", "private"),
        ("required", "optional"), ("synchronous", "asynchronous"),
        ("encrypt", "plain text"),
    ]
    has_contradiction = False
    for a, b in contradiction_pairs:
        if a in desc and b in desc:
            has_contradiction = True
            issues.append(f"Internal contradiction: '{a}' and '{b}'")

    if has_contradiction:
        return 2, issues
    return 5, issues


def _score_correctness(story: dict) -> tuple[int, list]:
    """Score correctness (1-5): reflects business need, domain rules accurate."""
    desc = story.get("description", "")
    issues = []

    has_role = bool(_ROLE_RE.search(desc))
    has_want = bool(_WANT_RE.search(desc))
    has_benefit = bool(_BENEFIT_RE.search(desc))

    if has_role and has_want and has_benefit:
        score = 5
    elif has_role and has_want:
        score = 4
        issues.append("Missing explicit business benefit")
    elif has_role or has_want:
        score = 3
        issues.append("Story format incomplete — hard to verify business intent")
    else:
        score = 2
        issues.append("Story doesn't follow user story format — correctness unverifiable")

    return score, issues


def _score_checkable(story: dict) -> tuple[int, list]:
    """Score checkable (1-5): Gherkin AC, verifiable outcomes, test data."""
    acs = story.get("acceptance_criteria", [])
    issues = []

    if not acs or not isinstance(acs, list):
        return 1, ["No acceptance criteria defined"]

    ac_text = " ".join(acs)
    has_gwt = bool(_GWT_RE.search(ac_text))
    has_measurable = bool(_MEASURABLE_RE.search(ac_text))
    ac_count = len(acs)

    if has_gwt and has_measurable and ac_count >= 2:
        score = 5
    elif has_gwt and ac_count >= 2:
        score = 4
        issues.append("No measurable thresholds in criteria")
    elif has_gwt or ac_count >= 2:
        score = 3
        if not has_gwt:
            issues.append("No Given/When/Then format")
    elif ac_count >= 1:
        score = 2
        issues.append("Limited acceptance criteria, not fully testable")
    else:
        score = 1
        issues.append("No acceptance criteria")

    return score, issues


def _score_context(story: dict, domain: str) -> tuple[int, list]:
    """Score context (1-5): domain context, regulatory env, user roles."""
    desc = story.get("description", "")
    acs = story.get("acceptance_criteria", [])
    full_text = f"{desc} {' '.join(acs if isinstance(acs, list) else [])}".lower()
    issues = []

    has_role = bool(_ROLE_RE.search(desc))
    has_domain_ref = domain.lower() != "general software" and any(
        w in full_text for w in domain.lower().split()
    )
    # Check for integration/system references
    has_integration = any(w in full_text for w in [
        "api", "system", "database", "service", "module", "integration",
        "endpoint", "interface", "component", "platform",
    ])

    context_count = sum([has_role, has_domain_ref or domain.lower() == "general software", has_integration])

    if context_count >= 3:
        score = 5
    elif context_count == 2:
        score = 4
    elif context_count == 1:
        score = 3
        issues.append("Limited context — domain or integration points not referenced")
    else:
        score = 2
        issues.append("Insufficient context — no domain, role, or integration references")

    return score, issues


def evaluate_6cs(stories: list, domain: str = "General software",
                 nlp_data: dict = None, ambiguity_report: list = None,
                 conflict_report: list = None) -> dict:
    """Run Gate 1: 6Cs quality evaluation on all stories.

    Returns:
        {
            "gate_name": "6Cs Quality Check",
            "gate_id": "gate_1_6cs",
            "score": 0-100,
            "pass": True/False,
            "threshold": 85,
            "per_story": [...],
            "dimensions": {...},
            "details": "..."
        }
    """
    from config.gate_config import get_sixcs_weights

    SIXCS_WEIGHTS = get_sixcs_weights()
    per_story = []
    dim_totals = {d: 0 for d in SIXCS_WEIGHTS}
    n = max(len(stories), 1)

    for story in stories:
        if not isinstance(story, dict):
            continue

        sid = story.get("story_id", "?")
        c1, c1_issues = _score_clarity(story)
        c2, c2_issues = _score_completeness(story)
        c3, c3_issues = _score_consistency(story, stories)
        c4, c4_issues = _score_correctness(story)
        c5, c5_issues = _score_checkable(story)
        c6, c6_issues = _score_context(story, domain)

        # Apply ambiguity report penalty to clarity
        if ambiguity_report:
            for a in ambiguity_report:
                if isinstance(a, dict) and a.get("story_id") == sid:
                    issue_count = len(a.get("issues", []))
                    if issue_count > 0:
                        c1 = max(1, c1 - 1)

        # Apply conflict report penalty to consistency
        if conflict_report:
            for c in conflict_report:
                if isinstance(c, dict) and sid in c.get("story_ids", []):
                    c3 = max(1, c3 - 1)

        dims = {
            "clarity": c1, "completeness": c2, "consistency": c3,
            "correctness": c4, "checkable": c5, "context": c6,
        }

        weighted = sum(dims[d] * SIXCS_WEIGHTS[d] for d in SIXCS_WEIGHTS)
        story_score = round(weighted * 20)  # scale to 0-100

        all_issues = c1_issues + c2_issues + c3_issues + c4_issues + c5_issues + c6_issues

        per_story.append({
            "story_id": sid,
            "dimensions": dims,
            "score": story_score,
            "issues": all_issues,
        })

        for d in SIXCS_WEIGHTS:
            dim_totals[d] += dims[d]

    # Aggregate
    dim_averages = {d: round(dim_totals[d] / n, 2) for d in SIXCS_WEIGHTS}
    overall_weighted = sum(dim_averages[d] * SIXCS_WEIGHTS[d] for d in SIXCS_WEIGHTS)
    overall_score = round(overall_weighted * 20)
    overall_score = max(0, min(100, overall_score))

    # Build reason and suggested_fix from per-story issues
    all_issues = []
    stories_with_issues = set()
    for ps in per_story:
        if ps["issues"]:
            stories_with_issues.add(ps["story_id"])
            all_issues.extend(ps["issues"])

    weakest_dim = min(dim_averages, key=dim_averages.get) if dim_averages else "clarity"
    issue_count = len(all_issues)
    reason = (
        f"{issue_count} issues across {len(stories_with_issues)} stories; "
        f"weakest dimension: {weakest_dim} ({dim_averages.get(weakest_dim, 0)}/5)"
    ) if issue_count > 0 else "All stories meet 6Cs quality standards"

    fix_parts = []
    for ps in per_story:
        if ps["issues"]:
            fix_parts.append(f"{ps['story_id']}: {'; '.join(ps['issues'][:2])}")
    suggested_fix = "; ".join(fix_parts[:5]) if fix_parts else "No action needed"

    return {
        "gate_name": "6Cs Quality Check",
        "gate_id": "gate_1_6cs",
        "score": overall_score,
        "pass": overall_score >= 85,
        "threshold": 85,
        "per_story": per_story,
        "dimensions": dim_averages,
        "reason": reason,
        "suggested_fix": suggested_fix,
        "details": f"6Cs score: {overall_score}% (Clarity={dim_averages.get('clarity',0)}, Completeness={dim_averages.get('completeness',0)}, Consistency={dim_averages.get('consistency',0)}, Correctness={dim_averages.get('correctness',0)}, Checkable={dim_averages.get('checkable',0)}, Context={dim_averages.get('context',0)})",
    }
