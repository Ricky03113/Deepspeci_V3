"""Quality Gate Orchestrator — runs all 9 deterministic gates and computes overall score.

Entry point: `run_all_gates(...)` returns a consolidated gate report used by
the pre- and post-refinement nodes.

Gate execution is deterministic (no LLM calls) and targets < 1s total.
"""

from config.gate_config import get_gate_config, is_gate_enabled

from agents.gate_6cs_agent import evaluate_6cs
from agents.gate_regulatory_agent import evaluate_regulatory
from agents.gate_moscow_agent import evaluate_moscow
from agents.gate_okr_agent import evaluate_okr
from agents.gate_feasibility_agent import evaluate_feasibility
from agents.gate_security_agent import evaluate_security
from agents.gate_duplicate_resolution_agent import evaluate_duplicates
from agents.gate_test_readiness_agent import evaluate_test_readiness
from agents.gate_risk_agent import evaluate_risk


def run_all_gates(
    stories: list,
    domain: str = "general",
    nlp_data: dict = None,
    ambiguity_report: list = None,
    conflict_report: list = None,
    testability_report: list = None,
) -> dict:
    """Execute all 9 quality gates and compute overall weighted score.

    Args:
        stories:            List of user story dicts
        domain:             Detected domain string
        nlp_data:           NLP preprocess results (for Gate 1 integration)
        ambiguity_report:   Ambiguity agent results (for Gate 1 clarity)
        conflict_report:    Conflict agent results (for Gate 1 consistency)
        testability_report: Testability agent results (for Gate 8 integration)

    Returns:
        {
            "overall_score":   float,     # weighted 0-100
            "overall_pass":    bool,
            "gates_passed":    int,
            "gates_total":     9,
            "gate_results":    {gate_id: gate_result_dict, ...},
            "blocking_gates":  [gate_ids that failed],
        }
    """
    nlp_data = nlp_data or {}
    ambiguity_report = ambiguity_report or []
    conflict_report = conflict_report or []
    testability_report = testability_report or []

    gate_results = {}

    # Gate dispatch table — each entry: (gate_id, callable, args)
    _gate_dispatch = [
        ("gate_1_6cs",            lambda: evaluate_6cs(stories, domain, nlp_data, ambiguity_report, conflict_report)),
        ("gate_2_regulatory",     lambda: evaluate_regulatory(stories, domain)),
        ("gate_3_moscow",         lambda: evaluate_moscow(stories)),
        ("gate_4_okr",            lambda: evaluate_okr(stories, domain)),
        ("gate_5_feasibility",    lambda: evaluate_feasibility(stories, domain)),
        ("gate_6_security",       lambda: evaluate_security(stories, domain)),
        ("gate_7_duplicate",      lambda: evaluate_duplicates(stories, nlp_data)),
        ("gate_8_test_readiness", lambda: evaluate_test_readiness(stories, testability_report)),
        ("gate_9_risk",           lambda: evaluate_risk(stories, domain)),
    ]

    for gate_id, gate_fn in _gate_dispatch:
        if not is_gate_enabled(gate_id):
            print(f"   [Gate] {gate_id} SKIPPED (disabled in config)")
            continue
        gate_results[gate_id] = gate_fn()

    # Compute overall weighted score
    overall_score = _compute_overall_score(gate_results)

    blocking = [
        gid for gid, gr in gate_results.items()
        if not gr.get("pass", True)
    ]
    passed = sum(1 for gr in gate_results.values() if gr.get("pass", False))

    cfg = get_gate_config()
    overall_threshold = cfg.get("overall", {}).get("min", 90)

    return {
        "overall_score": overall_score,
        "overall_pass": overall_score >= overall_threshold and len(blocking) == 0,
        "gates_passed": passed,
        "gates_total": len(gate_results),
        "gate_results": gate_results,
        "blocking_gates": blocking,
    }


def _compute_overall_score(gate_results: dict) -> float:
    """Weighted average of gate scores using QUALITY_GATE_THRESHOLDS weights.

    Gates with weight=0.00 (e.g. duplicate) are pass/fail only and don't
    affect the numeric average. Gates marked as not applicable are also
    excluded from the weighted calculation.
    """
    weighted_sum = 0.0
    total_weight = 0.0
    thresholds = get_gate_config()

    for gate_id, result in gate_results.items():
        cfg = thresholds.get(gate_id, {})
        weight = cfg.get("weight", 0.0)
        if weight <= 0:
            continue

        # Skip inapplicable gates from weighted average
        if result.get("applicable") is False:
            continue

        score = result.get("score", 0)
        weighted_sum += score * weight
        total_weight += weight

        # Debug logging
        print(f"   [Gate] {result.get('gate_name', gate_id)}: score={score} "
              f"threshold={result.get('threshold', '?')} "
              f"pass={result.get('pass', '?')} weight={weight}")

    if total_weight > 0:
        overall = round(weighted_sum / total_weight, 1)
    else:
        overall = 0.0

    print(f"   [Gates] Overall weighted score: {overall}/100 "
          f"(weighted_sum={round(weighted_sum, 1)}, total_weight={round(total_weight, 2)})")
    return overall
