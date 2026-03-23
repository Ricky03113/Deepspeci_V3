import requests
import json
import time
from config.model_config import OLLAMA_MODEL

OLLAMA_BASE_URL = "http://localhost:11434"

# Timeout tiers (seconds) — shorter for small/fast tasks
_TIMEOUT_DEFAULT = 90
_MAX_RETRIES = 2

# Default generation limits — overridden per-task via model_config
_DEFAULT_NUM_PREDICT = 1024
_DEFAULT_NUM_CTX = 4096


def generate_response(
    prompt: str,
    model: str = None,
    temperature: float = 0.1,
    num_predict: int = None,
    num_ctx: int = None,
) -> str:
    """
    Call the local Ollama REST API to generate a response.
    Retries on timeout with a truncated prompt.
    """
    if model is None:
        model = OLLAMA_MODEL
        
    url = f"{OLLAMA_BASE_URL}/api/generate"
    effective_num_predict = num_predict or _DEFAULT_NUM_PREDICT
    effective_num_ctx = num_ctx or _DEFAULT_NUM_CTX

    print(f"   [ollama] Calling model={model}, prompt_len={len(prompt)}, num_predict={effective_num_predict}, num_ctx={effective_num_ctx}")

    current_prompt = prompt
    for attempt in range(_MAX_RETRIES + 1):
        payload = {
            "model": model,
            "prompt": current_prompt,
            "stream": False,
            "options": {
                "temperature": temperature,
                "top_p": 0.9,
                "num_predict": effective_num_predict,
                "num_ctx": effective_num_ctx,
            }
        }

        try:
            t0 = time.time()
            response = requests.post(url, json=payload, timeout=_TIMEOUT_DEFAULT)
            response.raise_for_status()
            elapsed = time.time() - t0
            resp_text = response.json().get("response", "")
            print(f"   [ollama] {model} responded in {elapsed:.1f}s — prompt_len={len(current_prompt)}, response_len={len(resp_text)}")
            return resp_text
        except requests.exceptions.Timeout:
            if attempt < _MAX_RETRIES:
                # Truncate prompt to 60% of current size for retry
                truncated_len = int(len(current_prompt) * 0.6)
                current_prompt = current_prompt[:truncated_len]
                print(f"   [ollama] Timeout on attempt {attempt+1}, retrying with truncated prompt ({truncated_len} chars)...")
            else:
                print(f"   [ollama] All {_MAX_RETRIES + 1} attempts timed out for model {model}")
                return f"Error: Ollama request timed out after {_MAX_RETRIES + 1} attempts"
        except requests.exceptions.RequestException as e:
            print(f"   [ollama] API Error: {e}")
            return f"Error communicating with Ollama: {str(e)}"
    return "Error: Ollama request failed"


def list_available_models() -> list:
    """List model names currently installed in Ollama."""
    try:
        response = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=10)
        response.raise_for_status()
        models = response.json().get("models", [])
        return [m.get("name", "") for m in models]
    except Exception as e:
        print(f"Could not list Ollama models: {e}")
        return []


def pull_model(model_name: str) -> bool:
    """Pull a model from Ollama registry. Blocks until complete."""
    print(f"[DeepSpeci] Pulling model '{model_name}' via ollama pull ...")
    try:
        response = requests.post(
            f"{OLLAMA_BASE_URL}/api/pull",
            json={"name": model_name, "stream": False},
            timeout=600,
        )
        response.raise_for_status()
        print(f"[DeepSpeci] Model '{model_name}' pulled successfully.")
        return True
    except Exception as e:
        print(f"[DeepSpeci] Failed to pull model '{model_name}': {e}")
        return False
