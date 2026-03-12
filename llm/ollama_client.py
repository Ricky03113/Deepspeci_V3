import requests
import json
from config.model_config import OLLAMA_MODEL

def generate_response(prompt: str, model: str = None) -> str:
    """
    Call the local Ollama REST API to generate a response.
    """
    if model is None:
        model = OLLAMA_MODEL
        
    url = "http://localhost:11434/api/generate"

    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.1
        }
    }

    try:
        response = requests.post(url, json=payload, timeout=120)
        response.raise_for_status()
        return response.json().get("response", "")
    except requests.exceptions.RequestException as e:
        print(f"Ollama API Error: {e}")
        return f"Error communicating with Ollama: {str(e)}"
