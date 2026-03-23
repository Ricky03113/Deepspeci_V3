import os
from dotenv import load_dotenv

load_dotenv()



# MCP Server Configuration
MCP_SERVER_URL = os.getenv("MCP_SERVER_URL", "https://mcp.atlassian.com/v1/mcp")
JIRA_SERVER = os.getenv("JIRA_SERVER", "")
JIRA_EMAIL = os.getenv("JIRA_EMAIL", "")
JIRA_API_TOKEN = os.getenv("JIRA_API_TOKEN", "")

# App-specific configs
DEBUG = True
VECTOR_STORE_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "vectorstore")


# ═══════════════════════════════════════════════════════════════════
# QUALITY GATE CONFIGURATION  (Rules.md alignment)
# ═══════════════════════════════════════════════════════════════════

QUALITY_GATE_THRESHOLDS = {
    "gate_1_6cs":               {"min": 85, "target": 90, "weight": 0.15},
    "gate_2_regulatory":        {"min": 100, "target": 100, "weight": 0.20},
    "gate_3_moscow":            {"min": 80, "target": 90, "weight": 0.10},
    "gate_4_okr":               {"min": 70, "target": 80, "weight": 0.05},
    "gate_5_feasibility":       {"min": 75, "target": 85, "weight": 0.10},
    "gate_6_security":          {"min": 100, "target": 100, "weight": 0.15},
    "gate_7_duplicate":         {"min": 100, "target": 100, "weight": 0.00},  # pass/fail
    "gate_8_test_readiness":    {"min": 80, "target": 90, "weight": 0.10},
    "gate_9_risk":              {"min": 75, "target": 85, "weight": 0.15},
    "overall":                  {"min": 90, "target": 95},
}

# ── 6Cs dimension weights (Gate 1) ──────────────────────────────
SIXCS_WEIGHTS = {
    "clarity":       0.20,
    "completeness":  0.20,
    "consistency":   0.15,
    "correctness":   0.15,
    "checkable":     0.15,
    "context":       0.15,
}

# ── Domain → Regulatory standards mapping (Gate 2 & 6) ──────────
REGULATORY_RULESETS = {
    "healthcare": {
        "standards": ["HIPAA", "HITECH", "FDA", "21 CFR Part 11", "HL7", "FHIR"],
        "keywords": ["patient", "provider", "claim", "clinical", "diagnosis",
                      "treatment", "ehr", "fhir", "phi", "hipaa", "medical",
                      "health", "hospital", "prescription", "pharmacy"],
        "checks": [
            "PHI/PII data protection specified",
            "Access controls with role-based permissions",
            "Audit trail for data access",
            "Encryption requirements (at rest and in transit)",
            "Breach notification procedures referenced",
        ],
    },
    "financial": {
        "standards": ["PCI-DSS", "SOX", "GLBA", "Basel III", "AML", "KYC"],
        "keywords": ["account", "transaction", "loan", "interest", "kyc",
                      "aml", "compliance", "payment", "banking", "finance",
                      "credit", "debit", "fraud", "ledger", "settlement"],
        "checks": [
            "Payment data encryption specified",
            "Audit trails for financial transactions",
            "Segregation of duties enforced",
            "Fraud detection/monitoring referenced",
            "Regulatory reporting requirements defined",
        ],
    },
    "ecommerce": {
        "standards": ["PCI-DSS", "GDPR", "CCPA", "ADA/WCAG"],
        "keywords": ["cart", "checkout", "inventory", "promotion", "shipping",
                      "order", "product", "catalog", "price", "discount",
                      "customer", "ecommerce", "e-commerce", "retail", "store"],
        "checks": [
            "Payment security (PCI-DSS) referenced",
            "Privacy policy / data consent specified",
            "Accessibility requirements (WCAG) included",
            "Tax calculation logic defined",
            "Consumer data protection addressed",
        ],
    },
    "manufacturing": {
        "standards": ["ISO 9001", "ISO 14001", "GMP", "OSHA", "REACH"],
        "keywords": ["bom", "work order", "routing", "inventory", "procurement",
                      "quality", "manufacturing", "production", "assembly",
                      "supply chain", "lot", "batch", "warehouse"],
        "checks": [
            "Quality control standards referenced",
            "Safety compliance (OSHA) addressed",
            "Lot/batch traceability specified",
            "Environmental compliance referenced",
            "Quality management system alignment",
        ],
    },
    "logistics": {
        "standards": ["DOT", "FMCSA", "HOS", "ELD", "IATA"],
        "keywords": ["shipment", "carrier", "tracking", "delivery", "route",
                      "fleet", "logistics", "transport", "freight", "customs",
                      "warehouse", "dispatch", "container"],
        "checks": [
            "Tracking/traceability requirements defined",
            "Safety compliance referenced",
            "Customs/regulatory documentation included",
            "Delivery SLA requirements specified",
            "Route optimization constraints defined",
        ],
    },
    "construction": {
        "standards": ["OSHA", "AIA", "IBC", "Davis-Bacon"],
        "keywords": ["project", "contract", "change order", "rfi", "bid",
                      "construction", "building", "contractor", "permit",
                      "inspection", "blueprint", "zoning"],
        "checks": [
            "Safety standards (OSHA) referenced",
            "Building code compliance addressed",
            "Permit/inspection requirements included",
            "Contract management rules defined",
            "Progress tracking requirements specified",
        ],
    },
    "generic": {
        "standards": ["ISO 27001", "SOC2", "GDPR"],
        "keywords": [],
        "checks": [
            "Data protection requirements specified",
            "Access control model defined",
            "Audit logging requirements included",
            "Security standards referenced",
            "Privacy requirements addressed",
        ],
    },
}

# ── Security & Privacy checklist items (Gate 6) ─────────────────
SECURITY_CHECKLIST = {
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

# ── Risk assessment weights (Gate 9) ────────────────────────────
RISK_WEIGHTS = {
    "complexity":       0.30,
    "business_impact":  0.40,
    "technical_debt":   0.20,
    "data_sensitivity": 0.10,
}

# ── OKR configuration (Gate 4) ──────────────────────────────────
# Override via environment or provide per-project
OKR_CONFIG = [
    {"objective": "Improve operational efficiency", "key_results": ["Reduce processing time", "Automate workflows"]},
    {"objective": "Enhance customer satisfaction", "key_results": ["Improve response time", "Increase usability"]},
    {"objective": "Ensure regulatory compliance", "key_results": ["Pass audit requirements", "Meet security standards"]},
]
