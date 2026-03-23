from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Optional
from graph.workflow import build_workflow
import json
import time
import queue
import threading
import uuid
import traceback

router = APIRouter()
workflow = build_workflow()

# ── Active task tracking for cancellation ────────────────────────
_active_tasks: dict[str, threading.Event] = {}  # task_id -> cancel_event

class ProcessRequest(BaseModel):
    text: str

class JiraFetchRequest(BaseModel):
    issue_key: str

class JiraCreateRequest(BaseModel):
    project_key: str
    summary: str
    description: str
    issue_type: str = "Story"


# ═══════════════════════════════════════════════════════════════════
# 1. Health & model endpoints
# ═══════════════════════════════════════════════════════════════════

@router.get("/health")
def health():
    """Quick health check — reports Ollama connectivity."""
    import requests as _req
    ollama_ok = False
    ollama_models = 0
    try:
        r = _req.get("http://localhost:11434/api/tags", timeout=3)
        if r.status_code == 200:
            ollama_ok = True
            ollama_models = len(r.json().get("models", []))
    except Exception:
        pass
    return {
        "status": "ok",
        "ollama": "connected" if ollama_ok else "unreachable",
        "ollama_models_loaded": ollama_models,
    }


@router.get("/models")
def list_models():
    """List available Ollama models and the task routing configuration."""
    from llm.ollama_client import list_available_models
    from config.model_config import (
        OLLAMA_MODEL, TASK_MODEL_ROUTING, SUPPORTED_MODELS,
    )
    installed = list_available_models()
    return {
        "default_model": OLLAMA_MODEL,
        "installed": installed,
        "supported": SUPPORTED_MODELS,
        "task_routing": TASK_MODEL_ROUTING,
    }


def _run_pipeline_with_progress(
    text: str,
    progress_queue: queue.Queue,
    cancel_event: threading.Event,
    task_id: str,
):
    """Run the pipeline in a thread, pushing progress events to the queue."""
    from graph.nodes import set_progress_callback, set_cancel_event

    stage_timings: dict[str, float] = {}
    _stage_start: dict[str, float] = {}

    def _on_progress(stage: str, pct: int):
        if cancel_event.is_set():
            raise InterruptedError("Pipeline cancelled by user")
        # Track stage transitions for timing
        now = time.time()
        if _stage_start:
            prev_stage = list(_stage_start.keys())[-1]
            stage_timings[prev_stage] = round(now - _stage_start[prev_stage], 2)
        _stage_start[stage] = now
        progress_queue.put({"event": "progress", "stage": stage, "percent": pct})

    set_progress_callback(_on_progress)
    set_cancel_event(cancel_event)

    initial_state = {
        "raw_input": text,
        "extracted_text": text,
        "document_type": "",
        "domain": "",
        "features": [],
        "capabilities": [],
        "user_stories": [],
        "original_stories": [],
        "validation_score": 0,
        "pre_refinement_score": 0,
        "critique_feedback": "",
        "validation_passed": False,
        "ambiguity_report": [],
        "conflict_report": [],
        "testability_report": [],
        "duplication_report": [],
        "testability_issues": [],
        "invest_compliance": [],
        "improvement_notes": [],
        "rag_context": "",
        "refinement_count": 0,
        "nlp_preprocess": {},
        "stage_timings": {},
        "pre_gate_results": {},
        "post_gate_results": {},
        "gate_comparison": [],
        "overall_quality_score": 0.0,
        "llm_pre_score": 0.0,
        "llm_post_score": 0.0,
        "improvement_score": 0.0,
        "improvement_percentage": 0.0,
    }

    t0 = time.time()
    try:
        if cancel_event.is_set():
            progress_queue.put({"event": "cancelled"})
            return
        final_state = workflow.invoke(initial_state)
        elapsed = time.time() - t0
        # Close out the last stage timing
        if _stage_start:
            last = list(_stage_start.keys())[-1]
            stage_timings[last] = round(time.time() - _stage_start[last], 2)

        print(f"[DeepSpeci] Total pipeline time: {elapsed:.1f}s")
        print(f"[DeepSpeci] Stage timings: {json.dumps(stage_timings)}")
        result = dict(final_state)
        result["total_time_seconds"] = round(elapsed, 1)
        result["stage_timings"] = stage_timings
        progress_queue.put({"event": "complete", "result": result})
    except InterruptedError:
        print(f"[DeepSpeci] Pipeline cancelled (task {task_id})")
        progress_queue.put({"event": "cancelled"})
    except Exception as e:
        traceback.print_exc()
        print(f"[DeepSpeci] Workflow error: {e}")
        progress_queue.put({"event": "error", "detail": str(e)})
    finally:
        set_progress_callback(None)
        set_cancel_event(None)
        _active_tasks.pop(task_id, None)


@router.post("/process/stream")
def process_document_stream(req: ProcessRequest):
    """SSE endpoint that streams pipeline progress then emits the final result."""
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="Input text is empty")

    task_id = str(uuid.uuid4())
    cancel_event = threading.Event()
    _active_tasks[task_id] = cancel_event
    progress_q: queue.Queue = queue.Queue()

    def _generate():
        worker = threading.Thread(
            target=_run_pipeline_with_progress,
            args=(req.text, progress_q, cancel_event, task_id),
            daemon=True,
        )
        worker.start()

        # Emit initial event with task_id so frontend can cancel
        yield f"data: {json.dumps({'event': 'started', 'task_id': task_id})}\n\n"
        yield f"data: {json.dumps({'event': 'progress', 'stage': 'Document uploaded', 'percent': 0})}\n\n"

        while True:
            try:
                msg = progress_q.get(timeout=600)
            except queue.Empty:
                yield f"data: {json.dumps({'event': 'error', 'detail': 'Pipeline timed out'})}\n\n"
                break

            evt = msg["event"]
            if evt == "progress":
                yield f"data: {json.dumps(msg)}\n\n"
            elif evt == "complete":
                yield f"data: {json.dumps({'event': 'progress', 'stage': 'Pipeline complete', 'percent': 100})}\n\n"
                yield f"data: {json.dumps({'event': 'complete', 'result': msg['result']})}\n\n"
                break
            elif evt == "cancelled":
                yield f"data: {json.dumps({'event': 'cancelled'})}\n\n"
                break
            elif evt == "error":
                yield f"data: {json.dumps(msg)}\n\n"
                break

    return StreamingResponse(_generate(), media_type="text/event-stream")


@router.post("/process/cancel")
def cancel_pipeline(task_id: str):
    """Cancel a running pipeline by task ID."""
    cancel_event = _active_tasks.get(task_id)
    if cancel_event is None:
        raise HTTPException(status_code=404, detail="Task not found or already finished")
    cancel_event.set()
    return {"status": "cancelling", "task_id": task_id}

@router.post("/process")
def process_document(req: ProcessRequest):
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="Input text is empty")
        
    initial_state = {
        "raw_input": req.text,
        "extracted_text": req.text,
        "document_type": "",
        "domain": "",
        "features": [],
        "capabilities": [],
        "user_stories": [],
        "original_stories": [],
        "validation_score": 0,
        "pre_refinement_score": 0,
        "critique_feedback": "",
        "validation_passed": False,
        "ambiguity_report": [],
        "conflict_report": [],
        "testability_report": [],
        "duplication_report": [],
        "testability_issues": [],
        "invest_compliance": [],
        "improvement_notes": [],
        "rag_context": "",
        "refinement_count": 0,
        "nlp_preprocess": {},
        "stage_timings": {},
        "pre_gate_results": {},
        "post_gate_results": {},
        "gate_comparison": [],
        "overall_quality_score": 0.0,
        "llm_pre_score": 0.0,
        "llm_post_score": 0.0,
        "improvement_score": 0.0,
        "improvement_percentage": 0.0,
    }
    
    t0 = time.time()
    try:
        final_state = workflow.invoke(initial_state)
        elapsed = time.time() - t0
        print(f"[DeepSpeci] Total pipeline time: {elapsed:.1f}s")
        result = dict(final_state)
        result["total_time_seconds"] = round(elapsed, 1)
        return result
    except Exception as e:
        traceback.print_exc()
        print(f"[DeepSpeci] Workflow error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ═══════════════════════════════════════════════════════════════════
# 3. Jira endpoints (with logging)
# ═══════════════════════════════════════════════════════════════════

@router.get("/jira/status")
def jira_status():
    """Check if Jira is configured in .env and test the connection."""
    from config.settings import JIRA_SERVER, JIRA_EMAIL, JIRA_API_TOKEN
    configured = bool(JIRA_SERVER and JIRA_EMAIL and JIRA_API_TOKEN)
    print(f"[Jira] Status check — configured={configured}, server={JIRA_SERVER or '(not set)'}")
    if not configured:
        return {
            "configured": False,
            "server": JIRA_SERVER or "(not set)",
            "message": "Set JIRA_SERVER, JIRA_EMAIL, and JIRA_API_TOKEN in .env"
        }
    from tools.jira_mcp_tools import test_connection
    result = test_connection()
    connected = result.get("connected", False)
    print(f"[Jira] Connection test — connected={connected}, user={result.get('user', '')}, error={result.get('error', '')}")
    return {
        "configured": True,
        "connected": connected,
        "server": JIRA_SERVER,
        "user": result.get("user", ""),
        "error": result.get("error", ""),
    }

@router.post("/jira/fetch")
def fetch_jira_issue(req: JiraFetchRequest):
    print(f"[Jira] Fetching issue: {req.issue_key}")
    from tools.jira_mcp_tools import fetch_issue
    result = fetch_issue(issue_key=req.issue_key)
    if "error" in result:
        print(f"[Jira] Fetch error for {req.issue_key}: {result['error']}")
        raise HTTPException(status_code=502, detail=result["error"])
    desc = result.get('description', '')
    import re as _re
    ac_lines = _re.findall(r'(?m)^\s*-?\s*AC\d+', desc)
    print(f"[Jira] Fetched {result.get('key', '?')} — desc_len={len(desc)}, lines={len(desc.splitlines())}, ac_count={len(ac_lines)}, source={result.get('source', '?')}")
    print(f"[Jira] Description preview: {desc[:200]}")
    return result

@router.post("/jira/create")
def create_jira_issue(req: JiraCreateRequest):
    print(f"[Jira] Creating issue in {req.project_key}: {req.summary[:60]}")
    print(f"[Jira] Push payload: desc_len={len(req.description)}, lines={len(req.description.splitlines())}")
    print(f"[Jira] Push preview: {req.description[:200]}")
    from tools.jira_mcp_tools import create_issue
    result = create_issue(
        project_key=req.project_key,
        summary=req.summary,
        description=req.description,
        issue_type=req.issue_type,
    )
    if "error" in result:
        print(f"[Jira] Create error: {result['error']}")
        raise HTTPException(status_code=502, detail=result["error"])
    print(f"[Jira] Created {result.get('key', '?')} — status={result.get('status', '?')}")
    return result


# ═══════════════════════════════════════════════════════════════════
# 4. Pipeline health-check / test endpoint
# ═══════════════════════════════════════════════════════════════════

_PIPELINE_TEST_INPUT = (
    "US-001\n"
    "As a registered user, I want to reset my password via email, "
    "So that I can regain access to my account.\n"
    "Acceptance Criteria:\n"
    "- Given I click 'Forgot password', When I enter my email, Then I receive a reset link within 2 minutes.\n"
    "- Given I click the reset link, When I enter a new password, Then my password is updated.\n"
)


@router.get("/pipeline/test")
def pipeline_test():
    """Run a small example through the full pipeline and return diagnostics.

    This is a synchronous lightweight test — useful for verifying that every
    stage executes and Ollama is responding.
    """
    from graph.nodes import set_progress_callback, set_cancel_event

    stages_executed: list[dict] = []
    _stage_start: dict[str, float] = {}

    def _test_progress(stage: str, pct: int):
        now = time.time()
        if _stage_start:
            prev = list(_stage_start.keys())[-1]
            stages_executed.append({
                "stage": prev,
                "time_seconds": round(now - _stage_start[prev], 2),
            })
        _stage_start[stage] = now

    set_progress_callback(_test_progress)
    set_cancel_event(None)

    initial_state = {
        "raw_input": _PIPELINE_TEST_INPUT,
        "extracted_text": _PIPELINE_TEST_INPUT,
        "document_type": "",
        "domain": "",
        "features": [],
        "capabilities": [],
        "user_stories": [],
        "original_stories": [],
        "validation_score": 0,
        "pre_refinement_score": 0,
        "critique_feedback": "",
        "validation_passed": False,
        "ambiguity_report": [],
        "conflict_report": [],
        "testability_report": [],
        "duplication_report": [],
        "testability_issues": [],
        "invest_compliance": [],
        "improvement_notes": [],
        "rag_context": "",
        "refinement_count": 0,
        "nlp_preprocess": {},
        "stage_timings": {},
        "pre_gate_results": {},
        "post_gate_results": {},
        "gate_comparison": [],
        "overall_quality_score": 0.0,
        "llm_pre_score": 0.0,
        "llm_post_score": 0.0,
        "improvement_score": 0.0,
        "improvement_percentage": 0.0,
    }

    t0 = time.time()
    error_detail = None
    try:
        final_state = workflow.invoke(initial_state)
        # Close last stage
        if _stage_start:
            last = list(_stage_start.keys())[-1]
            stages_executed.append({
                "stage": last,
                "time_seconds": round(time.time() - _stage_start[last], 2),
            })
    except Exception as e:
        traceback.print_exc()
        error_detail = str(e)
        final_state = {}
    finally:
        set_progress_callback(None)

    elapsed = round(time.time() - t0, 2)

    # Detect which model was used
    from config.model_config import OLLAMA_MODEL, TASK_MODEL_ROUTING
    from llm.model_adapter import _resolve_model
    model_used = _resolve_model("story_refinement")

    return {
        "status": "error" if error_detail else "ok",
        "error": error_detail,
        "total_time_seconds": elapsed,
        "stages_executed": stages_executed,
        "model_used": model_used,
        "document_type": final_state.get("document_type", ""),
        "domain": final_state.get("domain", ""),
        "stories_count": len(final_state.get("user_stories", [])),
        "validation_score": final_state.get("validation_score", 0),
        "validation_passed": final_state.get("validation_passed", False),
        "improvement_score": final_state.get("improvement_score", 0.0),
        "improvement_percentage": final_state.get("improvement_percentage", 0.0),
    }
