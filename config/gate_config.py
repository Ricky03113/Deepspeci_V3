"""Config loader — reads quality_gates.yaml with fallback to settings.py defaults.

Public API:
    get_gate_config()     → dict  (same shape as QUALITY_GATE_THRESHOLDS)
    get_sixcs_weights()   → dict
    get_security_checklist() → dict
    get_risk_weights()    → dict
    get_okr_config()      → list
    is_gate_enabled(gate_id) → bool
"""

import os
import yaml

# ── Locate the YAML file (sibling of this module) ───────────────
_YAML_PATH = os.path.join(os.path.dirname(__file__), "quality_gates.yaml")

_cache: dict | None = None


def _load_yaml() -> dict:
    """Load and cache the YAML config. Returns {} on failure."""
    global _cache
    if _cache is not None:
        return _cache
    try:
        with open(_YAML_PATH, "r") as f:
            _cache = yaml.safe_load(f) or {}
    except Exception as e:
        print(f"[gate_config] YAML load failed ({e}), falling back to settings.py")
        _cache = {}
    return _cache


def reload():
    """Force re-read (useful in tests or after hot-editing the YAML)."""
    global _cache
    _cache = None
    return _load_yaml()


# ── Fallback defaults (mirror of settings.py) ───────────────────

_DEFAULT_THRESHOLDS = {
    "gate_1_6cs":            {"min": 85,  "target": 90,  "weight": 0.15},
    "gate_2_regulatory":     {"min": 100, "target": 100, "weight": 0.20},
    "gate_3_moscow":         {"min": 80,  "target": 90,  "weight": 0.10},
    "gate_4_okr":            {"min": 70,  "target": 80,  "weight": 0.05},
    "gate_5_feasibility":    {"min": 75,  "target": 85,  "weight": 0.10},
    "gate_6_security":       {"min": 100, "target": 100, "weight": 0.15},
    "gate_7_duplicate":      {"min": 100, "target": 100, "weight": 0.00},
    "gate_8_test_readiness": {"min": 80,  "target": 90,  "weight": 0.10},
    "gate_9_risk":           {"min": 75,  "target": 85,  "weight": 0.15},
    "overall":               {"min": 90,  "target": 95},
}

_DEFAULT_SIXCS = {
    "clarity": 0.20, "completeness": 0.20, "consistency": 0.15,
    "correctness": 0.15, "checkable": 0.15, "context": 0.15,
}

_DEFAULT_SECURITY_CHECKLIST = {
    "data_classification": [
        "Data sensitivity level identified",
        "Data handling requirements specified",
        "Data retention policies defined",
    ],
    "access_control": [
        "Authentication mechanism specified",
        "Authorization model defined (RBAC/ABAC)",
        "Principle of least privilege applied",
    ],
    "data_protection": [
        "Encryption at rest specified",
        "Encryption in transit specified",
        "Data masking for non-production",
    ],
    "audit_monitoring": [
        "Audit logging requirements defined",
        "Security event monitoring included",
        "Log retention period specified",
    ],
}

_DEFAULT_RISK_WEIGHTS = {
    "complexity": 0.30, "business_impact": 0.40,
    "technical_debt": 0.20, "data_sensitivity": 0.10,
}

_DEFAULT_OKR_CONFIG = [
    {"objective": "Improve operational efficiency",
     "key_results": ["Reduce processing time", "Automate workflows"]},
    {"objective": "Enhance customer satisfaction",
     "key_results": ["Improve response time", "Increase usability"]},
    {"objective": "Ensure regulatory compliance",
     "key_results": ["Pass audit requirements", "Meet security standards"]},
]


# ── Public getters ───────────────────────────────────────────────

def get_gate_config() -> dict:
    """Return gate thresholds dict (same shape as QUALITY_GATE_THRESHOLDS).

    Merges YAML `gates:` section with defaults so missing keys are safe.
    """
    cfg = _load_yaml()
    gates_yaml = cfg.get("gates", {})
    if not gates_yaml:
        return dict(_DEFAULT_THRESHOLDS)

    merged = {}
    for gate_id, defaults in _DEFAULT_THRESHOLDS.items():
        yaml_entry = gates_yaml.get(gate_id, {})
        merged[gate_id] = {
            "min": yaml_entry.get("min", defaults.get("min")),
            "target": yaml_entry.get("target", defaults.get("target")),
            "weight": yaml_entry.get("weight", defaults.get("weight", 0.0)),
        }
        # Propagate 'enabled' flag (True if absent)
        if "enabled" in yaml_entry:
            merged[gate_id]["enabled"] = yaml_entry["enabled"]
    return merged


def is_gate_enabled(gate_id: str) -> bool:
    """Check whether a gate is enabled in the YAML config."""
    cfg = _load_yaml()
    gates_yaml = cfg.get("gates", {})
    entry = gates_yaml.get(gate_id, {})
    return entry.get("enabled", True)


def get_sixcs_weights() -> dict:
    cfg = _load_yaml()
    return cfg.get("sixcs_weights", _DEFAULT_SIXCS)


def get_security_checklist() -> dict:
    cfg = _load_yaml()
    return cfg.get("security_checklist", _DEFAULT_SECURITY_CHECKLIST)


def get_risk_weights() -> dict:
    cfg = _load_yaml()
    return cfg.get("risk_weights", _DEFAULT_RISK_WEIGHTS)


def get_okr_config() -> list:
    cfg = _load_yaml()
    return cfg.get("okr_config", _DEFAULT_OKR_CONFIG)
