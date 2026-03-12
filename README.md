# DeepSpeci Prototype

DeepSpeci is an AI-powered requirement intelligence platform that converts enterprise requirement artifacts into structured, validated user stories.

## Features
- Extensible AI reasoning agents via LangChain.
- Deterministic requirement flow with LangGraph.
- LLM abstraction supporting local Ollama models.
- FastAPI backend for orchestration.
- Streamlit application for UI.
- Support for unstructured content (PDF, image OCR).

## Getting Started
1. **Install Dependencies:** `pip install -r requirements.txt`
2. **Configure Environment:** Create `.env` based on `.env.example` and set `OLLAMA_MODEL` (default: `llama3:8b`).
3. **Install Ollama Models:** Make sure Ollama is running and pull your desired models:
   ```bash
   ollama pull llama3:8b
   ollama pull mistral:7b
   ollama pull qwen2.5:7b
   ollama pull llama3.2-vision:11b
   ```
4. **Run Backend:** `python -m uvicorn backend.main:app --reload`
5. **Run Frontend:** `streamlit run frontend/streamlit_app.py`
