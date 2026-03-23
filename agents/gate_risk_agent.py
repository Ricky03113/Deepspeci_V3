"""Gate 9: Risk Assessment — 4-factor deterministic risk scoring.

Factors (from Rules.md RISK_WEIGHTS):
  - Complexity      (30%): Scope breadth, integration count, logic complexity
  - Business Impact (40%): Critical path references, revenue/compliance mentions
  - Tech Debt       (20%): Legacy refs, workaround mentions, TODO/HACK patterns
  - Data Sensitivity(10%): PII, financial data, health data mentions

Formula: (C×0.30 + I×0.40 + T×0.20 + D×0.10) × 5
Risk levels: Critical 20-25, High 15-19, Medium 10-14, Low 5-9
"""

import re

_COMPLEXITY_PATTERNS = re.compile(
    r"\b(complex|multiple systems?|integration|orchestrat|workflow|microservice|distributed|cross-team|cross-platform|multi-step|concurrent|parallel|async|batch|real.?time|streaming)\b",
    re.IGNORECASE,
)
_IMPACT_PATTERNS = re.compile(
    r"\b(critical|revenue|compliance|regulation|sla|uptime|availability|customer.?facing|production|business.?critical|mission.?critical|legal|penalty|fine|audit|deadline)\b",
    re.IGNORECASE,
)
_TECHDEBT_PATTERNS = re.compile(
    r"\b(legacy|workaround|hack|todo|fixme|technical debt|deprecated|refactor|migration|backward.?compat|monolith|manual process)\b",
    re.IGNORECASE,
)
_SENSITIVITY_PATTERNS = re.compile(
    r"\b(pii|personal data|ssn|credit card|payment|financial|health|hipaa|gdpr|encrypt|sensitive|confidential|secret|password|credential|token|phi|protected health)\b",
    re.IGNORECASE,
)


def evaluate_risk(stories: list, domain: str = "general") -> dict:
    """Run Gate 9: Risk assessment evaluation.

    Args:
        stories: List of user story dicts
        domain: Detected domain for context-aware scoring

    Returns:
        Standardized gate result dict with risk_level and per_story breakdown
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

        complexity = _score_factor(text, _COMPLEXITY_PATTERNS)
        impact = _score_factor(text, _IMPACT_PATTERNS)
        tech_debt = _score_factor(text, _TECHDEBT_PATTERNS)
        sensitivity = _score_factor(text, _SENSITIVITY_PATTERNS)

        # Domain boost for regulated industries
        if domain in ("healthcare", "finance", "banking", "insurance"):
            sensitivity = min(5, sensitivity + 1)
            impact = min(5, impact + 1)

        raw = (
            complexity * 0.30
            + impact * 0.40
            + tech_debt * 0.20
            + sensitivity * 0.10
        )
        risk_score = round(raw * 5)
        risk_level = _classify_risk(risk_score)

        per_story.append({
            "story_id": s.get("story_id", "?"),
            "complexity": complexity,
            "business_impact": impact,
            "tech_debt": tech_debt,
            "data_sensitivity": sensitivity,
            "risk_score": risk_score,
            "risk_level": risk_level,
        })

    avg_risk = round(sum(ps["risk_score"] for ps in per_story) / max(len(per_story), 1))
    critical = [ps for ps in per_story if ps["risk_level"] == "critical"]
    high = [ps for ps in per_story if ps["risk_level"] == "high"]

    # Normalize to 0-100 quality scale (inverted: low risk = high quality score)
    # Risk 5 (lowest) → quality 100, Risk 25 (highest) → quality 0
    quality_score = max(0, min(100, round((1 - (avg_risk - 5) / 20) * 100)))

    # Build reason and suggested_fix
    if critical:
        ids = ", ".join(ps["story_id"] for ps in critical[:5])
        reason = f"{len(critical)} critical-risk stories: {ids}"
        suggested_fix = f"Mitigate critical risks in: {ids}"
    elif high:
        ids = ", ".join(ps["story_id"] for ps in high[:5])
        reason = f"{len(high)} high-risk stories: {ids}"
        suggested_fix = f"Review and mitigate risks in: {ids}"
    else:
        reason = f"Overall risk level: {_classify_risk(avg_risk)} (avg {avg_risk}/25)"
        suggested_fix = "No action needed"

    return {
        "gate_name": "Risk Assessment",
        "gate_id": "gate_9_risk",
        "score": quality_score,
        "pass": len(critical) == 0,
        "threshold": 75,
        "risk_score_raw": avg_risk,
        "overall_risk_level": _classify_risk(avg_risk),
        "per_story": per_story,
        "critical_count": len(critical),
        "high_count": len(high),
        "reason": reason,
        "suggested_fix": suggested_fix,
        "details": f"Risk: {avg_risk}/25 ({_classify_risk(avg_risk)}) → quality={quality_score}/100. "
                   f"Critical: {len(critical)}, High: {len(high)}",
    }


def _score_factor(text: str, pattern: re.Pattern) -> int:
    """Score a risk factor 1-5 based on keyword matches."""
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


def _classify_risk(score: int) -> str:
    """Map numeric risk score to level."""
    if score >= 20:
        return "critical"
    elif score >= 15:
        return "high"
    elif score >= 10:
        return "medium"
    return "low"
