"""
Atlassian Rovo MCP Tool Wrappers.

These tools communicate with an MCP server rather than calling
the Jira/Confluence REST API directly. No JIRA_USERNAME or
JIRA_API_TOKEN are required — authentication is handled by the
MCP server itself.
"""

from langchain_core.tools import tool
import httpx
import json
from config.settings import MCP_SERVER_URL, JIRA_SERVER


def _mcp_call(action: str, params: dict) -> dict:
    """Send an action to the Atlassian Rovo MCP server."""
    payload = {
        "action": action,
        "params": params,
    }
    try:
        with httpx.Client(timeout=30.0) as client:
            response = client.post(
                f"{MCP_SERVER_URL}/execute",
                json=payload,
                headers={"Content-Type": "application/json"},
            )
            if response.status_code == 200:
                return response.json()
            return {"error": f"MCP server returned {response.status_code}: {response.text}"}
    except httpx.ConnectError:
        return {"error": f"Could not connect to MCP server at {MCP_SERVER_URL}. Is the Atlassian Rovo MCP server running?"}
    except Exception as e:
        return {"error": f"MCP call failed: {str(e)}"}


@tool
def jira_get_issue(issue_key: str) -> str:
    """Fetch details of a Jira issue via the Atlassian Rovo MCP server."""
    result = _mcp_call("jira.get_issue", {"issue_key": issue_key, "server": JIRA_SERVER})
    return json.dumps(result, indent=2)


@tool
def jira_create_issue(project_key: str, summary: str, description: str, issue_type: str = "Story") -> str:
    """Create a new Jira issue (e.g. a validated User Story) via the Atlassian Rovo MCP server."""
    result = _mcp_call("jira.create_issue", {
        "project_key": project_key,
        "summary": summary,
        "description": description,
        "issue_type": issue_type,
        "server": JIRA_SERVER,
    })
    return json.dumps(result, indent=2)


@tool
def jira_update_issue(issue_key: str, fields: dict) -> str:
    """Update an existing Jira issue via the Atlassian Rovo MCP server."""
    result = _mcp_call("jira.update_issue", {
        "issue_key": issue_key,
        "fields": fields,
        "server": JIRA_SERVER,
    })
    return json.dumps(result, indent=2)


@tool
def confluence_get_page(page_id: str) -> str:
    """Fetch content of a Confluence page via the Atlassian Rovo MCP server."""
    result = _mcp_call("confluence.get_page", {"page_id": page_id, "server": JIRA_SERVER})
    return json.dumps(result, indent=2)
