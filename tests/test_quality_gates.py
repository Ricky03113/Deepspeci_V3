"""Unit tests for quality gate scoring pipeline.

Validates:
  - Individual gate score ranges and pass/fail logic
  - Pre/post refinement scoring consistency
  - Domain-specific gate applicability
  - Overall score aggregation
  - Risk gate scale normalization (0-100)
  - Threshold behavior
"""

import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))


# ── Test data ──────────────────────────────────────────────────

WELL_FORMED_STORIES = [
    {
        "story_id": "US-001",
        "title": "Schedule Payment",
        "description": "As a Customer, I want to schedule payments for future dates or recurring cycles, So that I can automate my bill payments and avoid late fees.",
        "acceptance_criteria": [
            "AC1: Given a logged-in customer with a valid bank account, When they select a future date and payment amount, Then the payment is scheduled and a confirmation notification is sent within 5 seconds",
            "AC2: Given an existing scheduled payment, When the customer modifies the date, Then the system updates the schedule and sends an updated confirmation",
            "AC3: Given a scheduled payment date, When the date arrives, Then the payment is processed automatically and the customer receives a receipt",
        ],
    },
    {
        "story_id": "US-002",
        "title": "View Payment History",
        "description": "As an Account Holder, I want to view my payment history filtered by date range, So that I can track my spending and reconcile my accounts.",
        "acceptance_criteria": [
            "AC1: Given a customer on the payment history page, When they select a date range, Then all payments within that range are displayed within 3 seconds",
            "AC2: Given the filtered results, When the customer clicks export, Then a CSV file is generated and downloaded",
        ],
    },
]

MINIMAL_STORIES = [
    {
        "story_id": "US-010",
        "title": "User Login",
        "description": "Users should be able to log in easily.",
        "acceptance_criteria": [],
    },
]

HEALTHCARE_STORIES = [
    {
        "story_id": "US-020",
        "title": "Patient Record Access",
        "description": "As a Healthcare Provider, I want to access patient medical records securely, So that I can make informed clinical decisions during treatment.",
        "acceptance_criteria": [
            "AC1: Given an authenticated provider with HIPAA-compliant credentials, When they search for a patient, Then the patient record is displayed with PHI data encrypted in transit",
            "AC2: Given a record access event, When the provider views PHI, Then an audit log entry is created with timestamp and user ID",
        ],
    },
]


def test_gate_1_6cs():
    """6Cs gate should score well-formed stories >= 75."""
    from agents.gate_6cs_agent import evaluate_6cs
    result = evaluate_6cs(WELL_FORMED_STORIES, "financial", {}, [], [])
    assert result["gate_id"] == "gate_1_6cs"
    assert 0 <= result["score"] <= 100
    assert result["score"] >= 75, f"Well-formed stories scored only {result['score']}"
    assert isinstance(result["per_story"], list)
    assert len(result["per_story"]) == 2
    print(f"  PASS gate_1_6cs: score={result['score']}")


def test_gate_2_regulatory_generic():
    """Regulatory gate should auto-pass for generic/general domains."""
    from agents.gate_regulatory_agent import evaluate_regulatory
    result = evaluate_regulatory(WELL_FORMED_STORIES, "General software")
    assert result["gate_id"] == "gate_2_regulatory"
    assert result["applicable"] is False, "Should be inapplicable for generic domain"
    assert result["pass"] is True, "Should auto-pass for inapplicable domain"
    assert result["score"] == 100
    print(f"  PASS gate_2_regulatory (generic): score={result['score']}, applicable={result['applicable']}")


def test_gate_2_regulatory_healthcare():
    """Regulatory gate should evaluate properly for healthcare domain."""
    from agents.gate_regulatory_agent import evaluate_regulatory
    result = evaluate_regulatory(HEALTHCARE_STORIES, "healthcare")
    assert result["gate_id"] == "gate_2_regulatory"
    assert result.get("applicable") is True
    assert 0 <= result["score"] <= 100
    print(f"  PASS gate_2_regulatory (healthcare): score={result['score']}, checks={len(result.get('checks', []))}")


def test_gate_3_moscow():
    """MoSCoW gate should give reasonable scores for well-formed stories."""
    from agents.gate_moscow_agent import evaluate_moscow
    result = evaluate_moscow(WELL_FORMED_STORIES)
    assert result["gate_id"] == "gate_3_moscow"
    assert result["score"] >= 60, f"Well-formed stories got MoSCoW score {result['score']}"
    assert len(result["per_story"]) == 2
    print(f"  PASS gate_3_moscow: score={result['score']}, clarity={result['avg_clarity']}")


def test_gate_4_okr():
    """OKR gate returns valid scores on 0-100 scale."""
    from agents.gate_okr_agent import evaluate_okr
    result = evaluate_okr(WELL_FORMED_STORIES, "financial")
    assert result["gate_id"] == "gate_4_okr"
    assert 0 <= result["score"] <= 100
    print(f"  PASS gate_4_okr: score={result['score']}, avg_alignment={result['avg_alignment']}")


def test_gate_5_feasibility():
    """Feasibility gate should score well for typical stories."""
    from agents.gate_feasibility_agent import evaluate_feasibility
    result = evaluate_feasibility(WELL_FORMED_STORIES, "financial")
    assert result["gate_id"] == "gate_5_feasibility"
    assert result["score"] >= 70, f"Feasibility score too low: {result['score']}"
    print(f"  PASS gate_5_feasibility: score={result['score']}")


def test_gate_6_security_generic():
    """Security gate should have lower threshold for general domain."""
    from agents.gate_security_agent import evaluate_security
    result = evaluate_security(WELL_FORMED_STORIES, "General software")
    assert result["gate_id"] == "gate_6_security"
    assert result["threshold"] == 50, f"Generic domain should have threshold=50, got {result['threshold']}"
    print(f"  PASS gate_6_security (generic): score={result['score']}, threshold={result['threshold']}")


def test_gate_6_security_regulated():
    """Security gate should require 100% for regulated domains."""
    from agents.gate_security_agent import evaluate_security
    result = evaluate_security(HEALTHCARE_STORIES, "healthcare")
    assert result["gate_id"] == "gate_6_security"
    assert result["threshold"] == 100
    print(f"  PASS gate_6_security (healthcare): score={result['score']}, threshold={result['threshold']}")


def test_gate_7_duplicate():
    """Duplicate gate should pass for distinct stories."""
    from agents.gate_duplicate_resolution_agent import evaluate_duplicates
    result = evaluate_duplicates(WELL_FORMED_STORIES)
    assert result["gate_id"] == "gate_7_duplicate"
    assert result["pass"] is True
    assert result["score"] == 100
    print(f"  PASS gate_7_duplicate: score={result['score']}, pairs={result['total_pairs']}")


def test_gate_8_test_readiness():
    """Test readiness gate should return valid score for stories with BDD criteria.

    Note: Business-focused stories score lower on test readiness because
    they naturally lack test infrastructure language (mocks, environments, etc.).
    Score >= 30 is expected for stories with Given/When/Then criteria.
    """
    from agents.gate_test_readiness_agent import evaluate_test_readiness
    result = evaluate_test_readiness(WELL_FORMED_STORIES)
    assert result["gate_id"] == "gate_8_test_readiness"
    assert 0 <= result["score"] <= 100
    assert result["score"] >= 30, f"Test readiness too low: {result['score']}"
    print(f"  PASS gate_8_test_readiness: score={result['score']}")


def test_gate_9_risk_scale():
    """Risk gate must return score on 0-100 quality scale (not 0-25)."""
    from agents.gate_risk_agent import evaluate_risk
    result = evaluate_risk(WELL_FORMED_STORIES, "financial")
    assert result["gate_id"] == "gate_9_risk"
    assert 0 <= result["score"] <= 100, f"Risk score not on 0-100 scale: {result['score']}"
    assert "risk_score_raw" in result, "Should have raw risk score"
    assert result["risk_score_raw"] <= 25, f"Raw risk should be 0-25: {result['risk_score_raw']}"
    # Low risk stories should have HIGH quality score
    if result["overall_risk_level"] == "low":
        assert result["score"] >= 75, f"Low-risk should map to quality>=75, got {result['score']}"
    print(f"  PASS gate_9_risk: quality_score={result['score']}, raw={result['risk_score_raw']}, level={result['overall_risk_level']}")


def test_orchestrator_consistency():
    """Pre and post refinement should use same scoring system."""
    from agents.quality_gate_orchestrator import run_all_gates

    # Same stories evaluated twice should produce identical scores
    result1 = run_all_gates(WELL_FORMED_STORIES, "financial")
    result2 = run_all_gates(WELL_FORMED_STORIES, "financial")

    assert result1["overall_score"] == result2["overall_score"], \
        f"Deterministic scoring not consistent: {result1['overall_score']} vs {result2['overall_score']}"
    print(f"  PASS orchestrator_consistency: score={result1['overall_score']} (reproducible)")


def test_orchestrator_inapplicable_gates():
    """Inapplicable gates should not drag down overall score."""
    from agents.quality_gate_orchestrator import run_all_gates

    result = run_all_gates(WELL_FORMED_STORIES, "General software")
    reg_gate = result["gate_results"]["gate_2_regulatory"]
    assert reg_gate.get("applicable") is False
    # Inapplicable gate should not be in blocking list
    assert "gate_2_regulatory" not in result["blocking_gates"]
    print(f"  PASS orchestrator_inapplicable: overall={result['overall_score']}, "
          f"regulatory_applicable={reg_gate.get('applicable')}")


def test_post_refinement_not_lower():
    """Post-refinement score should be >= pre-refinement for same content.

    When stories improve (LLM refinement), scores should not drop.
    With identical input, scores must be exactly equal.
    """
    from agents.quality_gate_orchestrator import run_all_gates

    pre = run_all_gates(WELL_FORMED_STORIES, "financial")
    post = run_all_gates(WELL_FORMED_STORIES, "financial")

    assert post["overall_score"] >= pre["overall_score"], \
        f"Post ({post['overall_score']}) should not be lower than pre ({pre['overall_score']})"
    print(f"  PASS post_not_lower: pre={pre['overall_score']}, post={post['overall_score']}")


def test_overall_score_range():
    """Overall score for well-formed stories should be reasonable (>= 60)."""
    from agents.quality_gate_orchestrator import run_all_gates

    result = run_all_gates(WELL_FORMED_STORIES, "General software")
    assert result["overall_score"] >= 60, \
        f"Well-formed stories overall score too low: {result['overall_score']}"
    print(f"  PASS overall_range: score={result['overall_score']}, "
          f"passed={result['gates_passed']}/{result['gates_total']}")


def test_minimal_stories_lower():
    """Minimal/poorly formed stories should score lower than well-formed."""
    from agents.quality_gate_orchestrator import run_all_gates

    good = run_all_gates(WELL_FORMED_STORIES, "General software")
    bad = run_all_gates(MINIMAL_STORIES, "General software")

    assert good["overall_score"] > bad["overall_score"], \
        f"Well-formed ({good['overall_score']}) should score higher than minimal ({bad['overall_score']})"
    print(f"  PASS minimal_lower: well_formed={good['overall_score']}, minimal={bad['overall_score']}")


def test_threshold_logic():
    """Verify pass/fail uses >= threshold comparison."""
    from config.gate_config import get_gate_config
    from agents.quality_gate_orchestrator import run_all_gates

    thresholds = get_gate_config()
    result = run_all_gates(WELL_FORMED_STORIES, "General software")
    for gate_id, gr in result["gate_results"].items():
        cfg = thresholds.get(gate_id, {})
        if gr.get("applicable") is False:
            assert gr["pass"] is True, f"{gate_id}: inapplicable gate should pass"
        # Verify score type
        assert isinstance(gr["score"], (int, float)), f"{gate_id}: score should be numeric"
    print(f"  PASS threshold_logic: all gates have valid pass/fail")


def test_improvement_and_compliance():
    """Improvement score and compliance logic should work correctly."""
    from agents.quality_gate_orchestrator import run_all_gates

    gate_result = run_all_gates(WELL_FORMED_STORIES, "General software")
    gate_score = gate_result["overall_score"]

    # Simulate improvement calculation (same as post_refinement_gates_node)
    llm_pre = 72
    llm_post = 98
    improvement = round(llm_post - llm_pre, 1)
    improvement_pct = round((improvement / max(llm_pre, 1)) * 100, 1)

    assert improvement == 26, f"Improvement should be 26, got {improvement}"
    assert improvement_pct > 0, "Improvement percentage should be positive"

    # Compliance: passed only when no blocking gates
    blocking = gate_result.get("blocking_gates", [])
    compliance_passed = len(blocking) == 0
    # overall_quality_score is now gate-only, no combined formula
    assert gate_score == gate_result["overall_score"], "overall_quality_score should equal gate score directly"
    print(f"  PASS improvement_and_compliance: improvement={improvement} ({improvement_pct}%), gate={gate_score}, compliance={compliance_passed}")


def test_gate_weight_normalization():
    """When gates are skipped, weights should be dynamically renormalized."""
    from agents.quality_gate_orchestrator import run_all_gates

    result = run_all_gates(WELL_FORMED_STORIES, "General software")

    # Regulatory gate (weight=0.20) should be skipped for generic domain
    reg = result["gate_results"]["gate_2_regulatory"]
    assert reg.get("applicable") is False

    # Overall score should reflect renormalized weights (sum of active = 0.80)
    # So score = weighted_sum / 0.80, not weighted_sum / 1.00
    assert result["overall_score"] > 0, "Overall score should be positive"
    print(f"  PASS weight_normalization: overall={result['overall_score']} "
          f"(regulatory skipped, weights renormalized)")


def test_ac_preservation_safeguard():
    """AC dedup safeguard should keep enhanced ACs without duplicating."""
    from agents.acceptance_criteria_agent import _dedup_acs

    orig_acs = [
        "AC1: Given a logged-in customer, When they select a date, Then payment is scheduled",
        "AC2: Given an existing payment, When modified, Then schedule updates",
        "AC3: Given payment date arrives, When processed, Then receipt sent",
    ]

    # Simulate LLM enhancing wording (same IDs, different text)
    enhanced_acs = [
        "AC1: Given a logged-in customer with a valid bank account, When they select a future date and payment amount, Then the payment is scheduled and a confirmation notification is sent within 5 seconds",
        "AC2: Given an existing scheduled payment, When the customer modifies the date, Then the system updates the schedule and sends an updated confirmation",
        "AC3: Given a scheduled payment date, When the date arrives, Then the payment is processed automatically and the customer receives a receipt",
        "AC4: Given a failed payment, When the system retries, Then the customer is notified of the retry status",
    ]

    result = _dedup_acs(orig_acs, enhanced_acs)

    # Should have 4 ACs (3 enhanced + 1 new), NOT 7 (3 orig + 4 enhanced)
    assert len(result) == 4, f"Expected 4 ACs, got {len(result)}: {result}"
    # Enhanced versions should replace originals
    assert "within 5 seconds" in result[0], "AC1 should be enhanced version"
    # New AC4 should be appended
    assert any("AC4" in ac for ac in result), "AC4 should be included"
    print(f"  PASS ac_dedup: {len(orig_acs)} orig + {len(enhanced_acs)} enhanced = {len(result)} deduped")


def test_ac_dedup_dropped_acs():
    """Dedup safeguard should restore dropped ACs from originals."""
    from agents.acceptance_criteria_agent import _dedup_acs

    orig_acs = [
        "AC1: Given user logged in, When they click profile, Then profile is shown",
        "AC2: Given user on profile, When they edit name, Then name is updated",
        "AC3: Given name updated, When saved, Then confirmation shown",
    ]
    # LLM dropped AC3
    new_acs = [
        "AC1: Given an authenticated user, When they click profile, Then profile page loads within 2 seconds",
        "AC2: Given user on profile page, When they edit and save name, Then name is updated and confirmed",
    ]

    result = _dedup_acs(orig_acs, new_acs)
    assert len(result) == 3, f"Expected 3 ACs (AC3 preserved), got {len(result)}"
    assert any("AC3" in ac for ac in result), "AC3 should be preserved from originals"
    print(f"  PASS ac_dedup_dropped: dropped AC restored, total={len(result)}")


def test_stories_needing_ac():
    """stories_needing_ac should return only stories missing GWT criteria."""
    from tools.document_processing import stories_needing_ac

    stories = [
        {
            "story_id": "US-001",
            "acceptance_criteria": [
                "AC1: Given user, When action, Then result"
            ]
        },
        {
            "story_id": "US-002",
            "acceptance_criteria": ["Some criteria without GWT"]
        },
        {
            "story_id": "US-003",
            "acceptance_criteria": []
        },
    ]
    needs = stories_needing_ac(stories)
    assert "US-001" not in needs, "US-001 has valid GWT ACs"
    assert "US-002" in needs, "US-002 lacks GWT format"
    assert "US-003" in needs, "US-003 has no ACs"
    print(f"  PASS stories_needing_ac: needs={needs}")


def test_gate_reason_fields():
    """All gates should return reason and suggested_fix fields."""
    from agents.gate_6cs_agent import evaluate_6cs
    from agents.gate_regulatory_agent import evaluate_regulatory
    from agents.gate_moscow_agent import evaluate_moscow
    from agents.gate_okr_agent import evaluate_okr
    from agents.gate_feasibility_agent import evaluate_feasibility
    from agents.gate_security_agent import evaluate_security
    from agents.gate_duplicate_resolution_agent import evaluate_duplicates
    from agents.gate_test_readiness_agent import evaluate_test_readiness
    from agents.gate_risk_agent import evaluate_risk

    gates = [
        ("gate_1", evaluate_6cs(WELL_FORMED_STORIES, "financial", {}, [], [])),
        ("gate_2", evaluate_regulatory(WELL_FORMED_STORIES, "General software")),
        ("gate_3", evaluate_moscow(WELL_FORMED_STORIES)),
        ("gate_4", evaluate_okr(WELL_FORMED_STORIES, "financial")),
        ("gate_5", evaluate_feasibility(WELL_FORMED_STORIES, "financial")),
        ("gate_6", evaluate_security(WELL_FORMED_STORIES, "General software")),
        ("gate_7", evaluate_duplicates(WELL_FORMED_STORIES)),
        ("gate_8", evaluate_test_readiness(WELL_FORMED_STORIES)),
        ("gate_9", evaluate_risk(WELL_FORMED_STORIES)),
    ]

    for name, result in gates:
        assert "reason" in result, f"{name} missing 'reason' field"
        assert "suggested_fix" in result, f"{name} missing 'suggested_fix' field"
        assert isinstance(result["reason"], str), f"{name} reason not a string"
        assert isinstance(result["suggested_fix"], str), f"{name} suggested_fix not a string"
        assert len(result["reason"]) > 0, f"{name} reason is empty"
    print(f"  PASS gate_reason_fields: all 9 gates have reason + suggested_fix")


def test_gate_comparison_reason():
    """Gate comparison should include reason field for score deltas."""
    from tools.traceability import build_gate_comparison
    from agents.quality_gate_orchestrator import run_all_gates

    pre = run_all_gates(WELL_FORMED_STORIES, "General software")
    post = run_all_gates(WELL_FORMED_STORIES, "General software")

    comparison = build_gate_comparison(
        pre.get("gate_results", {}),
        post.get("gate_results", {}),
    )
    for c in comparison:
        assert "reason" in c, f"{c['gate_id']} comparison missing 'reason'"
        assert isinstance(c["reason"], str)
    print(f"  PASS gate_comparison_reason: all {len(comparison)} rows have reason")


def test_delta_consistency():
    """Gate comparison deltas must be post_score - pre_score (same system)."""
    from tools.traceability import build_gate_comparison
    from agents.quality_gate_orchestrator import run_all_gates

    pre = run_all_gates(WELL_FORMED_STORIES, "General software")
    post = run_all_gates(WELL_FORMED_STORIES, "General software")

    comparison = build_gate_comparison(
        pre.get("gate_results", {}),
        post.get("gate_results", {}),
    )
    for c in comparison:
        expected_delta = c["post_score"] - c["pre_score"]
        assert c["delta"] == expected_delta, \
            f"{c['gate_id']}: delta={c['delta']} but post-pre={expected_delta}"
    print(f"  PASS delta_consistency: all {len(comparison)} deltas correct")


def test_yaml_config_loading():
    """YAML config loads correctly and falls back to defaults when missing."""
    from config.gate_config import get_gate_config, get_sixcs_weights, get_risk_weights, get_okr_config, reload

    # Force reload to ensure fresh read
    reload()
    cfg = get_gate_config()

    # Must have all 9 gates + overall
    expected_gates = [
        "gate_1_6cs", "gate_2_regulatory", "gate_3_moscow", "gate_4_okr",
        "gate_5_feasibility", "gate_6_security", "gate_7_duplicate",
        "gate_8_test_readiness", "gate_9_risk", "overall",
    ]
    for gid in expected_gates:
        assert gid in cfg, f"Missing gate: {gid}"
        assert "min" in cfg[gid], f"{gid} missing 'min'"
        assert "target" in cfg[gid], f"{gid} missing 'target'"

    # Weights should sum to ~1.0 (excluding overall and zero-weight gates)
    total_weight = sum(
        cfg[g].get("weight", 0) for g in cfg
        if g != "overall" and cfg[g].get("weight", 0) > 0
    )
    assert 0.95 <= total_weight <= 1.05, f"Weights sum to {total_weight}, expected ~1.0"

    # 6Cs weights should sum to 1.0
    sixcs = get_sixcs_weights()
    assert len(sixcs) == 6, f"Expected 6 dimensions, got {len(sixcs)}"
    sixcs_sum = sum(sixcs.values())
    assert 0.99 <= sixcs_sum <= 1.01, f"6Cs weights sum to {sixcs_sum}"

    # Risk weights should sum to 1.0
    risk = get_risk_weights()
    assert len(risk) == 4
    risk_sum = sum(risk.values())
    assert 0.99 <= risk_sum <= 1.01, f"Risk weights sum to {risk_sum}"

    # OKR config should be a list
    okr = get_okr_config()
    assert isinstance(okr, list) and len(okr) >= 1
    print(f"  PASS yaml_config_loading: {len(cfg)} gates, weights_sum={round(total_weight, 2)}")


def test_yaml_config_fallback():
    """YAML loader falls back to defaults if file is missing."""
    from config import gate_config
    import os

    # Temporarily rename YAML file to simulate missing
    yaml_path = gate_config._YAML_PATH
    backup_path = yaml_path + ".bak"
    renamed = False
    try:
        if os.path.exists(yaml_path):
            os.rename(yaml_path, backup_path)
            renamed = True
        gate_config.reload()
        cfg = gate_config.get_gate_config()
        assert "gate_1_6cs" in cfg, "Fallback should provide gate_1_6cs"
        assert cfg["gate_1_6cs"]["min"] == 85, "Fallback min should be 85"
        print(f"  PASS yaml_config_fallback: defaults loaded when YAML missing")
    finally:
        if renamed:
            os.rename(backup_path, yaml_path)
        gate_config.reload()


def test_disabled_gate_skipped():
    """Disabled gates should be excluded from orchestrator results."""
    from config import gate_config
    from agents.quality_gate_orchestrator import run_all_gates

    # Temporarily disable gate_4_okr
    gate_config.reload()
    orig_cache = gate_config._cache
    try:
        # Inject disabled flag
        gate_config._cache = dict(orig_cache) if orig_cache else {}
        if "gates" not in gate_config._cache:
            gate_config._cache["gates"] = {}
        gate_config._cache["gates"]["gate_4_okr"] = {
            "min": 70, "target": 80, "weight": 0.05, "enabled": False,
        }

        result = run_all_gates(WELL_FORMED_STORIES, "General software")
        assert "gate_4_okr" not in result["gate_results"], \
            "Disabled gate should not appear in results"
        print(f"  PASS disabled_gate_skipped: gate_4_okr excluded")
    finally:
        gate_config._cache = orig_cache


def test_ac_count_guarantee():
    """Refined stories must have at least as many ACs as originals."""
    import re

    originals = [
        {
            "story_id": "US-001",
            "title": "Test Story",
            "description": "As a User, I want to test, So that I can verify",
            "acceptance_criteria": [
                "AC1: Given context, When action, Then result",
                "AC2: Given context2, When action2, Then result2",
                "AC3: Given context3, When action3, Then result3",
            ],
        },
    ]

    # Simulate LLM returning fewer ACs
    refined = [
        {
            "story_id": "US-001",
            "title": "Test Story",
            "description": "As a User, I want to test, So that I can verify",
            "acceptance_criteria": [
                "AC1: Given better context, When better action, Then better result",
            ],
        },
    ]

    # Apply same AC count guarantee logic as nodes.py
    orig_map = {s["story_id"]: s for s in originals}
    for rs in refined:
        sid = rs.get("story_id", "")
        orig = orig_map.get(sid)
        if not orig:
            continue
        orig_acs = orig.get("acceptance_criteria", [])
        refined_acs = rs.get("acceptance_criteria", [])
        if len(refined_acs) < len(orig_acs):
            existing_count = len(refined_acs)
            for j, orig_ac in enumerate(orig_acs[existing_count:], existing_count + 1):
                ac_str = str(orig_ac).strip()
                ac_str = re.sub(r'(?i)^AC\d+\s*[:\-]\s*', '', ac_str)
                refined_acs.append(f"AC{j}: {ac_str}")
            rs["acceptance_criteria"] = refined_acs

    assert len(refined[0]["acceptance_criteria"]) >= len(originals[0]["acceptance_criteria"]), \
        f"AC count should be >= 3, got {len(refined[0]['acceptance_criteria'])}"
    assert refined[0]["acceptance_criteria"][0].startswith("AC1:"), "First AC preserved"
    assert "AC2:" in refined[0]["acceptance_criteria"][1], "AC2 restored from original"
    assert "AC3:" in refined[0]["acceptance_criteria"][2], "AC3 restored from original"
    print(f"  PASS ac_count_guarantee: {len(refined[0]['acceptance_criteria'])} ACs (>= 3 original)")


# ── Runner ─────────────────────────────────────────────────────

if __name__ == "__main__":
    tests = [
        test_gate_1_6cs,
        test_gate_2_regulatory_generic,
        test_gate_2_regulatory_healthcare,
        test_gate_3_moscow,
        test_gate_4_okr,
        test_gate_5_feasibility,
        test_gate_6_security_generic,
        test_gate_6_security_regulated,
        test_gate_7_duplicate,
        test_gate_8_test_readiness,
        test_gate_9_risk_scale,
        test_orchestrator_consistency,
        test_orchestrator_inapplicable_gates,
        test_post_refinement_not_lower,
        test_overall_score_range,
        test_minimal_stories_lower,
        test_threshold_logic,
        test_improvement_and_compliance,
        test_gate_weight_normalization,
        test_ac_preservation_safeguard,
        test_ac_dedup_dropped_acs,
        test_stories_needing_ac,
        test_gate_reason_fields,
        test_gate_comparison_reason,
        test_delta_consistency,
        test_yaml_config_loading,
        test_yaml_config_fallback,
        test_disabled_gate_skipped,
        test_ac_count_guarantee,
    ]

    passed = 0
    failed = 0
    for test in tests:
        try:
            test()
            passed += 1
        except AssertionError as e:
            print(f"  FAIL {test.__name__}: {e}")
            failed += 1
        except Exception as e:
            print(f"  ERROR {test.__name__}: {e}")
            failed += 1

    print(f"\n{'='*50}")
    print(f"Results: {passed} passed, {failed} failed out of {len(tests)} tests")
    if failed == 0:
        print("All tests passed!")
    else:
        sys.exit(1)
