import operator
from typing import TypedDict, Annotated, List
from agents.doc_classifier import classify_document
from agents.domain_detector import detect_domain
from agents.feature_extractor import extract_features
from agents.capability_extractor import extract_capabilities
from agents.story_generator import generate_stories
from agents.story_refiner import refine_stories
from agents.critique_agent import critique_stories
from agents.validation_agent import validate_stories

class DeepSpecState(TypedDict):
    # Inputs
    raw_input: str
    extracted_text: str

    # Global
    document_type: str
    domain: str

    # Extraction results
    features: list
    capabilities: list

    # Generation results
    user_stories: list

    # Validation
    validation_score: float
    critique_feedback: str
    validation_passed: bool
    ambiguity_report: list
    conflict_report: list

# Node functions
def classify_doc_node(state: DeepSpecState):
    print("-> Classifying Document...")
    doc_type = classify_document(state.get("extracted_text", ""))
    return {"document_type": doc_type}

def detect_domain_node(state: DeepSpecState):
    print("-> Detecting Domain...")
    domain = detect_domain(state.get("extracted_text", ""))
    return {"domain": domain}

def extract_features_node(state: DeepSpecState):
    print("-> Extracting Features (BRD)...")
    features = extract_features(state.get("extracted_text", ""), state.get("domain", "General software"))
    return {"features": features}

def extract_capabilities_node(state: DeepSpecState):
    print("-> Extracting Capabilities (Tech Spec)...")
    caps = extract_capabilities(state.get("extracted_text", ""), state.get("domain", "General software"))
    return {"capabilities": caps}

def generate_stories_from_features_node(state: DeepSpecState):
    print("-> Generating Stories from Features...")
    stories = generate_stories(state.get("features", []), state.get("domain", "General software"), "features")
    return {"user_stories": stories, "validation_passed": False}

def generate_stories_from_capabilities_node(state: DeepSpecState):
    print("-> Generating Stories from Capabilities...")
    stories = generate_stories(state.get("capabilities", []), state.get("domain", "General software"), "capabilities")
    return {"user_stories": stories, "validation_passed": False}

def generate_stories_from_existing_node(state: DeepSpecState):
    print("-> Loading Existing Stories...")
    return {"user_stories": [{"story_id": "US-001", "description": state.get("extracted_text", "")}]}

def critique_node(state: DeepSpecState):
    print("-> Critiquing Stories...")
    result = critique_stories(state.get("user_stories", []))
    return {
        "validation_score": result.get("quality_score", 0.0),
        "critique_feedback": result.get("feedback", "")
    }

def refine_stories_node(state: DeepSpecState):
    print("-> Refining Stories...")
    critique = {
        "feedback": state.get("critique_feedback", "")
    }
    refined = refine_stories(state.get("user_stories", []), critique)
    return {"user_stories": refined}

def validate_node(state: DeepSpecState):
    print("-> Final Validation...")
    result = validate_stories(state.get("user_stories", []))
    return {
        "validation_passed": result.get("passed", False),
        "ambiguity_report": result.get("ambiguity_report", []),
        "conflict_report": result.get("conflict_report", [])
    }
