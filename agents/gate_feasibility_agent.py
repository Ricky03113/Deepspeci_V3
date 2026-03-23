"""Gate 5: Technical Feasibility — 5-dimension assessment.

Dimensions (1-5 scale):
  Architectural Fit     (25%) — fits existing architecture
  Technology Readiness  (20%) — mature, available tech
  Integration Complexity(20%) — integration points defined
  Data Migration/Impact (15%) — data changes needed
  Scalability/Perf      (20%) — proven to scale

Formula: (Arch×0.25 + Tech×0.20 + Integ×0.20 + Data×0.15 + Scale×0.20) × 20
Pass threshold: score >= 75%
"""

import re


_INTEGRATION_KEYWORDS = re.compile(
    r"\b(api|rest|graphql|webhook|integration|interface|endpoint|service|"
    r"microservice|message\s*queue|kafka|rabbitmq|grpc|soap|sdk|plugin)\b",
    re.IGNORECASE,
)

_SCALABILITY_KEYWORDS = re.compile(
    r"\b(scalab|concurrent|throughput|latency|performance|load|capacity|"
    r"cache|cdn|horizontal|vertical|shard|partition|replicate|cluster)\b",
    re.IGNORECASE,
)

_DATA_KEYWORDS = re.compile(
    r"\b(migrat|transform|etl|schema|database|table|column|field|"
    r"data\s*model|mapping|import|export|convert|legacy)\b",
    re.IGNORECASE,
)

_TECH_KEYWORDS = re.compile(
    r"\b(aws|azure|gcp|docker|kubernetes|redis|postgres|mysql|mongodb|"
    r"react|angular|vue|node|python|java|terraform|ci[/ ]cd|jenkins|"
    r"github|gitlab|cloud|saas|paas|serverless|lambda)\b",
    re.IGNORECASE,
)


def _score_dimension(stories: list, pattern: re.Pattern, no_match_score: int = 4) -> int:
    """Score a dimension based on keyword presence across stories."""
    full_text = " ".join(
        s.get("description", "") + " " + " ".join(s.get("acceptance_criteria", []))
        for s in stories if isinstance(s, dict)
    )
    matches = len(set(m.lower() for m in pattern.findall(full_text)))
    if matches >= 3:
        return 3  # Complex — many integration/data/tech references
    elif matches >= 1:
        return 4  # Moderate — some references
    else:
        return no_match_score  # No references — assume standard fit


def evaluate_feasibility(stories: list, domain: str = "General software") -> dict:
    """Run Gate 5: Technical feasibility evaluation.

    Returns:
        {
            "gate_name": "Technical Feasibility",
            "gate_id": "gate_5_feasibility",
            "score": 0-100,
            "pass": True/False,
            "threshold": 75,
            "dimensions": {...},
            "details": str,
        }
    """
    # Score each dimension
    arch_score = 4  # Default: assume minor adaptations (most requirements fit)
    tech_score = _score_dimension(stories, _TECH_KEYWORDS, no_match_score=5)
    integ_score = _score_dimension(stories, _INTEGRATION_KEYWORDS, no_match_score=5)
    data_score = _score_dimension(stories, _DATA_KEYWORDS, no_match_score=5)
    scale_score = _score_dimension(stories, _SCALABILITY_KEYWORDS, no_match_score=4)

    # Weighted calculation
    weighted = (
        arch_score * 0.25 +
        tech_score * 0.20 +
        integ_score * 0.20 +
        data_score * 0.15 +
        scale_score * 0.20
    )
    score = round(weighted * 20)
    score = max(0, min(100, score))

    dimensions = {
        "architectural_fit": arch_score,
        "technology_readiness": tech_score,
        "integration_complexity": integ_score,
        "data_migration": data_score,
        "scalability": scale_score,
    }

    # Build reason and suggested_fix from weakest dimension
    weakest = min(dimensions, key=dimensions.get)
    weakest_score = dimensions[weakest]
    dim_labels = {
        "architectural_fit": "Architectural Fit",
        "technology_readiness": "Technology Readiness",
        "integration_complexity": "Integration Complexity",
        "data_migration": "Data Migration",
        "scalability": "Scalability",
    }
    if weakest_score <= 3:
        reason = f"Weakest dimension: {dim_labels[weakest]} ({weakest_score}/5)"
        suggested_fix = f"Address {dim_labels[weakest].lower()} concerns — add specifics to stories"
    else:
        reason = f"All feasibility dimensions adequate (weakest: {dim_labels[weakest]} {weakest_score}/5)"
        suggested_fix = "No action needed"

    return {
        "gate_name": "Technical Feasibility",
        "gate_id": "gate_5_feasibility",
        "score": score,
        "pass": score >= 75,
        "threshold": 75,
        "dimensions": dimensions,
        "reason": reason,
        "suggested_fix": suggested_fix,
        "details": f"Feasibility: {score}% (Arch={arch_score}, Tech={tech_score}, Integ={integ_score}, Data={data_score}, Scale={scale_score})",
    }
