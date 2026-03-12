import json
from llm.model_adapter import generate_response

def extract_capabilities(text: str, domain: str) -> list:
    """Extracts system capabilities from a Technical Specification."""
    prompt = f"""Analyze the provided Technical Specification in the '{domain}' domain and extract all core system capabilities.
A capability describes a specific technical function the system must perform.

Return ONLY a JSON object with this schema:
{{"capabilities": ["Capability 1", "Capability 2", ...]}}

Document Text:
{text[:8000]}
"""
    response_text = generate_response(prompt, model_config={"temperature": 0.1})
    try:
        if "```json" in response_text:
            response_text = response_text.split("```json")[1].split("```")[0]
        data = json.loads(response_text.strip())
        return data.get("capabilities", [])
    except Exception as e:
        print(f"Capability extraction parse error: {e}")
        return []
