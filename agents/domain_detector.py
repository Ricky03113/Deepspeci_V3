import json
import re
from llm.model_adapter import generate_response, extract_json_from_response

# ── Keyword dictionaries for hybrid domain detection ────────────

_DOMAIN_KEYWORDS = {
    "Banking / Fintech": [
        "loan", "borrower", "credit score", "risk assessment", "interest rate",
        "account", "transaction", "repayment", "mortgage", "deposit", "withdrawal",
        "banking", "fintech", "ledger", "debit", "credit", "wire transfer",
        "overdraft", "collateral", "amortization", "fico", "underwriting",
        "kyc", "aml", "anti-money laundering", "know your customer",
        "payment gateway", "clearing", "settlement", "forex", "currency",
        "savings account", "checking account", "atm", "swift", "iban",
        "credit card", "loan origination", "disbursement",
        "transfer", "beneficiary", "balance", "payment", "fund",
        "bank", "interest", "neft", "rtgs", "upi", "ifsc",
    ],
    "Healthcare": [
        "patient", "provider", "diagnosis", "clinical", "treatment",
        "medical record", "ehr", "emr", "hipaa", "prescription", "dosage",
        "pharmacy", "lab result", "vitals", "appointment", "referral",
        "discharge", "icd", "cpt", "fhir", "hl7", "telehealth",
        "insurance claim", "copay", "deductible", "prior authorization",
        "prognosis", "symptom", "chronic", "acute care",
    ],
    "Insurance": [
        "policy", "premium", "claim", "underwriting", "actuarial",
        "beneficiary", "coverage", "deductible", "insured", "insurer",
        "reinsurance", "endorsement", "rider", "exclusion", "policyholder",
        "loss ratio", "adjuster", "subrogation", "indemnity", "annuity",
        "liability", "peril", "renewal",
    ],
    "E-Commerce": [
        "shopping cart", "checkout", "product catalog", "sku", "inventory",
        "order fulfillment", "shipping", "wishlist", "add to cart",
        "marketplace", "storefront", "coupon", "discount code", "product listing",
        "return policy", "refund", "payment processing", "merchant",
        "buy now", "price comparison", "customer review", "rating",
    ],
    "Telecom": [
        "subscriber", "sim card", "roaming", "bandwidth", "data plan",
        "call record", "cdr", "network", "base station", "5g", "lte",
        "mobile number", "portability", "voip", "telecom", "handset",
        "prepaid", "postpaid", "recharge", "tariff", "carrier",
    ],
    "Logistics": [
        "shipment", "warehouse", "freight", "supply chain", "delivery route",
        "tracking number", "carrier", "last mile", "dispatch", "fleet",
        "bill of lading", "customs", "container", "logistics",
        "inventory management", "pick and pack", "distribution center",
        "consignment", "manifest", "port", "3pl",
    ],
}


def detect_domain_by_keywords(text: str) -> tuple[str, float]:
    """Detect domain using keyword frequency analysis.

    Returns (domain, confidence) where confidence is 0.0-1.0.
    """
    text_lower = text.lower()
    scores = {}

    for domain, keywords in _DOMAIN_KEYWORDS.items():
        hits = 0
        for kw in keywords:
            # Use word boundary matching for single words, substring for phrases
            if " " in kw:
                hits += len(re.findall(re.escape(kw), text_lower))
            else:
                hits += len(re.findall(r'\b' + re.escape(kw) + r'\b', text_lower))
        if hits > 0:
            # Normalize by number of keywords to avoid bias toward larger dictionaries
            scores[domain] = hits / len(keywords)

    if not scores:
        print(f"   [Domain] No keyword matches found")
        return "General software", 0.0

    best_domain = max(scores, key=scores.get)
    best_score = scores[best_domain]

    # Debug: log all domain scores
    for d, s in sorted(scores.items(), key=lambda x: x[1], reverse=True):
        print(f"   [Domain] Keyword score: {d} = {s:.3f}")

    # Require minimum signal strength
    if best_score < 0.05:
        print(f"   [Domain] Best score {best_score:.3f} below threshold 0.05 — defaulting to General software")
        return "General software", best_score

    # Confidence based on signal strength and margin over second-best
    sorted_scores = sorted(scores.values(), reverse=True)
    margin = sorted_scores[0] - (sorted_scores[1] if len(sorted_scores) > 1 else 0)
    confidence = min(1.0, best_score * 2 + margin)

    return best_domain, confidence


def detect_domain(text: str) -> str:
    """Detects the business domain using hybrid keyword + LLM approach."""
    # Step 1: Keyword-based detection
    kw_domain, kw_confidence = detect_domain_by_keywords(text)
    print(f"   [Domain] Keyword detection: {kw_domain} (confidence={kw_confidence:.2f})")

    # High confidence from keywords — skip LLM call
    if kw_confidence >= 0.3:
        print(f"   [Domain] High keyword confidence — using '{kw_domain}'")
        return kw_domain

    # Step 2: LLM-based detection for ambiguous cases
    prompt = f"""Analyze the provided document text and determine the primary business domain.

Choose from these domains:
- Banking / Fintech
- Healthcare
- Insurance
- E-Commerce
- Telecom
- Logistics
- General software

Return ONLY a JSON object with this schema:
{{"domain": "DOMAIN"}}

Document Text:
{text[:4000]}
"""
    try:
        response_text = generate_response(prompt, model_config={"temperature": 0.1, "task": "domain_detection"})
        data = json.loads(extract_json_from_response(response_text))
        llm_domain = data.get("domain", "General software")
        print(f"   [Domain] LLM detection: {llm_domain}")

        # If keywords found a domain with some confidence, prefer it over a generic LLM answer
        if kw_confidence > 0 and llm_domain == "General software":
            print(f"   [Domain] LLM generic but keywords detected '{kw_domain}' — using keyword result")
            return kw_domain

        return llm_domain
    except Exception as e:
        print(f"   [Domain] LLM parse error: {e}")
        # Fall back to keyword result if available
        return kw_domain if kw_confidence > 0 else "General software"
