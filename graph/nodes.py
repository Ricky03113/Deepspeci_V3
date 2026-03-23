from typing import TypedDict
import time
from agents.doc_classifier import classify_document, classify_and_detect_domain
from agents.domain_detector import detect_domain
from agents.feature_extractor import extract_features
from agents.capability_extractor import extract_capabilities
from agents.story_generator import generate_stories
from agents.story_refiner import refine_stories
from agents.critique_agent import critique_stories
from agents.validation_agent import validate_stories, validate_stories_lightweight
from agents.ambiguity_agent import detect_ambiguities
from agents.conflict_agent import detect_conflicts
from agents.testability_agent import analyze_testability
from agents.acceptance_criteria_agent import generate_acceptance_criteria
from agents.nlp_preprocess import run_nlp_preprocess
from agents.quality_gate_orchestrator import run_all_gates
from tools.traceability import PipelineTrace

# Threshold below which FAISS embedding/retrieval is skipped (chars)
_SMALL_INPUT_THRESHOLD = 1500

# ── Stage progress callback ─────────────────────────────────────
# Set by the backend to receive real-time stage updates.
_progress_callback = None

# ── Cancellation event ──────────────────────────────────────────
_cancel_event = None


def set_progress_callback(cb):
    """Register a callable(stage: str, pct: int) for progress updates."""
    global _progress_callback
    _progress_callback = cb


def set_cancel_event(event):
    """Register a threading.Event used to signal pipeline cancellation."""
    global _cancel_event
    _cancel_event = event


def _check_cancelled():
    """Raise InterruptedError if the pipeline has been cancelled."""
    if _cancel_event is not None and _cancel_event.is_set():
        raise InterruptedError("Pipeline cancelled by user")


def _emit_progress(stage: str, pct: int):
    """Emit a progress event if a callback is registered."""
    _check_cancelled()
    if _progress_callback:
        try:
            _progress_callback(stage, pct)
        except InterruptedError:
            raise
        except Exception:
            pass


def _log_timing(label: str, start: float):
    elapsed = time.time() - start
    print(f"   [{label}] completed in {elapsed:.1f}s")


def _log_stage(label: str, **kwargs):
    """Structured stage log with optional key-value context."""
    parts = [f"[{label}]"]
    for k, v in kwargs.items():
        parts.append(f"{k}={v}")
    print(f"   {' '.join(parts)}")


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
    original_stories: list          # <-- stores pre-refinement snapshot

    # Validation
    validation_score: float
    pre_refinement_score: float
    critique_feedback: str
    validation_passed: bool
    ambiguity_report: list
    conflict_report: list
    testability_report: list
    duplication_report: list
    invest_compliance: list
    testability_issues: list
    improvement_notes: list         # <-- per-story improvement descriptions

    # LLM evaluation scores (penalty-based from analysis findings)
    llm_pre_score: float            # LLM evaluation score BEFORE refinement
    llm_post_score: float           # LLM evaluation score AFTER refinement
    improvement_score: float        # llm_post - llm_pre (absolute improvement)
    improvement_percentage: float   # percentage improvement over pre-score

    # Quality gates (9-gate pipeline)
    pre_gate_results: dict          # gate results BEFORE refinement
    post_gate_results: dict         # gate results AFTER refinement
    gate_comparison: list           # pre vs. post comparison table
    overall_quality_score: float    # gate-only weighted score (0-100)

    # RAG context
    rag_context: str

    # Loop guard
    refinement_count: int

    # NLP pre-processing results (fast deterministic checks)
    nlp_preprocess: dict

    # Timing
    stage_timings: dict


# ── Core pipeline nodes ──────────────────────────────────────────

def classify_doc_node(state: DeepSpecState):
    t0 = time.time()
    print("-> Classifying Document...")
    doc_type = classify_document(state.get("extracted_text", ""))
    _log_timing("classify_doc", t0)
    return {"document_type": doc_type}

def detect_domain_node(state: DeepSpecState):
    t0 = time.time()
    print("-> Detecting Domain...")
    domain = detect_domain(state.get("extracted_text", ""))
    _log_timing("detect_domain", t0)
    return {"domain": domain}

def classify_and_detect_node(state: DeepSpecState):
    """Combined node: classify document type AND detect domain in a single LLM call.

    Uses a fast deterministic pre-check to skip LLM for obvious user-story
    documents, dramatically reducing latency for that path.
    """
    _emit_progress("Classifying document & detecting domain", 10)
    t0 = time.time()
    text = state.get("extracted_text", "")

    # ── Fast deterministic pre-check for user stories ────────────
    from agents.story_parser import is_user_story_document
    if is_user_story_document(text):
        print("-> Document classified as User Stories (deterministic — no LLM call)")
        # Use keyword-based domain detection instead of defaulting to General software
        from agents.domain_detector import detect_domain_by_keywords
        kw_domain, kw_confidence = detect_domain_by_keywords(text)
        domain = kw_domain if kw_confidence >= 0.1 else "General software"
        print(f"   [Domain] Keyword domain for user stories: {domain} (confidence={kw_confidence:.2f})")
        _log_timing("classify_and_detect (deterministic)", t0)
        return {
            "document_type": "User stories",
            "domain": domain,
        }

    print("-> Classifying Document & Detecting Domain (combined)...")
    result = classify_and_detect_domain(text)
    _log_timing("classify_and_detect", t0)
    return {
        "document_type": result.get("document_type", "Other"),
        "domain": result.get("domain", "General software"),
    }

def store_embeddings_node(state: DeepSpecState):
    """Chunk text and store in a fresh in-memory FAISS index (session-isolated).
    Skipped for small inputs where RAG adds no value.
    Uses content hashing to skip re-embedding identical documents.
    """
    _emit_progress("Generating embeddings", 20)
    text = state.get("extracted_text", "")
    if len(text.strip()) < _SMALL_INPUT_THRESHOLD:
        print(f"-> Skipping FAISS because document size ({len(text.strip())} chars) below threshold ({_SMALL_INPUT_THRESHOLD} chars).")
        return {}

    t0 = time.time()
    print("-> Storing embeddings in FAISS...")
    try:
        from tools.document_processing import chunk_text
        from vector.faiss_store import VectorDBWrapper, _text_hash

        if not text.strip():
            return {}

        content_hash = _text_hash(text)
        import graph.nodes as _self

        # Reuse existing session VDB if hash matches (cache hit)
        old_vdb = getattr(_self, '_session_vdb', None)
        if old_vdb is not None and getattr(old_vdb, '_content_hash', None) == content_hash:
            print(f"   FAISS cache hit — reusing existing embeddings.")
            _log_timing("store_embeddings (cached)", t0)
            return {}

        # Clear stale index
        if old_vdb is not None:
            old_vdb.clear()

        chunks = chunk_text(text)
        vdb = VectorDBWrapper(persist=False)
        vdb.add_texts(
            chunks,
            metadatas=[{"source": "input_doc", "chunk": i} for i in range(len(chunks))],
            content_hash=content_hash,
        )
        print(f"   Stored {len(chunks)} chunks in FAISS (session-isolated).")
        _self._session_vdb = vdb
    except Exception as e:
        print(f"   FAISS storage skipped: {e}")
    _log_timing("store_embeddings", t0)
    return {}

def retrieve_context_node(state: DeepSpecState):
    """Retrieve relevant context from the session-isolated FAISS index.
    Skipped for small inputs. Uses domain+doc_type for a targeted query.
    """
    _emit_progress("Retrieving context", 30)
    text = state.get("extracted_text", "")
    if len(text.strip()) < _SMALL_INPUT_THRESHOLD:
        print(f"-> Skipping FAISS retrieval — document size ({len(text.strip())} chars) below threshold ({_SMALL_INPUT_THRESHOLD} chars).")
        return {"rag_context": ""}

    t0 = time.time()
    print("-> Retrieving RAG context from FAISS...")
    try:
        import graph.nodes as _self
        vdb = getattr(_self, '_session_vdb', None)
        if vdb is None:
            print("   No session FAISS index found, skipping retrieval.")
            return {"rag_context": ""}

        domain = state.get("domain", "General software")
        doc_type = state.get("document_type", "")
        # Build a more targeted retrieval query
        query = f"{domain} {doc_type} requirements features capabilities user stories acceptance criteria"

        docs = vdb.search(query, k=4)
        # Filter out stub entries and rank by length (longer chunks have more info)
        valid_docs = [d for d in docs if d.page_content.strip() and d.page_content != "Initialization stub"]
        valid_docs.sort(key=lambda d: len(d.page_content), reverse=True)

        rag_context = "\n\n".join([d.page_content for d in valid_docs[:3]])
        if len(rag_context) > 2500:
            rag_context = rag_context[:2500]
        if rag_context.strip():
            print(f"   Retrieved {len(valid_docs)} relevant chunks (best {min(3, len(valid_docs))} used).")
            _log_timing("retrieve_context", t0)
            return {"rag_context": rag_context}
    except Exception as e:
        print(f"   RAG retrieval skipped: {e}")
    _log_timing("retrieve_context", t0)
    return {"rag_context": ""}


# ── Feature / Capability extraction ─────────────────────────────

def extract_features_node(state: DeepSpecState):
    _emit_progress("Extracting features", 40)
    t0 = time.time()
    text = state.get("extracted_text", "")
    domain = state.get("domain", "General software")
    print(f"-> Extracting Features (BRD) — input_chars={len(text)}, domain={domain}")
    features = extract_features(text, domain)
    _log_stage("extract_features", features_found=len(features))
    _log_timing("extract_features", t0)
    return {"features": features}

def extract_capabilities_node(state: DeepSpecState):
    _emit_progress("Extracting capabilities", 40)
    t0 = time.time()
    text = state.get("extracted_text", "")
    domain = state.get("domain", "General software")
    print(f"-> Extracting Capabilities (Tech Spec) — input_chars={len(text)}, domain={domain}")
    caps = extract_capabilities(text, domain)
    _log_stage("extract_capabilities", capabilities_found=len(caps))
    _log_timing("extract_capabilities", t0)
    return {"capabilities": caps}


# ── Story generation ─────────────────────────────────────────────

def generate_stories_from_features_node(state: DeepSpecState):
    _emit_progress("Generating user stories", 50)
    _check_cancelled()
    t0 = time.time()
    features = state.get("features", [])
    domain = state.get("domain", "General software")
    print(f"-> Generating Stories from Features — features={len(features)}, domain={domain}")
    import copy
    stories = generate_stories(features, domain, "features")
    originals = copy.deepcopy(stories)
    _log_stage("generate_stories_features", stories_generated=len(stories))
    _log_timing("generate_stories_features", t0)
    return {"user_stories": stories, "original_stories": originals, "validation_passed": False}

def generate_stories_from_capabilities_node(state: DeepSpecState):
    _emit_progress("Generating user stories", 50)
    _check_cancelled()
    t0 = time.time()
    caps = state.get("capabilities", [])
    domain = state.get("domain", "General software")
    print(f"-> Generating Stories from Capabilities — capabilities={len(caps)}, domain={domain}")
    import copy
    stories = generate_stories(caps, domain, "capabilities")
    originals = copy.deepcopy(stories)
    _log_stage("generate_stories_caps", stories_generated=len(stories))
    _log_timing("generate_stories_caps", t0)
    return {"user_stories": stories, "original_stories": originals, "validation_passed": False}

def generate_stories_from_existing_node(state: DeepSpecState):
    """Parse existing user stories from raw text deterministically.

    Uses regex-based extraction — NO LLM call.  This ensures:
    - 2 input stories always produce exactly 2 parsed stories
    - No hallucinated/invented stories
    - Fast execution (< 1s)
    """
    _emit_progress("Parsing existing stories", 50)
    _check_cancelled()
    t0 = time.time()
    print("-> Parsing Existing Stories (deterministic — no LLM)...")

    text = state.get("extracted_text", "")
    from agents.story_parser import parse_user_stories
    import copy

    stories = parse_user_stories(text)
    originals = copy.deepcopy(stories)

    _log_stage("parse_existing_stories", input_chars=len(text), stories_found=len(stories))
    _log_timing("parse_existing_stories", t0)
    return {
        "user_stories": stories,
        "original_stories": originals,
        "validation_passed": False,
    }


# ── Quality analysis agents (parallelizable) ────────────────────

def nlp_preprocess_node(state: DeepSpecState):
    """Fast deterministic NLP checks — runs before LLM-based quality agents."""
    t0 = time.time()
    _emit_progress("NLP pre-processing", 60)
    print("-> Running NLP Pre-processing (fast deterministic checks)...")
    stories = state.get("user_stories", [])
    result = run_nlp_preprocess(stories)
    _log_stage("nlp_preprocess", stories=len(stories), issues=result['total_issues'],
               vague=len(result.get('vague_language', [])),
               criteria=len(result.get('criteria_issues', [])),
               duplicates=len(result.get('duplicates', [])),
               contradictions=len(result.get('contradictions', [])))
    _log_timing("nlp_preprocess", t0)
    return {"nlp_preprocess": result}

def ambiguity_node(state: DeepSpecState):
    t0 = time.time()
    print("-> Detecting Ambiguities...")
    stories = state.get("user_stories", [])
    domain = state.get("domain", "General software")
    report = detect_ambiguities(stories, domain)
    _log_timing("ambiguity", t0)
    return {"ambiguity_report": report}

def conflict_node(state: DeepSpecState):
    t0 = time.time()
    print("-> Detecting Conflicts...")
    stories = state.get("user_stories", [])
    domain = state.get("domain", "General software")
    report = detect_conflicts(stories, domain)
    _log_timing("conflict", t0)
    return {"conflict_report": report}

def testability_node(state: DeepSpecState):
    t0 = time.time()
    print("-> Analyzing Testability...")
    stories = state.get("user_stories", [])
    domain = state.get("domain", "General software")
    report = analyze_testability(stories, domain)
    _log_timing("testability", t0)
    return {"testability_report": report}

def acceptance_criteria_node(state: DeepSpecState):
    t0 = time.time()
    print("-> Generating/Enhancing Acceptance Criteria...")
    stories = state.get("user_stories", [])
    from tools.document_processing import stories_needing_ac
    needs_ids = stories_needing_ac(stories)
    if not needs_ids:
        print("   Acceptance criteria already valid — skipping generation.")
        return {}
    # Only send stories that need AC generation to the LLM
    stories_to_enhance = [s for s in stories if isinstance(s, dict) and s.get("story_id") in needs_ids]
    already_valid = [s for s in stories if isinstance(s, dict) and s.get("story_id") not in needs_ids]
    print(f"   {len(stories_to_enhance)} stories need AC generation, {len(already_valid)} already valid")
    domain = state.get("domain", "General software")
    enhanced = generate_acceptance_criteria(stories_to_enhance, domain)
    # Merge back: enhanced stories replace originals, valid stories kept as-is
    enhanced_map = {s.get("story_id", ""): s for s in enhanced if isinstance(s, dict)}
    result = []
    for s in stories:
        if not isinstance(s, dict):
            result.append(s)
            continue
        sid = s.get("story_id", "")
        if sid in enhanced_map:
            result.append(enhanced_map[sid])
        else:
            result.append(s)
    _log_timing("acceptance_criteria", t0)
    return {"user_stories": result}


# ── Quality Gate evaluation nodes ────────────────────────────────

def pre_refinement_gates_node(state: DeepSpecState):
    """Run all 9 quality gates BEFORE LLM refinement.

    These scores establish a baseline; post-refinement scores measure
    improvement. Deterministic only — no LLM calls, targets < 1s.
    """
    _emit_progress("Running quality gates (pre-refinement)", 75)
    t0 = time.time()
    stories = state.get("user_stories", [])
    domain = state.get("domain", "General software")
    nlp_data = state.get("nlp_preprocess", {})
    ambiguity_report = state.get("ambiguity_report", [])
    conflict_report = state.get("conflict_report", [])
    testability_report = state.get("testability_report", [])

    print(f"-> Running Pre-Refinement Quality Gates (9 gates) — stories={len(stories)}")

    gate_report = run_all_gates(
        stories=stories,
        domain=domain,
        nlp_data=nlp_data,
        ambiguity_report=ambiguity_report,
        conflict_report=conflict_report,
        testability_report=testability_report,
    )

    _log_stage("pre_gates",
               overall=gate_report["overall_score"],
               passed=f"{gate_report['gates_passed']}/{gate_report['gates_total']}",
               blocking=gate_report["blocking_gates"])
    for gid, gr in gate_report.get("gate_results", {}).items():
        print(f"   [pre][{gid}] score={gr.get('score')} pass={gr.get('pass')} "
              f"threshold={gr.get('threshold')} applicable={gr.get('applicable', True)}")
    _log_timing("pre_refinement_gates", t0)

    return {
        "pre_gate_results": gate_report,
        "pre_refinement_score": gate_report["overall_score"],
    }


def post_refinement_gates_node(state: DeepSpecState):
    """Re-run all 9 quality gates AFTER LLM refinement.

    Compares against pre-refinement scores and computes gate deltas.
    """
    _emit_progress("Running quality gates (post-refinement)", 92)
    t0 = time.time()
    stories = state.get("user_stories", [])
    domain = state.get("domain", "General software")

    # Re-run NLP on refined stories for accurate post-refinement analysis
    post_nlp = run_nlp_preprocess(stories) if stories else {}

    print(f"-> Running Post-Refinement Quality Gates (9 gates) — stories={len(stories)}")

    gate_report = run_all_gates(
        stories=stories,
        domain=domain,
        nlp_data=post_nlp,
        ambiguity_report=state.get("ambiguity_report", []),
        conflict_report=state.get("conflict_report", []),
        testability_report=state.get("testability_report", []),
    )

    # Build comparison table
    from tools.traceability import build_gate_comparison
    pre_results = state.get("pre_gate_results", {}).get("gate_results", {})
    post_results = gate_report.get("gate_results", {})
    comparison = build_gate_comparison(pre_results, post_results)

    gate_score = gate_report["overall_score"]

    # ── Blended scoring: 70% penalty model + 30% gate score ──────
    llm_pre_raw = state.get("llm_pre_score", 0)
    llm_post_raw = state.get("llm_post_score", 0)
    pre_gate_score = state.get("pre_gate_results", {}).get("overall_score", 0)
    post_gate_score = gate_score  # from gate_report above

    blended_pre = round(0.7 * llm_pre_raw + 0.3 * pre_gate_score, 1)
    blended_post = round(0.7 * llm_post_raw + 0.3 * post_gate_score, 1)

    # Floor guard: prevent unrealistically low display scores
    blended_pre = max(blended_pre, 50.0)
    blended_post = max(blended_post, 50.0)

    improvement = round(blended_post - blended_pre, 1)
    improvement_pct = round((improvement / max(blended_pre, 1)) * 100, 1) if blended_pre > 0 else 0.0

    # Gate compliance: pass only when zero blocking gates
    blocking = gate_report.get("blocking_gates", [])
    compliance_passed = len(blocking) == 0

    # ── Debug logging ────────────────────────────────────────────
    print(f"   [Score] Gate weighted score: {gate_score}")
    print(f"   [Score] Penalty model: pre={llm_pre_raw}, post={llm_post_raw}")
    print(f"   [Score] Gate scores: pre={pre_gate_score}, post={post_gate_score}")
    print(f"   [Score] Blended: pre={blended_pre}, post={blended_post} (delta={improvement}, {improvement_pct}%)")
    print(f"   [Score] Gate compliance: {'PASSED' if compliance_passed else 'BLOCKED by ' + ', '.join(blocking)}")

    _log_stage("post_gates",
               gate_score=gate_score,
               blended_pre=blended_pre,
               blended_post=blended_post,
               improvement=improvement,
               improvement_pct=improvement_pct,
               compliance=compliance_passed,
               passed=f"{gate_report['gates_passed']}/{gate_report['gates_total']}",
               blocking=gate_report["blocking_gates"])
    for gid, gr in gate_report.get("gate_results", {}).items():
        print(f"   [post][{gid}] score={gr.get('score')} pass={gr.get('pass')} "
              f"threshold={gr.get('threshold')} applicable={gr.get('applicable', True)}")
    _log_timing("post_refinement_gates", t0)

    return {
        "post_gate_results": gate_report,
        "gate_comparison": comparison,
        "overall_quality_score": gate_score,
        "validation_score": gate_score,
        "validation_passed": compliance_passed,
        "llm_pre_score": blended_pre,
        "llm_post_score": blended_post,
        "improvement_score": improvement,
        "improvement_percentage": improvement_pct,
    }


# ── Critique / Refinement / Validation ───────────────────────────

def critique_and_refine_node(state: DeepSpecState):
    """Combined critique + refinement + validation in a single node.

    Uses quality analysis reports to guide targeted refinement so that
    even already-valid stories get meaningful improvements.
    Also performs INVEST compliance and duplication checks.

    Quality score is computed deterministically from analysis findings,
    NOT trusted from the LLM output.
    """
    t0 = time.time()
    stories = state.get("user_stories", [])
    domain = state.get("domain", "General software")
    ambiguity_report = state.get("ambiguity_report", [])
    conflict_report = state.get("conflict_report", [])
    testability_report = state.get("testability_report", [])
    nlp = state.get("nlp_preprocess", {})

    print("-> Critiquing, Refining & Validating Stories (combined)...")
    _emit_progress("Refining & validating stories", 85)
    _check_cancelled()

    # ── Compute quality score deterministically from findings ────
    def _compute_quality_score(stories_list, nlp_data, amb_report, conf_report, test_report):
        """Compute score from actual analysis — never from LLM output."""
        import re as _qre
        score = 100
        n_stories = max(len(stories_list), 1)

        # NLP findings (deterministic)
        vague_count = len(nlp_data.get("vague_language", []))
        criteria_issues = len(nlp_data.get("criteria_issues", []))
        dup_count = len(nlp_data.get("duplicates", []))
        contradiction_count = len(nlp_data.get("contradictions", []))

        score -= vague_count * 3          # -3 per story with vague language
        score -= criteria_issues * 5      # -5 per story with criteria issues
        score -= dup_count * 4            # -4 per duplicate pair
        score -= contradiction_count * 6  # -6 per contradiction

        # LLM-based quality findings
        amb_issues = 0
        if isinstance(amb_report, list):
            for a in amb_report:
                if isinstance(a, dict):
                    amb_issues += len(a.get("issues", []))
        score -= amb_issues * 2  # -2 per ambiguity issue

        conf_issues = 0
        if isinstance(conf_report, list):
            conf_issues = len(conf_report)
        score -= conf_issues * 5  # -5 per conflict

        test_issues = 0
        if isinstance(test_report, list):
            for t_item in test_report:
                if isinstance(t_item, dict):
                    test_issues += len(t_item.get("issues", []))
        score -= test_issues * 3  # -3 per testability issue

        # ── Structural penalties (mild) ──────────────────────────
        _gwt_re = _qre.compile(r'(?i)\bgiven\b.*\bwhen\b.*\bthen\b')
        _struct_re = _qre.compile(r'(?i)\bas\s+a\b.*\bi\s+want\b')
        for s in stories_list:
            if not isinstance(s, dict):
                continue
            desc = s.get("description", "") or ""
            acs = s.get("acceptance_criteria", [])
            # Penalty: no "As a... I want..." structure
            if not _struct_re.search(desc):
                score -= 1
            # Penalty: no BDD-format acceptance criteria
            if isinstance(acs, list) and acs:
                gwt_count = sum(1 for ac in acs if _gwt_re.search(str(ac)))
                if gwt_count == 0:
                    score -= 2  # no GWT at all
            elif not acs:
                score -= 2  # no ACs at all

        # Bonus for stories that already have acceptance criteria
        stories_with_ac = sum(
            1 for s in stories_list
            if isinstance(s, dict) and s.get("acceptance_criteria")
        )
        ac_ratio = stories_with_ac / n_stories
        score += int(ac_ratio * 10)  # up to +10 for full AC coverage

        return max(0, min(100, score))

    # Build quality-analysis context for the refiner
    quality_findings = []

    # NLP pre-processing findings (fast deterministic)
    for v in nlp.get("vague_language", []):
        quality_findings.append(f"Vague language in {v.get('story_id','')}: {v.get('message','')}")
    for c in nlp.get("criteria_issues", []):
        for iss in c.get("issues", []):
            quality_findings.append(f"Criteria issue in {c.get('story_id','')}: {iss}")
    for d in nlp.get("duplicates", []):
        quality_findings.append(f"Duplicate: {d.get('message','')}")
    for ct in nlp.get("contradictions", []):
        quality_findings.append(f"Contradiction: {ct.get('message','')}")

    # LLM-based quality findings
    if ambiguity_report:
        for a in ambiguity_report:
            if isinstance(a, dict):
                sid = a.get("story_id", "")
                issues = a.get("issues", [])
                for iss in issues:
                    quality_findings.append(f"Ambiguity in {sid}: {iss}")
            else:
                quality_findings.append(f"Ambiguity: {a}")
    if conflict_report:
        for c in conflict_report:
            if isinstance(c, dict):
                quality_findings.append(f"Conflict between {c.get('story_ids', [])}: {c.get('description', '')}")
            else:
                quality_findings.append(f"Conflict: {c}")
    if testability_report:
        for t_item in testability_report:
            if isinstance(t_item, dict):
                sid = t_item.get("story_id", "")
                for iss in t_item.get("issues", []):
                    quality_findings.append(f"Testability issue in {sid}: {iss}")
            else:
                quality_findings.append(f"Testability: {t_item}")

    # ── Gate diagnostics: feed failing pre-refinement gates to LLM ──
    pre_gate_data = state.get("pre_gate_results", {})
    if isinstance(pre_gate_data, dict):
        from config.gate_config import get_gate_config
        gate_cfg = get_gate_config()
        gate_items = pre_gate_data.get("gate_results", {})
        # Sort by weight (highest-impact gates first)
        sorted_gates = sorted(
            gate_items.items(),
            key=lambda kv: gate_cfg.get(kv[0], {}).get("weight", 0),
            reverse=True,
        )
        gate_findings = []
        for gid, gr in sorted_gates:
            if not gr.get("pass", True):
                name = gr.get("gate_name", gid)
                reason = gr.get("reason", "")
                fix = gr.get("suggested_fix", "")
                entry = f"Gate '{name}' FAILED (score {gr.get('score', 0)})"
                if reason:
                    entry += f": {reason}"
                if fix and fix != "No action needed":
                    entry += f" — Fix: {fix}"
                gate_findings.append(entry)
                # Include per-story issues from failing gates
                for ps in gr.get("per_story", [])[:5]:
                    ps_issues = ps.get("issues", [])
                    if ps_issues:
                        gate_findings.append(
                            f"  {ps.get('story_id', '?')}: {'; '.join(ps_issues[:3])}"
                        )
        # Cap gate findings and append
        quality_findings.extend(gate_findings[:20])

    # Cap total findings to top 10 most impactful (prevents hallucination)
    if len(quality_findings) > 10:
        quality_findings = quality_findings[:10]

    import json
    from llm.model_adapter import generate_response_with_json_retry

    findings_text = "\n".join(f"- {f}" for f in quality_findings) if quality_findings else "No specific issues found, but still improve clarity and precision."

    story_count = len(stories)

    # Pre-refinement quality score (LLM evaluation — penalty-based)
    pre_score = _compute_quality_score(stories, nlp, ambiguity_report, conflict_report, testability_report)
    print(f"   [Score] Pre-refinement LLM score: {pre_score}/100 ({len(quality_findings)} findings)")

    # Serialize stories outside the f-string to avoid brace-parsing issues
    _truncated = []
    for s in stories:
        if isinstance(s, dict):
            _truncated.append({k: (v[:300] if isinstance(v, str) and k == 'description' else v) for k, v in s.items()})
        else:
            _truncated.append(str(s)[:200])
    stories_json = json.dumps(_truncated, indent=1)

    # Build prompt using string concatenation to avoid f-string brace issues
    json_template = """{
  "user_stories": [
    {
      "story_id": "<preserve original ID>",
      "title": "<concise title>",
      "description": "As a [role], I want [action], So that [benefit]",
      "acceptance_criteria": ["AC1: Given ..., When ..., Then ...", "AC2: Given ..., When ..., Then ..."]
    }
  ],
  "improvement_notes": [
    {"story_id": "<ID>", "changes": ["Removed ambiguous term 'quickly'", "Added measurable SLA 'within 2 minutes'", "Converted AC to Given/When/Then format"]}
  ],
  "invest_compliance": [
    {
      "story_id": "<ID>",
      "independent": true, "negotiable": true, "valuable": true,
      "estimable": true, "small": true, "testable": true,
      "issues": []
    }
  ],
  "duplication_report": []
}"""

    prompt = (
        f"You are an expert Agile Product Owner in the '{domain}' domain.\n\n"
        f"TASK: Refine the {story_count} user stories below.\n\n"
        f"QUALITY FINDINGS:\n{findings_text}\n\n"
        f"RULES:\n"
        f"1. Fix every issue listed above.\n"
        f"2. Use concrete, measurable terms (no vague words like 'quickly', 'easily', 'various').\n"
        f'3. Description format: "As a [specific role], I want [concrete action], So that [measurable benefit]"\n'
        f"4. Acceptance criteria MUST use BDD format with numbered IDs:\n"
        f'   "AC1: Given [context], When [action], Then [measurable outcome]"\n'
        f'   "AC2: Given [context], When [action], Then [measurable outcome]"\n'
        f"5. Ensure INVEST: Independent, Negotiable, Valuable, Estimable, Small, Testable.\n"
        f"6. Flag duplicates in duplication_report but do NOT merge or remove stories.\n"
        f"7. Output EXACTLY {story_count} user stories — one for each input story.\n"
        f"   Preserve the original story_id of each input story.\n"
        f"8. Rewrite acceptance criteria completely in BDD format. Do NOT append to originals.\n"
        f"   Provide a complete, clean set of acceptance criteria for each story.\n"
        f"   You MUST produce at least as many ACs as the original. Never reduce AC count.\n"
        f"   Ensure sequential numbering: AC1, AC2, AC3, etc.\n"
        f"9. For improvement_notes, list SPECIFIC changes as an array per story. Examples:\n"
        f'   - "Removed ambiguous term \'quickly\'"\n'
        f'   - "Added measurable SLA \'within 2 minutes\'"\n'
        f'   - "Converted acceptance criteria to Given/When/Then structure"\n'
        f'   - "Added error handling scenario as AC4"\n'
        f"   Do NOT use generic descriptions like 'Refined description'.\n"
        f"10. Improve ONLY where issues are identified. Do NOT add new features,\n"
        f"    assumptions, or requirements beyond the given context.\n"
        f"    Preserve original story intent and scope.\n\n"
        f"Return ONLY this JSON:\n{json_template}\n\n"
        f"Stories to refine ({story_count} total):\n{stories_json}\n"
    )
    try:
        data = generate_response_with_json_retry(
            prompt,
            model_config={"temperature": 0.2, "task": "story_refinement"},
        )

        refined = data.get("user_stories", stories)
        if isinstance(refined, list) and not refined:
            refined = stories

        # Safeguard: ensure AC numbering is sequential and unique (replace, not merge)
        import re as _re
        if isinstance(refined, list):
            for rs in refined:
                if not isinstance(rs, dict):
                    continue
                acs = rs.get("acceptance_criteria", [])
                if not isinstance(acs, list):
                    continue
                # Re-number ACs sequentially to avoid duplicated IDs
                renumbered = []
                for i, ac in enumerate(acs, 1):
                    ac_str = str(ac).strip()
                    # Strip existing AC ID prefix and re-number
                    ac_str = _re.sub(r'(?i)^AC\d+\s*[:\-]\s*', '', ac_str)
                    renumbered.append(f"AC{i}: {ac_str}")
                rs["acceptance_criteria"] = renumbered

        # ── AC count guarantee: refined must have >= original ACs ──
        orig_map_ac = {s.get("story_id", ""): s for s in stories if isinstance(s, dict)}
        if isinstance(refined, list):
            for rs in refined:
                if not isinstance(rs, dict):
                    continue
                sid = rs.get("story_id", "")
                orig_story = orig_map_ac.get(sid)
                if not orig_story:
                    continue
                orig_acs = orig_story.get("acceptance_criteria", [])
                if not isinstance(orig_acs, list):
                    continue
                refined_acs = rs.get("acceptance_criteria", [])
                if len(refined_acs) < len(orig_acs):
                    # Append missing originals (converted to BDD if possible)
                    existing_count = len(refined_acs)
                    for j, orig_ac in enumerate(orig_acs[existing_count:], existing_count + 1):
                        ac_str = str(orig_ac).strip()
                        ac_str = _re.sub(r'(?i)^AC\d+\s*[:\-]\s*', '', ac_str)
                        refined_acs.append(f"AC{j}: {ac_str}")
                    rs["acceptance_criteria"] = refined_acs

        # Re-run NLP checks on refined stories for post-refinement score
        from agents.nlp_preprocess import run_nlp_preprocess
        post_nlp = run_nlp_preprocess(refined) if isinstance(refined, list) else nlp

        # Comparison-based post-refinement scoring
        post_base = _compute_quality_score(
            refined, post_nlp, ambiguity_report, conflict_report, testability_report
        )

        # Add comparison bonus for measurable improvements over originals
        comparison_bonus = 0
        orig_map = {s.get("story_id", ""): s for s in stories if isinstance(s, dict)}
        _vague_words = {"quickly", "easily", "various", "appropriate", "relevant",
                        "significant", "reasonable", "adequate", "properly", "efficiently",
                        "effectively", "seamlessly", "robust", "optimal", "flexible",
                        "scalable", "user-friendly", "intuitive", "simple", "fast"}
        for rs in (refined if isinstance(refined, list) else []):
            if not isinstance(rs, dict):
                continue
            sid = rs.get("story_id", "")
            orig = orig_map.get(sid)
            if not orig:
                continue
            orig_desc = (orig.get("description", "") or "").lower()
            new_desc = (rs.get("description", "") or "").lower()
            orig_acs = orig.get("acceptance_criteria", [])
            new_acs = rs.get("acceptance_criteria", [])
            # Bonus: vague terms removed
            orig_vague = sum(1 for w in _vague_words if w in orig_desc)
            new_vague = sum(1 for w in _vague_words if w in new_desc)
            if orig_vague > new_vague:
                comparison_bonus += (orig_vague - new_vague) * 2
            # Bonus: measurable thresholds added (numbers with units)
            orig_measures = len(_re.findall(r'\d+\s*(?:second|minute|hour|ms|%|percent)', orig_desc + " ".join(str(a) for a in orig_acs)))
            new_measures = len(_re.findall(r'\d+\s*(?:second|minute|hour|ms|%|percent)', new_desc + " ".join(str(a) for a in new_acs)))
            if new_measures > orig_measures:
                comparison_bonus += (new_measures - orig_measures) * 2
            # Bonus: AC converted to GWT format
            orig_gwt = sum(1 for ac in orig_acs if _re.search(r'(?i)\bgiven\b.*\bwhen\b.*\bthen\b', str(ac)))
            new_gwt = sum(1 for ac in new_acs if _re.search(r'(?i)\bgiven\b.*\bwhen\b.*\bthen\b', str(ac)))
            if new_gwt > orig_gwt:
                comparison_bonus += (new_gwt - orig_gwt) * 2
            # Bonus: AC completeness improved
            if len(new_acs) > len(orig_acs):
                comparison_bonus += (len(new_acs) - len(orig_acs)) * 1

        post_score_with_bonus = min(100, post_base + comparison_bonus)
        score = post_score_with_bonus
        print(f"   [Score] Post-refinement penalty score: {score}/100 (base={post_base}, comparison_bonus=+{comparison_bonus})")

        notes = data.get("improvement_notes", [])
        # Normalize: LLM may return changes as a list or string
        for n in notes:
            if isinstance(n, dict) and isinstance(n.get("changes"), list):
                n["changes"] = "; ".join(n["changes"])
        invest = data.get("invest_compliance", [])
        duplication = data.get("duplication_report", [])

        _log_timing("critique_refine_validate", t0)
        return {
            "user_stories": refined,
            "critique_feedback": f"Score: {score}/100 ({len(quality_findings)} issues found, {len(notes)} improvements made)",
            "improvement_notes": notes,
            "invest_compliance": invest,
            "duplication_report": duplication,
            "refinement_count": state.get("refinement_count", 0) + 1,
            "llm_pre_score": pre_score,
            "llm_post_score": score,
        }
    except Exception as e:
        print(f"   Critique+refine+validate error: {e}")
        _log_timing("critique_refine_validate", t0)
        return {
            "user_stories": stories,
            "critique_feedback": f"Refinement failed: {e}",
            "improvement_notes": [],
            "invest_compliance": [],
            "duplication_report": [],
            "refinement_count": state.get("refinement_count", 0) + 1,
        }


def critique_node(state: DeepSpecState):
    t0 = time.time()
    print("-> Critiquing Stories...")
    result = critique_stories(state.get("user_stories", []))
    _log_timing("critique", t0)
    return {
        "validation_score": result.get("quality_score", 0),
        "critique_feedback": result.get("feedback", "")
    }

def refine_stories_node(state: DeepSpecState):
    t0 = time.time()
    print("-> Refining Stories...")
    stories = state.get("user_stories", [])
    critique = {
        "feedback": state.get("critique_feedback", "")
    }
    refined = refine_stories(stories, critique)
    _log_timing("refine_stories", t0)
    return {
        "user_stories": refined,
        "refinement_count": state.get("refinement_count", 0) + 1,
    }

def validate_node(state: DeepSpecState):
    t0 = time.time()
    print("-> Final Validation (lightweight — reusing quality analysis)...")
    existing_reports = {
        "ambiguity_report": state.get("ambiguity_report", []),
        "conflict_report": state.get("conflict_report", []),
        "testability_report": state.get("testability_report", []),
    }
    result = validate_stories_lightweight(
        state.get("user_stories", []),
        existing_reports=existing_reports,
    )
    _log_timing("validate", t0)
    return {
        "validation_passed": result.get("passed", False),
        "ambiguity_report": result.get("ambiguity_report", []),
        "conflict_report": result.get("conflict_report", []),
        "duplication_report": result.get("duplication_report", []),
        "testability_issues": result.get("testability_issues", []),
        "invest_compliance": result.get("invest_compliance", []),
    }
