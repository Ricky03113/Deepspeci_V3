from langgraph.graph import StateGraph, START, END
from graph.nodes import (
    DeepSpecState,
    classify_and_detect_node,
    store_embeddings_node,
    retrieve_context_node,
    extract_features_node,
    extract_capabilities_node,
    generate_stories_from_features_node,
    generate_stories_from_capabilities_node,
    generate_stories_from_existing_node,
    nlp_preprocess_node,
    critique_and_refine_node,
    acceptance_criteria_node,
    pre_refinement_gates_node,
    post_refinement_gates_node,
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

def _parallel_quality_analysis(state: DeepSpecState) -> dict:
    """Run ambiguity, conflict, and testability analysis in parallel using threads."""
    import concurrent.futures
    import time

    stories = state.get("user_stories", [])
    domain = state.get("domain", "General software")

    t0 = time.time()
    results = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
        from agents.ambiguity_agent import detect_ambiguities
        from agents.conflict_agent import detect_conflicts
        from agents.testability_agent import analyze_testability

        futures = {
            executor.submit(detect_ambiguities, stories, domain): "ambiguity_report",
            executor.submit(detect_conflicts, stories, domain): "conflict_report",
            executor.submit(analyze_testability, stories, domain): "testability_report",
        }
        for future in concurrent.futures.as_completed(futures):
            key = futures[future]
            try:
                results[key] = future.result()
            except Exception as e:
                print(f"   Parallel {key} failed: {e}")
                results[key] = []

    elapsed = time.time() - t0
    print(f"   [parallel_quality] completed in {elapsed:.1f}s")
    return results

def parallel_quality_node(state: DeepSpecState):
    """Node that runs ambiguity, conflict, and testability agents in parallel."""
    from graph.nodes import _emit_progress, _check_cancelled
    _emit_progress("Running quality checks", 70)
    _check_cancelled()
    stories = state.get("user_stories", [])
    print(f"-> Running Quality Analysis (parallel: ambiguity + conflict + testability) — stories={len(stories)}")
    result = _parallel_quality_analysis(state)
    # Log per-agent results
    for key in ["ambiguity_report", "conflict_report", "testability_report"]:
        items = result.get(key, [])
        print(f"   [{key}] returned {len(items)} items")
    return result

def build_workflow():
    workflow = StateGraph(DeepSpecState)

    # ── Shared entry node (combined classify + domain) ──────────
    workflow.add_node("classify_and_detect", classify_and_detect_node)
    workflow.add_node("store_embeddings", store_embeddings_node)
    workflow.add_node("retrieve_context", retrieve_context_node)

    # ── BRD pipeline ────────────────────────────────────────────
    workflow.add_node("extract_features", extract_features_node)
    workflow.add_node("generate_brd_stories", generate_stories_from_features_node)

    # ── Tech Spec pipeline ──────────────────────────────────────
    workflow.add_node("extract_capabilities", extract_capabilities_node)
    workflow.add_node("generate_tech_stories", generate_stories_from_capabilities_node)

    # ── User Story pipeline ─────────────────────────────────────
    workflow.add_node("load_existing_stories", generate_stories_from_existing_node)

    # ── Quality analysis (parallel) ─────────────────────────────
    workflow.add_node("nlp_preprocess", nlp_preprocess_node)
    workflow.add_node("parallel_quality", parallel_quality_node)

    # ── Quality gates (pre-refinement) ──────────────────────────
    workflow.add_node("pre_refinement_gates", pre_refinement_gates_node)

    # ── Acceptance criteria generation ──────────────────────────
    workflow.add_node("acceptance_criteria", acceptance_criteria_node)

    # ── Combined critique + refine + validate (single LLM call) ─
    workflow.add_node("critique_and_refine", critique_and_refine_node)

    # ── Quality gates (post-refinement) ─────────────────────────
    workflow.add_node("post_refinement_gates", post_refinement_gates_node)

    # ── Linear flow: no validation loop ─────────────────────────
    workflow.add_edge(START, "classify_and_detect")

    # ── Route early: user stories skip embeddings & retrieval ──
    workflow.add_conditional_edges("classify_and_detect", route_document, {
        "brd_pipeline": "store_embeddings",
        "tech_spec_pipeline": "store_embeddings",
        "user_story_pipeline": "load_existing_stories",
    })

    workflow.add_edge("store_embeddings", "retrieve_context")

    # ── Conditional routing by document type (BRD vs Tech) ──────
    workflow.add_conditional_edges("retrieve_context", route_document, {
        "brd_pipeline": "extract_features",
        "tech_spec_pipeline": "extract_capabilities",
        "user_story_pipeline": "load_existing_stories",  # won't reach but keeps map complete
    })

    # Pipeline 1: BRD
    workflow.add_edge("extract_features", "generate_brd_stories")
    workflow.add_edge("generate_brd_stories", "nlp_preprocess")

    # Pipeline 2: Tech Spec
    workflow.add_edge("extract_capabilities", "generate_tech_stories")
    workflow.add_edge("generate_tech_stories", "nlp_preprocess")

    # Pipeline 3: User Story — skips embeddings & retrieval entirely
    workflow.add_edge("load_existing_stories", "nlp_preprocess")

    # NLP preprocess → LLM quality analysis → Pre-gates → AC → Critique+Refine → Post-gates → END
    workflow.add_edge("nlp_preprocess", "parallel_quality")

    # ── Quality → Pre-Refinement Gates → AC → Critique+Refine → Post-Refinement Gates → END ─
    workflow.add_edge("parallel_quality", "pre_refinement_gates")
    workflow.add_edge("pre_refinement_gates", "acceptance_criteria")
    workflow.add_edge("acceptance_criteria", "critique_and_refine")
    workflow.add_edge("critique_and_refine", "post_refinement_gates")
    workflow.add_edge("post_refinement_gates", END)

    return workflow.compile()
