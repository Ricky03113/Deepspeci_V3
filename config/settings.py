import os
from dotenv import load_dotenv

load_dotenv()



# MCP Server Configuration
MCP_SERVER_URL = os.getenv("MCP_SERVER_URL", "http://localhost:3000")
JIRA_SERVER = os.getenv("JIRA_SERVER", "")

# App-specific configs
DEBUG = True
VECTOR_STORE_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "vectorstore")
