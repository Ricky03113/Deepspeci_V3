"""
Test available Ollama models for DeepSpeci inference.
Iterates over supported models and verifies each can respond.
"""
import requests
import json
from config.model_config import SUPPORTED_MODELS

OLLAMA_URL = "http://localhost:11434/api/generate"

for model in SUPPORTED_MODELS:
    try:
        payload = {
            "model": model,
            "prompt": 'Return only JSON: {"greeting": "hello"}',
            "stream": False,
            "options": {"temperature": 0.1},
        }
        response = requests.post(OLLAMA_URL, json=payload, timeout=60)
        response.raise_for_status()
        text = response.json().get("response", "")
        print(f"OK  {model}: {text[:200]}")
    except requests.exceptions.ConnectionError:
        print(f"ERR {model}: Could not connect to Ollama at {OLLAMA_URL}")
    except Exception as e:
        print(f"ERR {model}: {str(e)[:200]}")
