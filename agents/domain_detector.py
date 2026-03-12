import json
from llm.model_adapter import generate_response

def detect_domain(text: str) -> str:
    """Detects the business domain."""
    prompt = f"""Analyze the provided document text and determine the primary business domain.
Examples: Banking, Healthcare, Retail, Insurance, General software.

Return ONLY a JSON object with this schema:
{{"domain": "DOMAIN"}}

Document Text:
{text[:4000]}
"""
    response_text = generate_response(prompt, model_config={"temperature": 0.1})
    try:
        if "```json" in response_text:
            response_text = response_text.split("```json")[1].split("```")[0]
        data = json.loads(response_text.strip())
        return data.get("domain", "General software")
    except Exception as e:
        print(f"Domain detection parse error: {e}")
        return "General software"
