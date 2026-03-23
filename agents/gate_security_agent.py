"""Gate 6: Security & Privacy — checklist-based evaluation.

Checks stories against domain-appropriate security controls:
  - Data classification & handling
  - Access control
  - Data protection (encryption)
  - Audit & monitoring

Pass threshold: 100% of applicable controls addressed
"""

import re


_SECURITY_PATTERNS = {
    "data_classification": re.compile(
        r"\b(classif|sensitiv|confidential|restricted|public\s+data|internal\s+data|"
        r"pii|phi|pci|data\s+handling|data\s+level|retention|disposal|deletion)\b",
        re.IGNORECASE,
    ),
    "access_control": re.compile(
        r"\b(authenticat|authoriz|rbac|abac|role[- ]based|permission|privilege|"
        r"mfa|sso|session|login|logout|access\s+control|least\s+privilege|"
        r"segregation|duties)\b",
        re.IGNORECASE,
    ),
    "data_protection": re.compile(
        r"\b(encrypt|aes|tls|ssl|hash|mask|anonymiz|pseudonymiz|"
        r"key\s+manage|backup|disaster\s+recovery|at\s+rest|in\s+transit)\b",
        re.IGNORECASE,
    ),
    "audit_monitoring": re.compile(
        r"\b(audit|log|monitor|alert|trace|track|tamper|siem|"
        r"retention|compliance\s+report|security\s+event)\b",
        re.IGNORECASE,
    ),
}


def evaluate_security(stories: list, domain: str = "General software") -> dict:
    """Run Gate 6: Security & privacy evaluation.

    Returns:
        {
            "gate_name": "Security & Privacy",
            "gate_id": "gate_6_security",
            "score": 0-100,
            "pass": True/False,
            "threshold": 100,
            "categories": {...},
            "details": str,
        }
    """
    full_text = " ".join(
        s.get("description", "") + " " + " ".join(s.get("acceptance_criteria", []))
        for s in stories if isinstance(s, dict)
    )

    categories = {}
    passed = 0
    total = len(_SECURITY_PATTERNS)

    for category, pattern in _SECURITY_PATTERNS.items():
        matches = pattern.findall(full_text)
        unique_matches = list(set(m.lower() for m in matches))
        found = len(unique_matches) >= 1

        categories[category] = {
            "found": found,
            "evidence": unique_matches[:3] if found else [],
            "status": "addressed" if found else "not addressed",
        }
        if found:
            passed += 1

    score = round((passed / max(total, 1)) * 100)

    # For general-purpose domains, partial security coverage is acceptable
    is_regulated = domain.lower().replace(" ", "") in (
        "healthcare", "financial", "finance", "banking",
        "insurance", "government", "ecommerce",
        "health", "medical", "fintech",
    )
    pass_threshold = 100 if is_regulated else 50

    # Build reason and suggested_fix from missing categories
    missing = [k for k, v in categories.items() if not v["found"]]
    cat_labels = {
        "data_classification": "Data Classification",
        "access_control": "Access Control",
        "data_protection": "Data Protection (Encryption)",
        "audit_monitoring": "Audit & Monitoring",
    }
    if missing:
        labels = [cat_labels.get(m, m) for m in missing]
        reason = f"{len(missing)}/{total} security controls not addressed: {', '.join(labels)}"
        suggested_fix = f"Add {', '.join(labels).lower()} references to stories"
    else:
        reason = f"All {total} security controls addressed"
        suggested_fix = "No action needed"

    return {
        "gate_name": "Security & Privacy",
        "gate_id": "gate_6_security",
        "score": score,
        "pass": score >= pass_threshold,
        "threshold": pass_threshold,
        "categories": categories,
        "reason": reason,
        "suggested_fix": suggested_fix,
        "details": f"Security: {passed}/{total} categories addressed ({', '.join(k for k, v in categories.items() if v['found'])})",
    }
