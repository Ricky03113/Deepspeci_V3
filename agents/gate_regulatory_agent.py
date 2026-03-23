"""Gate 2: Regulatory Compliance — domain-specific checklist evaluation.

Scans user stories for references to domain-specific regulatory requirements.
Uses keyword matching against the REGULATORY_RULESETS configuration.

Pass threshold: 100% of applicable regulations addressed
"""

import re


def _detect_domain_from_keywords(stories: list, rulesets: dict) -> str:
    """Detect best-matching domain from story content if domain is generic."""
    full_text = " ".join(
        s.get("description", "") + " " + " ".join(s.get("acceptance_criteria", []))
        for s in stories if isinstance(s, dict)
    ).lower()

    best_domain = "generic"
    best_count = 0
    for domain, config in rulesets.items():
        if domain == "generic":
            continue
        keywords = config.get("keywords", [])
        count = sum(1 for kw in keywords if kw.lower() in full_text)
        if count > best_count:
            best_count = count
            best_domain = domain

    return best_domain if best_count >= 2 else "generic"


def evaluate_regulatory(stories: list, domain: str = "General software") -> dict:
    """Run Gate 2: Regulatory compliance evaluation.

    Returns:
        {
            "gate_name": "Regulatory Compliance",
            "gate_id": "gate_2_regulatory",
            "score": 0-100,
            "pass": True/False,
            "threshold": 100,
            "detected_domain": str,
            "applicable_standards": [...],
            "checks": [{check, found, evidence}...],
            "details": str,
        }
    """
    from config.settings import REGULATORY_RULESETS

    # Normalize domain
    domain_key = domain.lower().replace(" ", "").replace("-", "")
    domain_map = {
        "healthcare": "healthcare", "health": "healthcare", "medical": "healthcare",
        "financial": "financial", "finance": "financial", "banking": "financial",
        "fintech": "financial",
        "ecommerce": "ecommerce", "e-commerce": "ecommerce", "retail": "ecommerce",
        "manufacturing": "manufacturing", "supplychain": "manufacturing",
        "logistics": "logistics", "transportation": "logistics",
        "construction": "construction", "realestate": "construction",
        "general": "generic", "generalsoftware": "generic", "generic": "generic",
        "software": "generic", "other": "generic",
    }

    resolved_domain = domain_map.get(domain_key, None)
    if not resolved_domain:
        resolved_domain = _detect_domain_from_keywords(stories, REGULATORY_RULESETS)

    # For generic/unrecognized domains, this gate is not applicable
    is_applicable = resolved_domain != "generic"

    ruleset = REGULATORY_RULESETS.get(resolved_domain, REGULATORY_RULESETS["generic"])
    standards = ruleset.get("standards", [])
    checks = ruleset.get("checks", [])

    # Build full text corpus from all stories
    full_text = " ".join(
        s.get("description", "") + " " + " ".join(s.get("acceptance_criteria", []))
        for s in stories if isinstance(s, dict)
    ).lower()

    check_results = []
    passed_checks = 0
    for check in checks:
        # Generate search terms from the check description
        search_terms = [w.lower() for w in check.split() if len(w) > 3]
        # A check passes if at least 2 key terms appear in stories
        found_terms = [t for t in search_terms if t in full_text]
        found = len(found_terms) >= 2

        check_results.append({
            "check": check,
            "found": found,
            "evidence": ", ".join(found_terms[:3]) if found else "not addressed",
        })
        if found:
            passed_checks += 1

    total_checks = max(len(checks), 1)
    score = round((passed_checks / total_checks) * 100)

    # Build reason and suggested_fix from check results
    if not is_applicable:
        reason = f"Not applicable for '{resolved_domain}' domain — auto-pass"
        suggested_fix = "No action needed"
    else:
        failed_checks = [c["check"] for c in check_results if not c["found"]]
        if failed_checks:
            reason = f"{len(failed_checks)}/{total_checks} regulatory checks not addressed: {', '.join(failed_checks[:3])}"
            suggested_fix = f"Add references to: {'; '.join(failed_checks[:3])}"
        else:
            reason = f"All {total_checks} regulatory checks addressed for {resolved_domain} domain"
            suggested_fix = "No action needed"

    return {
        "gate_name": "Regulatory Compliance",
        "gate_id": "gate_2_regulatory",
        "score": score if is_applicable else 100,
        "pass": (score >= 100) if is_applicable else True,
        "threshold": 100,
        "applicable": is_applicable,
        "detected_domain": resolved_domain,
        "applicable_standards": standards,
        "checks": check_results,
        "reason": reason,
        "suggested_fix": suggested_fix,
        "details": f"Regulatory compliance: {passed_checks}/{total_checks} checks passed for {resolved_domain} domain (standards: {', '.join(standards)})" if is_applicable else f"Regulatory gate not applicable for '{resolved_domain}' domain — auto-pass",
    }
