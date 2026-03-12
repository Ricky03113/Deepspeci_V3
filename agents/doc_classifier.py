import json
from llm.model_adapter import generate_response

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
{text[:4000]}
"""
    response_text = generate_response(prompt, model_config={"temperature": 0.1})
    try:
        if "```json" in response_text:
            response_text = response_text.split("```json")[1].split("```")[0]
        data = json.loads(response_text.strip())
        return data.get("document_type", "Other")
    except Exception as e:
        print(f"Classification parse error: {e}")
        return "Other"
