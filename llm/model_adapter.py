from llm.ollama_client import generate_response as ollama_generate
from config.model_config import OLLAMA_MODEL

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
    It now routes exclusively to the local Ollama inference engine.
    """
    if not model_config:
        model_config = {}
        
    # We ignore legacy HF configurations and use Ollama directly
    # Can allow overriding the ollama model via config if passed
    model = model_config.get("model", OLLAMA_MODEL)
    
    wrapper = OllamaLLMWrapper(model_name=model)
    return wrapper.invoke(prompt)
