import os
from dotenv import load_dotenv

load_dotenv()

# The Ollama model to use for inference (default / fallback)
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3:8b")

# Supported Ollama models
SUPPORTED_MODELS = [
    "llama3:8b",
    "qwen2.5:7b",
    "mistral:7b",
    "qwen2.5:3b",
    "llama3.2-vision:11b",
]

# ── Task-specific model routing ──────────────────────────────────
# Tier 1 (fast)       : Simple classification — small, fast models
# Tier 2 (analysis)   : Analytical tasks     — balanced models
# Tier 3 (generation) : Complex generation   — most capable models
TASK_MODEL_ROUTING = {
    # Tier 1 — fast
    "domain_detection":      "qwen2.5:3b",
    "classification":        "qwen2.5:3b",
    "classify_and_detect":   "qwen2.5:3b",
    # Tier 2 — analysis (use fast model for quality checks)
    "feature_extraction":    "mistral:7b",
    "capability_extraction": "mistral:7b",
    "ambiguity_detection":   "qwen2.5:3b",
    "conflict_detection":    "qwen2.5:3b",
    "testability_analysis":  "qwen2.5:3b",
    "critique":              "mistral:7b",
    # Tier 3 — generation
    "story_generation":      "llama3:8b",
    "story_refinement":      "llama3:8b",
    "validation":            "llama3:8b",
}

# ── Per-task token limits (num_predict) ──────────────────────────
# Keeps responses compact and inference fast.
TASK_TOKEN_LIMITS = {
    # Tier 1 — fast classification (short JSON output)
    "domain_detection":      256,
    "classification":        256,
    "classify_and_detect":   256,
    # Tier 2 — analysis (medium JSON output)
    "feature_extraction":    512,
    "capability_extraction": 512,
    "ambiguity_detection":   512,
    "conflict_detection":    512,
    "testability_analysis":  512,
    "critique":              768,
    # Tier 3 — generation (larger JSON output — multiple stories)
    "story_generation":      2048,
    "story_refinement":      2048,
    "validation":            768,
}

# Context window per task (num_ctx) — smaller = faster KV-cache setup
TASK_CTX_LIMITS = {
    "domain_detection":      2048,
    "classification":        2048,
    "classify_and_detect":   2048,
    "feature_extraction":    4096,
    "capability_extraction": 4096,
    "ambiguity_detection":   4096,
    "conflict_detection":    4096,
    "testability_analysis":  4096,
    "critique":              4096,
    "story_generation":      4096,
    "story_refinement":      4096,
    "validation":            4096,
}

# Models to auto-install (in priority order)
REQUIRED_MODELS = ["llama3:8b", "mistral:7b", "qwen2.5:3b"]
