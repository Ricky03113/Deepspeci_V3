from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from graph.workflow import build_workflow

router = APIRouter()
workflow = build_workflow()

class ProcessRequest(BaseModel):
    text: str
    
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
        "validation_score": 0.0,
        "critique_feedback": "",
        "validation_passed": False,
        "ambiguity_report": [],
        "conflict_report": []
    }
    
    try:
        final_state = workflow.invoke(initial_state)
        return dict(final_state)
    except Exception as e:
        print(f"Workflow error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
