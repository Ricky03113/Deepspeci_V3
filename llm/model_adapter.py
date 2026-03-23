import threading
from llm.ollama_client import (
    generate_response as ollama_generate,
    list_available_models,
    pull_model,
)
from config.model_config import (
    OLLAMA_MODEL,
    TASK_MODEL_ROUTING,
    REQUIRED_MODELS,
    TASK_TOKEN_LIMITS,
    TASK_CTX_LIMITS,
)

# ── Model availability cache ────────────────────────────────────
_available_models: set = set()
_models_checked: bool = False
_install_lock = threading.Lock()


def _refresh_available_models():
    """Refresh the cache of available Ollama models."""
    global _available_models, _models_checked
    raw = list_available_models()
    _available_models = set()
    for m in raw:
        _available_models.add(m)
        # Also register the base name (e.g. "llama3" from "llama3:8b")
        base = m.split(":")[0]
        _available_models.add(base)
    _models_checked = True


def _is_model_available(model: str) -> bool:
    """Check whether a model (or its base name) is installed locally."""
    if not _models_checked:
        _refresh_available_models()
    if model in _available_models:
        return True
    base = model.split(":")[0]
    return any(avail.startswith(base) for avail in _available_models)


def ensure_models_available():
    """Check and auto-install required models via ``ollama pull``.

    Called once at startup (background thread) so the first request
    is not blocked.  The system falls back to *OLLAMA_MODEL* if a
    preferred model is not yet ready.
    """
    with _install_lock:
        _refresh_available_models()
        for model in REQUIRED_MODELS:
            if not _is_model_available(model):
                print(f"[DeepSpeci] Model '{model}' not found locally — auto-installing …")
                if pull_model(model):
                    _available_models.add(model)
                else:
                    print(f"[DeepSpeci] Could not install '{model}'; using fallback '{OLLAMA_MODEL}'.")
        _refresh_available_models()


def _start_background_model_check():
    """Kick off model availability check + install in a daemon thread."""
    t = threading.Thread(target=ensure_models_available, daemon=True)
    t.start()


# Trigger background check on module import
_start_background_model_check()


def _resolve_model(task: str = None) -> str:
    """Resolve which Ollama model to use for *task*, falling back gracefully."""
    if not _models_checked:
        _refresh_available_models()
    if task and task in TASK_MODEL_ROUTING:
        preferred = TASK_MODEL_ROUTING[task]
        if _is_model_available(preferred):
            return preferred
        # Silent fallback — background install may still be running
    return OLLAMA_MODEL


def extract_json_from_response(text: str) -> str:
    """Extract JSON object or array from LLM response text that may contain surrounding prose."""
    if not text or not text.strip():
        return "{}"
    # Try ```json blocks first
    if "```json" in text:
        return text.split("```json")[1].split("```")[0].strip()
    if "```" in text:
        parts = text.split("```")
        if len(parts) >= 3:
            candidate = parts[1].strip()
            # Skip language identifiers like 'json\n'
            if candidate.startswith(("json", "JSON")):
                candidate = candidate[4:].strip()
            return candidate
    # Find the first { or [ and match its closing bracket
    for open_ch, close_ch in [('{', '}'), ('[', ']')]:
        start = text.find(open_ch)
        if start != -1:
            depth = 0
            in_string = False
            escape_next = False
            for i in range(start, len(text)):
                ch = text[i]
                if escape_next:
                    escape_next = False
                    continue
                if ch == '\\':
                    escape_next = True
                    continue
                if ch == '"':
                    in_string = not in_string
                    continue
                if in_string:
                    continue
                if ch == open_ch:
                    depth += 1
                elif ch == close_ch:
                    depth -= 1
                    if depth == 0:
                        return text[start:i+1]
    return text.strip()


def generate_response_with_json_retry(
    prompt: str,
    model_config: dict = None,
    max_retries: int = 1,
) -> dict:
    """Generate an LLM response and parse it as JSON, retrying on parse failure.

    On first failure, sends a repair prompt asking the LLM to fix the JSON.
    Returns the parsed dict/list, or raises ValueError after all retries.
    """
    import json

    config = model_config or {}
    response_text = generate_response(prompt, model_config=config)
    json_str = extract_json_from_response(response_text)

    try:
        return json.loads(json_str)
    except (json.JSONDecodeError, ValueError) as first_err:
        print(f"   [json_retry] First parse failed: {first_err}")

    # Retry: ask the LLM to fix the malformed JSON
    for attempt in range(max_retries):
        repair_prompt = (
            "The following text was supposed to be valid JSON but has syntax errors. "
            "Fix the JSON and return ONLY the corrected JSON — no commentary.\n\n"
            f"{json_str[:3000]}"
        )
        repair_text = generate_response(repair_prompt, model_config=config)
        repaired_json = extract_json_from_response(repair_text)
        try:
            return json.loads(repaired_json)
        except (json.JSONDecodeError, ValueError) as retry_err:
            print(f"   [json_retry] Repair attempt {attempt + 1} failed: {retry_err}")

    raise ValueError(f"Failed to parse JSON after {max_retries + 1} attempts")

class OllamaLLMWrapper:
    """
    A LangChain-compatible wrapper for the local Ollama REST client.
    Allows easy integration with LangChain chains and agents if needed.
    """
    def __init__(self, model_name=None):
        self.model_name = model_name or OLLAMA_MODEL

    def invoke(self, prompt: str) -> str:
        """
        Executes the prompt against the Ollama model.
        """
        return ollama_generate(prompt, self.model_name)

    def __call__(self, prompt: str) -> str:
        return self.invoke(prompt)

def generate_response(prompt: str, model_config: dict = None) -> str:
    """
    Unified interface for generating responses used throughout the DeepSpeci agents.
    Routes to the appropriate Ollama model based on task type.
    Passes per-task num_predict/num_ctx for faster inference.
    """
    if not model_config:
        model_config = {}

    task = model_config.get("task")
    model = model_config.get("model", _resolve_model(task))
    temperature = model_config.get("temperature", 0.1)
    num_predict = model_config.get("num_predict")
    num_ctx = model_config.get("num_ctx")

    # Apply task-specific defaults if not explicitly overridden
    if task and not num_predict:
        num_predict = TASK_TOKEN_LIMITS.get(task)
    if task and not num_ctx:
        num_ctx = TASK_CTX_LIMITS.get(task)

    if task:
        print(f"   [model_adapter] task={task}, model={model}, prompt_len={len(prompt)}")

    response = ollama_generate(
        prompt,
        model=model,
        temperature=temperature,
        num_predict=num_predict,
        num_ctx=num_ctx,
    )

    # Detect mock / error responses and log them clearly
    if response.startswith("Error"):
        print(f"   [model_adapter] WARNING: LLM returned error response: {response[:120]}")

    return response
