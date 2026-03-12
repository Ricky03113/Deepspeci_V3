import os
from dotenv import load_dotenv

load_dotenv()

# The Ollama model to use for inference
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3:8b")
