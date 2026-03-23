import json
from llm.model_adapter import generate_response, extract_json_from_response

# ── Predefined domain list for accurate detection ────────────────
_DOMAIN_LIST = [
    "Banking & Finance",
    "Healthcare & Life Sciences",
    "Insurance",
    "Retail & E-Commerce",
    "Supply Chain & Logistics",
    "Telecommunications",
    "Education & EdTech",
    "Real Estate & PropTech",
    "Travel & Hospitality",
    "Media & Entertainment",
    "Government & Public Sector",
    "Human Resources & Workforce",
    "Manufacturing & Industrial",
    "Automotive",
    "Energy & Utilities",
    "Agriculture & AgriTech",
    "Legal & Compliance",
    "Cybersecurity",
    "Cloud & Infrastructure",
    "General Software",
]

_DOMAIN_LIST_STR = ", ".join(_DOMAIN_LIST)


def classify_document(text: str) -> str:
    """Detects document type: BRD, Technical specification, User stories, Other."""
    prompt = f"""Analyze the provided document text and determine its type.
Choose ONE of the following precise categories:
- BRD
- Technical specification
- User stories
- Other

Return ONLY a JSON object with this schema:
{{"document_type": "CATEGORY"}}

Document Text:
{text[:3000]}
"""
    response_text = generate_response(prompt, model_config={"temperature": 0.1, "task": "classification"})
    try:
        data = json.loads(extract_json_from_response(response_text))
        return data.get("document_type", "Other")
    except Exception as e:
        print(f"Classification parse error: {e}")
        return "Other"


def classify_and_detect_domain(text: str) -> dict:
    """Combined: detect document type AND business domain in a single LLM call.

    Uses a predefined domain list for accurate, consistent results.
    """
    snippet = text[:3000]
    prompt = f"""Analyze the provided document and determine TWO things:

1. **Document type** — choose ONE of: BRD, Technical specification, User stories, Other

2. **Business domain** — choose the BEST match from this list:
{_DOMAIN_LIST_STR}

Pick "General Software" ONLY if none of the other domains match at all.
Look for domain-specific keywords (e.g. "loan", "mortgage", "account" → Banking & Finance; "patient", "diagnosis", "EMR" → Healthcare & Life Sciences; "cart", "checkout", "product catalog" → Retail & E-Commerce).

Return ONLY a JSON object:
{{"document_type": "CATEGORY", "domain": "DOMAIN"}}

Document Text:
{snippet}
"""
    response_text = generate_response(prompt, model_config={"temperature": 0.1, "task": "classify_and_detect"})
    try:
        data = json.loads(extract_json_from_response(response_text))
        domain = data.get("domain", "General Software")
        # Normalize: accept close matches from the predefined list
        domain_lower = domain.lower().strip()
        for d in _DOMAIN_LIST:
            if d.lower() in domain_lower or domain_lower in d.lower():
                domain = d
                break
        return {
            "document_type": data.get("document_type", "Other"),
            "domain": domain,
        }
    except Exception as e:
        print(f"Classify+domain parse error: {e}")
        return {"document_type": "Other", "domain": "General Software"}
