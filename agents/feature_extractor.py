import json
from llm.model_adapter import generate_response

def extract_features(text: str, domain: str) -> list:
    """Extracts a feature list from a BRD document."""
    prompt = f"""Analyze the provided BRD document in the '{domain}' domain and extract all core features.
A feature represents a distinct high-level functional grouping.

Return ONLY a JSON object with this schema:
{{"features": ["Feature 1", "Feature 2", ...]}}

Document Text:
{text[:8000]}
"""
    response_text = generate_response(prompt, model_config={"temperature": 0.1})
    try:
        if "```json" in response_text:
            response_text = response_text.split("```json")[1].split("```")[0]
        data = json.loads(response_text.strip())
        return data.get("features", [])
    except Exception as e:
        print(f"Feature extraction parse error: {e}")
        return []
