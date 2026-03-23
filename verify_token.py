"""
Verify Ollama connection and model availability for DeepSpeci.
"""
import requests
from config.model_config import OLLAMA_MODEL

OLLAMA_URL = "http://localhost:11434/api/generate"

print(f"Testing Ollama connection with model: {OLLAMA_MODEL}")
try:
    payload = {
        "model": OLLAMA_MODEL,
        "prompt": 'Return only a JSON object: {"status": "ok"}',
        "stream": False,
        "options": {"temperature": 0.1},
    }
    response = requests.post(OLLAMA_URL, json=payload, timeout=60)
    response.raise_for_status()
    text = response.json().get("response", "")
    print(f"OK  {OLLAMA_MODEL}: {text[:100]}")
except requests.exceptions.ConnectionError:
    print(f"ERR: Could not connect to Ollama at {OLLAMA_URL}")
    print("    Make sure Ollama is running: ollama serve")
except Exception as e:
    err_msg = str(e).split('\n')[0]
    print(f"ERR {OLLAMA_MODEL}: {err_msg[:100]}")
