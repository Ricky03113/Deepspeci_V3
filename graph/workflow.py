from langgraph.graph import StateGraph, START, END
from graph.nodes import (
    DeepSpecState,
    classify_doc_node,
    detect_domain_node,
    extract_features_node,
    extract_capabilities_node,
    generate_stories_from_features_node,
    generate_stories_from_capabilities_node,
    generate_stories_from_existing_node,
    critique_node,
    refine_stories_node,
    validate_node
)

def route_document(state: DeepSpecState):
    doc_type = state.get("document_type", "Other").lower()
    if "brd" in doc_type:
        return "brd_pipeline"
    elif "technical" in doc_type or "spec" in doc_type:
        return "tech_spec_pipeline"
    elif "stor" in doc_type:
        return "user_story_pipeline"
    else:
        # Default to BRD pipeline
        return "brd_pipeline"

def route_critique(state: DeepSpecState):
    score = state.get("validation_score", 0.0)
    if score >= 0.8:
        return "validate_node"
    return "refine_stories_node"

def route_validation(state: DeepSpecState):
    if state.get("validation_passed", False):
        return END
    # If it fails final validation, we refine again
    return "refine_stories_node"

def build_workflow():
    workflow = StateGraph(DeepSpecState)

    # Nodes
    workflow.add_node("detect_domain", detect_domain_node)
    workflow.add_node("classify_doc", classify_doc_node)
    
    workflow.add_node("extract_features", extract_features_node)
    workflow.add_node("generate_brd_stories", generate_stories_from_features_node)
    
    workflow.add_node("extract_capabilities", extract_capabilities_node)
    workflow.add_node("generate_tech_stories", generate_stories_from_capabilities_node)
    
    workflow.add_node("load_existing_stories", generate_stories_from_existing_node)
    
    workflow.add_node("critique_node", critique_node)
    workflow.add_node("refine_stories_node", refine_stories_node)
    workflow.add_node("validate_node", validate_node)

    # Entry point
    workflow.add_edge(START, "detect_domain")
    workflow.add_edge("detect_domain", "classify_doc")
    
    # Conditional Routing off Document Type
    workflow.add_conditional_edges("classify_doc", route_document, {
        "brd_pipeline": "extract_features",
        "tech_spec_pipeline": "extract_capabilities",
        "user_story_pipeline": "load_existing_stories"
    })

    # Pipeline 1: BRD
    workflow.add_edge("extract_features", "generate_brd_stories")
    workflow.add_edge("generate_brd_stories", "critique_node")
    
    # Pipeline 2: Tech Spec
    workflow.add_edge("extract_capabilities", "generate_tech_stories")
    workflow.add_edge("generate_tech_stories", "critique_node")

    # Pipeline 3: User Story
    workflow.add_edge("load_existing_stories", "critique_node")

    # Critique Loop (Hallucination Reduction)
    workflow.add_conditional_edges("critique_node", route_critique, {
        "validate_node": "validate_node",
        "refine_stories_node": "refine_stories_node"
    })
    
    workflow.add_edge("refine_stories_node", "critique_node")

    # Quality Guardrail
    workflow.add_conditional_edges("validate_node", route_validation, {
        END: END,
        "refine_stories_node": "refine_stories_node"
    })

    return workflow.compile()
