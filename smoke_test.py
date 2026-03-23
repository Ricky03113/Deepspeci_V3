"""Quick smoke test: verify all DeepSpeci imports and workflow compilation."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))

from config.model_config import OLLAMA_MODEL, SUPPORTED_MODELS
print(f"Model config OK: {OLLAMA_MODEL}, supported: {SUPPORTED_MODELS}")

from config.settings import MCP_SERVER_URL, JIRA_SERVER, VECTOR_STORE_PATH
print(f"Settings OK: MCP={MCP_SERVER_URL}")

from llm.ollama_client import generate_response as ollama_gen
print(f"Ollama client OK: {ollama_gen.__name__}")

from llm.model_adapter import OllamaLLMWrapper, generate_response
print(f"Model adapter OK: wrapper={OllamaLLMWrapper.__name__}, func={generate_response.__name__}")

from agents.doc_classifier import classify_document
from agents.domain_detector import detect_domain
from agents.feature_extractor import extract_features
from agents.capability_extractor import extract_capabilities
from agents.story_generator import generate_stories
from agents.story_refiner import refine_stories
from agents.critique_agent import critique_stories
from agents.validation_agent import validate_stories
print("All agents imported OK")

from graph.nodes import DeepSpecState
print(f"Graph nodes OK: state keys: {list(DeepSpecState.__annotations__.keys())}")

from graph.workflow import build_workflow
wf = build_workflow()
print(f"Workflow compiled OK: {type(wf).__name__}")

from tools.document_processing import process_document
print("Document processing OK")

from tools.jira_mcp_tools import jira_get_issue, jira_create_issue, jira_update_issue, confluence_get_page
print(f"MCP tools OK: {[t.name for t in [jira_get_issue, jira_create_issue, jira_update_issue, confluence_get_page]]}")

print()
print("=== ALL IMPORTS PASS ===")
