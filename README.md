# DeepSpeci — AI-Powered Requirement Intelligence Platform

> **DeepSpeci** converts enterprise requirement artifacts (BRDs, Technical Specifications, raw user stories, PDFs, images) into structured, validated, INVEST-compliant user stories using a deterministic AI pipeline built on LangGraph, LangChain agents, Ollama LLMs, and FAISS-backed RAG.

---

## Table of Contents

1. [System Overview](#1-system-overview)
2. [High-Level Architecture](#2-high-level-architecture)
3. [Directory Structure & File Map](#3-directory-structure--file-map)
4. [LangGraph Workflow Orchestration](#4-langgraph-workflow-orchestration)
5. [Agent Descriptions & Responsibilities](#5-agent-descriptions--responsibilities)
6. [RAG Pipeline & FAISS Integration](#6-rag-pipeline--faiss-integration)
7. [Ollama LLM Integration](#7-ollama-llm-integration)
8. [Jira & Confluence MCP Integration](#8-jira--confluence-mcp-integration)
9. [Document Processing Pipeline](#9-document-processing-pipeline)
10. [Frontend-Backend Communication](#10-frontend-backend-communication)
11. [Validation & Quality Scoring Pipeline](#11-validation--quality-scoring-pipeline)
12. [State Management](#12-state-management)
13. [Configuration & Environment](#13-configuration--environment)
14. [Installation & Setup](#14-installation--setup)
15. [API Reference](#15-api-reference)

---

## 1. System Overview

DeepSpeci is a full-stack AI system that ingests unstructured or semi-structured requirement documents and produces high-quality user stories through a multi-agent orchestration pipeline. The system:

- **Classifies** incoming documents (BRD, Technical Specification, User Story) and detects the business domain.
- **Extracts** features or capabilities based on document type using specialised LangChain agents.
- **Generates** user stories with acceptance criteria in Given/When/Then format.
- **Validates** quality through parallel analysis: ambiguity detection, conflict detection, testability scoring, and INVEST compliance checking.
- **Refines** stories iteratively through a critique-refine loop (up to 3 iterations or until quality score ≥ 80/100).
- **Integrates** with Jira for issue fetching/creation and supports Atlassian Rovo MCP as a fallback transport.

**Tech Stack:** Python 3.10+ · FastAPI · Streamlit · LangGraph · LangChain · Ollama · FAISS · PyMuPDF · pdfplumber · pytesseract

---

## 2. High-Level Architecture

```mermaid
graph TB
    subgraph Frontend ["Frontend — Streamlit :8501"]
        UI[Streamlit App]
        T1[Paste Text Tab]
        T2[Upload Document Tab]
        T3[Jira / Confluence Tab]
        UI --> T1
        UI --> T2
        UI --> T3
    end

    subgraph Backend ["Backend — FastAPI :8000"]
        API[FastAPI Router]
        WF[LangGraph Workflow]
        API --> WF
    end

    subgraph Agents ["LangChain Agent Layer"]
        DC[Doc Classifier]
        DD[Domain Detector]
        FE[Feature Extractor]
        CE[Capability Extractor]
        SG[Story Generator]
        SR[Story Refiner]
        CA[Critique Agent]
        VA[Validation Agent]
        AA[Ambiguity Agent]
        CFA[Conflict Agent]
        TA[Testability Agent]
        ACA[Acceptance Criteria Agent]
    end

    subgraph LLM ["LLM Layer"]
        OL[Ollama REST API :11434]
        MA[Model Adapter]
        MA --> OL
    end

    subgraph Storage ["Storage & Retrieval"]
        FAISS[(FAISS VectorDB)]
        EMB[Ollama Embeddings]
        FAISS --> EMB
    end

    subgraph External ["External Services"]
        JIRA[Jira Cloud REST API]
        MCP[Atlassian Rovo MCP]
    end

    UI -->|HTTP POST /process| API
    UI -->|HTTP POST /jira/fetch| API
    UI -->|HTTP POST /jira/create| API
    WF --> Agents
    Agents --> MA
    WF --> FAISS
    API --> JIRA
    API --> MCP
```

---

## 3. Directory Structure & File Map

```
DeepSpeci_V2/
├── README.md                          # This documentation file
├── requirements.txt                   # Python dependencies (19 packages)
├── smoke_test.py                      # Quick smoke tests
├── test_models.py                     # Model integration tests
├── verify_token.py                    # Jira token verification utility
│
├── agents/                            # LangChain agent implementations
│   ├── __init__.py
│   ├── doc_classifier.py             # Document type classification
│   ├── domain_detector.py            # Business domain detection
│   ├── feature_extractor.py          # Feature extraction (BRD pipeline)
│   ├── capability_extractor.py       # Capability extraction (Tech Spec pipeline)
│   ├── story_generator.py            # User story generation
│   ├── story_refiner.py              # Story refinement from critique
│   ├── critique_agent.py             # Quality scoring (0–100 scale)
│   ├── validation_agent.py           # Final validation pass
│   ├── ambiguity_agent.py            # Ambiguity detection
│   ├── conflict_agent.py             # Logical conflict detection
│   ├── testability_agent.py          # Testability analysis & scoring
│   └── acceptance_criteria_agent.py  # Given/When/Then criteria generation
│
├── backend/                           # FastAPI server
│   ├── __init__.py
│   ├── main.py                       # App factory, CORS, health check
│   └── routes.py                     # API endpoint definitions
│
├── config/                            # Configuration & environment
│   ├── __init__.py
│   ├── settings.py                   # Environment variable loading
│   └── model_config.py              # Ollama model configuration
│
├── data/
│   └── vectorstore/
│       └── deepspeci_docs/
│           └── index.faiss           # Persistent FAISS index (optional)
│
├── frontend/                          # Streamlit UI
│   ├── __init__.py
│   └── streamlit_app.py             # 3-tab application interface
│
├── graph/                             # LangGraph workflow orchestration
│   ├── __init__.py
│   ├── workflow.py                   # StateGraph builder & routing logic
│   └── nodes.py                      # Node functions & DeepSpecState
│
├── llm/                               # LLM abstraction layer
│   ├── __init__.py
│   ├── model_adapter.py             # Task-based model routing & JSON parsing
│   └── ollama_client.py             # Raw Ollama REST client
│
├── tools/                             # Document & integration tools
│   ├── __init__.py
│   ├── document_processing.py       # PDF/DOCX/TXT/Image extraction & chunking
│   └── jira_mcp_tools.py            # Jira REST + MCP dual-mode client
│
└── vector/                            # Vector store abstraction
    ├── __init__.py
    └── faiss_store.py                # VectorDBWrapper (FAISS + OllamaEmbeddings)
```

---

## 4. LangGraph Workflow Orchestration

The core processing engine is a **LangGraph `StateGraph`** defined in `graph/workflow.py`. It orchestrates all 12 agents through a directed graph with conditional branching and a bounded critique-refine loop.

### 4.1 Workflow Graph

```mermaid
flowchart TD
    START((START)) --> detect_domain
    detect_domain --> classify_doc
    classify_doc --> store_embeddings
    store_embeddings --> retrieve_context

    retrieve_context --> route_document{Route by<br/>Document Type}

    route_document -->|BRD| extract_features
    route_document -->|Tech Spec| extract_capabilities
    route_document -->|User Story| load_existing_stories

    extract_features --> generate_brd_stories[generate_stories<br/>BRD pipeline]
    extract_capabilities --> generate_tech_stories[generate_stories<br/>Tech Spec pipeline]

    generate_brd_stories --> parallel_quality
    generate_tech_stories --> parallel_quality
    load_existing_stories --> parallel_quality

    parallel_quality --> acceptance_criteria
    acceptance_criteria --> critique_node

    critique_node --> route_critique{Score ≥ 80<br/>OR iterations ≥ 3?}
    route_critique -->|Yes| validate_node
    route_critique -->|No| refine_stories

    refine_stories --> critique_node

    validate_node --> route_validation{Validation<br/>Passed OR<br/>iterations ≥ 3?}
    route_validation -->|Yes| END_NODE((END))
    route_validation -->|No| refine_stories_v[refine_stories]
    refine_stories_v --> validate_node
```

### 4.2 Routing Functions

| Function | Location | Logic |
|---|---|---|
| `route_document()` | `workflow.py` | Checks `state["document_type"]` — routes to `extract_features` (BRD), `extract_capabilities` (Tech Spec), or `load_existing_stories` (User Story / default) |
| `route_critique()` | `workflow.py` | Returns `"validate_node"` if `refinement_count >= 3` OR `validation_score >= 80`; otherwise `"refine_stories"` |
| `route_validation()` | `workflow.py` | Returns `"__end__"` if `validation_passed` is `True` OR `refinement_count >= 3`; otherwise `"refine_stories"` |

### 4.3 Parallel Quality Analysis

The `parallel_quality_node` uses `ThreadPoolExecutor(max_workers=3)` to run three agents concurrently:

| Agent | Function | Output Field |
|---|---|---|
| Ambiguity Agent | `_parallel_quality_analysis("ambiguity", ...)` | `ambiguity_report` |
| Conflict Agent | `_parallel_quality_analysis("conflict", ...)` | `conflict_report` |
| Testability Agent | `_parallel_quality_analysis("testability", ...)` | `testability_report`, `testability_issues`, `invest_compliance` |

---

## 5. Agent Descriptions & Responsibilities

All 12 agents follow a uniform pattern: **construct prompt → `generate_response()` → `extract_json_from_response()` → parse & return structured data**.

### 5.1 Agent Pipeline

```mermaid
flowchart LR
    subgraph Agent ["Agent Pattern"]
        P[Build Prompt] --> G[generate_response<br/>via Model Adapter]
        G --> E[extract_json_from_response]
        E --> R[Parse & Return<br/>Structured Dict]
    end
    G -.->|REST API| O[Ollama :11434]
```

### 5.2 Agent Reference

| # | Agent | File | Purpose | Key Output |
|---|---|---|---|---|
| 1 | **Doc Classifier** | `agents/doc_classifier.py` | Classifies document into BRD, Technical Specification, or User Story | `document_type` (string) |
| 2 | **Domain Detector** | `agents/domain_detector.py` | Detects business domain (e.g., Banking, Healthcare, E-commerce) | `domain` (string) |
| 3 | **Feature Extractor** | `agents/feature_extractor.py` | Extracts business features from BRDs with descriptions + priorities | `features` (list of dicts) |
| 4 | **Capability Extractor** | `agents/capability_extractor.py` | Extracts technical capabilities from Tech Specs | `capabilities` (list of dicts) |
| 5 | **Story Generator** | `agents/story_generator.py` | Generates user stories with acceptance criteria in GWT format | `user_stories` (list of dicts) |
| 6 | **Story Refiner** | `agents/story_refiner.py` | Refines stories based on critique feedback; has guardrail to skip if stories already match "As a" format | `user_stories` (list of dicts) |
| 7 | **Critique Agent** | `agents/critique_agent.py` | Scores stories 0–100 (internally converts 0.0–1.0 → 0–100) with actionable feedback | `validation_score`, `critique_feedback` |
| 8 | **Validation Agent** | `agents/validation_agent.py` | Final pass/fail validation with detailed reasoning | `validation_passed` (bool), `validation_score` |
| 9 | **Ambiguity Agent** | `agents/ambiguity_agent.py` | Detects vague, ambiguous, or unclear requirements | `ambiguity_report` (list of strings) |
| 10 | **Conflict Agent** | `agents/conflict_agent.py` | Detects logical contradictions between requirements | `conflict_report` (list of strings) |
| 11 | **Testability Agent** | `agents/testability_agent.py` | Scores testability per story, checks INVEST compliance | `testability_report`, `invest_compliance`, `testability_issues` |
| 12 | **Acceptance Criteria Agent** | `agents/acceptance_criteria_agent.py` | Generates/enriches Given/When/Then criteria; has guardrail to skip if GWT already present | `user_stories` (updated with acceptance criteria) |

---

## 6. RAG Pipeline & FAISS Integration

DeepSpeci uses **Retrieval-Augmented Generation** to inject relevant document context into agent prompts.

### 6.1 Sequence

```mermaid
sequenceDiagram
    participant WF as Workflow
    participant DP as Document Processor
    participant VDB as VectorDBWrapper
    participant EMB as OllamaEmbeddings
    participant FAISS as FAISS Index

    WF->>DP: chunk_text(extracted_text)
    DP-->>WF: text chunks (size=2000, overlap=300)
    WF->>VDB: create in-memory VDB
    VDB->>EMB: embed chunks via Ollama
    EMB-->>VDB: embeddings
    VDB->>FAISS: add vectors to index
    Note over WF: store_embeddings_node saves VDB<br/>on module attribute _session_vdb
    WF->>VDB: search(query, k=5)
    VDB->>FAISS: similarity_search
    FAISS-->>VDB: top-k results
    VDB-->>WF: RAG context (truncated to 2000 chars)
```

### 6.2 Key Implementation Details

| Component | Detail |
|---|---|
| **Vector Store** | `VectorDBWrapper` in `vector/faiss_store.py` — wraps `FAISS` from `langchain_community` |
| **Embeddings** | `OllamaEmbeddings(model="llama3:8b")` — same model as inference |
| **Chunking** | `RecursiveCharacterTextSplitter` — `chunk_size=2000`, `overlap=300`, separators: `["\n\n", "\n", ". ", " ", ""]` |
| **Session Isolation** | In-memory VDB per request, stored at `graph.nodes._session_vdb` (module-level attribute) |
| **Context Truncation** | `retrieve_context_node` truncates joined RAG results to 2000 characters |
| **Persistence** | Optional persistent mode writes to `data/vectorstore/` via `faiss_store.persist()` |

---

## 7. Ollama LLM Integration

DeepSpeci uses **Ollama** as its LLM backend, communicating via REST API to a locally-hosted Ollama server.

### 7.1 Architecture

```mermaid
flowchart LR
    subgraph App ["DeepSpeci Application"]
        MA[Model Adapter<br/>model_adapter.py]
        OC[Ollama Client<br/>ollama_client.py]
        MA --> OC
    end

    subgraph Ollama ["Ollama Server :11434"]
        API["/api/generate"]
        LLM1["llama3:8b (default)"]
        LLM2["mistral:7b"]
        LLM3["qwen2.5:7b"]
        LLM4["llama3.2-vision:11b"]
        API --> LLM1
        API --> LLM2
        API --> LLM3
        API --> LLM4
    end

    OC -->|HTTP POST| API
```

### 7.2 Model Routing

The `MODEL_ROUTING` dictionary in `llm/model_adapter.py` maps each task to a specific model. By default, all 11 tasks route to `llama3:8b`:

```python
MODEL_ROUTING = {
    "classify":          "llama3:8b",
    "domain":            "llama3:8b",
    "extract_features":  "llama3:8b",
    "extract_capabilities": "llama3:8b",
    "generate_stories":  "llama3:8b",
    "refine":            "llama3:8b",
    "critique":          "llama3:8b",
    "validate":          "llama3:8b",
    "ambiguity":         "llama3:8b",
    "conflict":          "llama3:8b",
    "testability":       "llama3:8b",
}
```

This design allows per-task model specialization (e.g., use a larger model for critique) by changing a single mapping entry.

### 7.3 JSON Extraction

`extract_json_from_response()` handles LLM output parsing with two strategies:
1. **Fenced block**: Extracts content from `` ```json ... ``` `` markers
2. **Bracket matching**: Falls back to finding the first `{` or `[` and matching the closing bracket

### 7.4 Ollama Client Configuration

| Parameter | Default | Description |
|---|---|---|
| `model` | `llama3:8b` | Model to run inference with |
| `temperature` | `0.4` | Sampling temperature |
| `top_p` | `0.9` | Nucleus sampling parameter |
| `timeout` | `120` | HTTP timeout in seconds |
| `base_url` | `http://localhost:11434` | Ollama server address |

---

## 8. Jira & Confluence MCP Integration

DeepSpeci supports bidirectional Jira integration with a **dual-mode architecture**: primary REST API with MCP JSON-RPC fallback.

### 8.1 Architecture

```mermaid
flowchart TD
    subgraph DeepSpeci ["DeepSpeci"]
        JT[jira_mcp_tools.py]
    end

    subgraph Primary ["Primary: Jira REST API v3"]
        REST["/rest/api/3/issue"]
        AUTH["Basic Auth<br/>(email + API token)"]
        REST --> AUTH
    end

    subgraph Fallback ["Fallback: Atlassian Rovo MCP"]
        MCP["MCP JSON-RPC Server"]
        RPC["tools/call method"]
        MCP --> RPC
    end

    JT -->|1. Try REST| REST
    JT -->|2. Fallback| MCP
```

### 8.2 Available Functions

| Function | Description | Endpoint / Method |
|---|---|---|
| `test_connection()` | Verifies Jira credentials by calling `/rest/api/3/myself` | REST GET |
| `fetch_issue(issue_key)` | Fetches issue details, parses ADF body to plain text | REST GET → MCP fallback |
| `create_issue(project_key, summary, description, issue_type)` | Creates a new issue with ADF-formatted description | REST POST → MCP fallback |
| `_extract_adf_text(adf_node)` | Recursively extracts plain text from Atlassian Document Format nodes | Internal utility |

### 8.3 Configuration

| Environment Variable | Purpose |
|---|---|
| `JIRA_SERVER` | Jira Cloud instance URL (e.g., `https://yourorg.atlassian.net`) |
| `JIRA_EMAIL` | Atlassian account email for Basic Auth |
| `JIRA_API_TOKEN` | Atlassian API token |
| `MCP_SERVER_URL` | MCP server endpoint (default: `https://mcp.atlassian.com/v1/mcp`) |

---

## 9. Document Processing Pipeline

The document processing module (`tools/document_processing.py`) handles multi-format ingestion with intelligent fallback chains.

### 9.1 Supported Formats

```mermaid
flowchart TD
    INPUT[Input Document] --> CHECK{File Type?}

    CHECK -->|PDF| PDF_FLOW
    CHECK -->|DOCX| DOCX[python-docx<br/>paragraph extraction]
    CHECK -->|TXT| TXT[Direct text read<br/>UTF-8]
    CHECK -->|Image| IMG[pytesseract<br/>OCR]

    subgraph PDF_FLOW ["PDF Processing Chain"]
        PYMUPDF[PyMuPDF<br/>Primary] -->|empty?| PDFPLUMBER[pdfplumber<br/>Fallback]
        PDFPLUMBER -->|empty?| OCR_PDF[pytesseract<br/>OCR each page]
    end

    DOCX --> CHUNK
    TXT --> CHUNK
    IMG --> CHUNK
    PDF_FLOW --> CHUNK

    CHUNK[RecursiveCharacterTextSplitter<br/>chunk_size=2000, overlap=300]
```

### 9.2 Text Chunking

```python
# Chunking Configuration
chunk_size = 2000
chunk_overlap = 300
separators = ["\n\n", "\n", ". ", " ", ""]
```

The `chunk_text()` function uses LangChain's `RecursiveCharacterTextSplitter` to produce overlapping chunks suitable for embedding.

### 9.3 Guardrail Functions

| Function | Purpose | Used By |
|---|---|---|
| `has_valid_acceptance_criteria(stories)` | Checks if stories already have Given/When/Then format criteria | `acceptance_criteria_node` — skips LLM call if criteria exist |
| `has_valid_story_format(stories)` | Checks if stories already follow "As a ... I want ..." pattern | `refine_stories_node` — skips LLM call if format is valid |

---

## 10. Frontend-Backend Communication

### 10.1 Request Flow

```mermaid
sequenceDiagram
    participant User
    participant ST as Streamlit :8501
    participant FA as FastAPI :8000
    participant WF as LangGraph Workflow
    participant OL as Ollama :11434

    User->>ST: Upload document / paste text
    ST->>ST: Extract text (document_processing)
    ST->>FA: POST /process {text, source}
    FA->>WF: Invoke compiled workflow
    WF->>OL: Multiple LLM calls (12 agents)
    OL-->>WF: LLM responses
    WF-->>FA: Final DeepSpecState
    FA-->>ST: JSON response
    ST->>ST: Render results (metrics, stories, quality reports)
    ST-->>User: Display analysis dashboard
```

### 10.2 Frontend Tabs

| Tab | Input Method | Processing |
|---|---|---|
| **Paste Text** | Direct text input via `st.text_area` | Sends raw text to `/process` |
| **Upload Document** | File upload (PDF, DOCX, TXT, PNG, JPG) via `st.file_uploader` | Extracts text client-side via `document_processing`, then sends to `/process` |
| **Jira / Confluence** | Issue key input (e.g., `PROJ-123`) | Fetches via `/jira/fetch`, then processes via `/process`; can create stories back via `/jira/create` |

### 10.3 Result Display

The frontend renders results in structured sections:
- **Metadata**: Document type, domain, quality score (color-coded metric), validation status
- **Validation Report**: Ambiguities, conflicts, duplications, testability issues, INVEST compliance matrix
- **User Stories**: Expandable cards with story ID, title, description, acceptance criteria
- **Downloads**: TXT report and JSON export buttons

---

## 11. Validation & Quality Scoring Pipeline

### 11.1 Quality Flow

```mermaid
flowchart TD
    STORIES[Generated User Stories] --> PQ[Parallel Quality Analysis<br/>ThreadPoolExecutor, workers=3]

    PQ --> AMB[Ambiguity Agent]
    PQ --> CON[Conflict Agent]
    PQ --> TEST[Testability Agent]

    AMB --> MERGE[Merge Reports]
    CON --> MERGE
    TEST --> MERGE

    MERGE --> AC[Acceptance Criteria Agent]
    AC --> CRI[Critique Agent<br/>Score: 0–100]

    CRI --> DEC{Score ≥ 80<br/>OR iterations ≥ 3?}
    DEC -->|No| REF[Story Refiner<br/>refine with feedback]
    REF --> CRI
    DEC -->|Yes| VAL[Validation Agent<br/>Final pass/fail]

    VAL --> VDEC{Passed OR<br/>iterations ≥ 3?}
    VDEC -->|Yes| DONE[✓ Complete]
    VDEC -->|No| REF2[Story Refiner]
    REF2 --> VAL
```

### 11.2 Scoring Details

| Metric | Agent | Scale | Threshold |
|---|---|---|---|
| **Quality Score** | Critique Agent | 0–100 (converted from 0.0–1.0) | ≥ 80 to pass critique |
| **Validation** | Validation Agent | Pass / Fail (boolean) | Must pass to complete |
| **Testability** | Testability Agent | Per-story score + issues list | Informational |
| **INVEST Compliance** | Testability Agent | 6 boolean dimensions per story | Informational |

### 11.3 INVEST Compliance Dimensions

Each user story is checked against all six INVEST criteria:

| Dimension | Check |
|---|---|
| **I**ndependent | Story can be developed independently |
| **N**egotiable | Story is open to discussion, not over-specified |
| **V**aluable | Story delivers clear business value |
| **E**stimable | Story is clear enough to estimate effort |
| **S**mall | Story is small enough for one sprint |
| **T**estable | Story has verifiable acceptance criteria |

### 11.4 Refinement Loop

The critique-refine loop is **bounded** to prevent infinite iteration:

- **Maximum iterations**: 3 (tracked via `refinement_count` in state)
- **Early exit**: If `validation_score ≥ 80`, skip further refinement
- **Guardrails**: `has_valid_story_format()` and `has_valid_acceptance_criteria()` skip redundant LLM calls

---

## 12. State Management

The entire workflow operates on a single `DeepSpecState` TypedDict, passed through every node.

### 12.1 State Schema

```python
class DeepSpecState(TypedDict):
    raw_input: str               # Original input text
    extracted_text: str           # Processed/extracted text
    document_type: str            # "BRD" | "Technical Specification" | "User Story"
    domain: str                   # Detected business domain
    features: list                # Extracted features (BRD pipeline)
    capabilities: list            # Extracted capabilities (Tech Spec pipeline)
    user_stories: list            # Generated/refined user stories
    validation_score: int         # Critique score (0–100)
    critique_feedback: str        # Textual feedback from critique
    validation_passed: bool       # Final validation result
    ambiguity_report: list        # Detected ambiguities
    conflict_report: list         # Detected conflicts
    testability_report: list      # Per-story testability analysis
    duplication_report: list      # Detected duplications
    invest_compliance: list       # INVEST compliance per story
    testability_issues: list      # Specific testability issues
    rag_context: str              # Retrieved RAG context (max 2000 chars)
    refinement_count: int         # Iteration counter for critique-refine loop
```

### 12.2 State Flow

```mermaid
flowchart LR
    subgraph "Early Pipeline"
        A[raw_input] --> B[extracted_text]
        B --> C[document_type<br/>domain]
        C --> D[features OR<br/>capabilities]
    end

    subgraph "Generation"
        D --> E[user_stories<br/>rag_context]
    end

    subgraph "Quality"
        E --> F[ambiguity_report<br/>conflict_report<br/>testability_report]
        F --> G[validation_score<br/>critique_feedback<br/>refinement_count]
    end

    subgraph "Final"
        G --> H[validation_passed]
    end
```

---

## 13. Configuration & Environment

### 13.1 Environment Variables

Create a `.env` file in the project root:

```env
# LLM Configuration
OLLAMA_MODEL=llama3:8b

# Jira Integration (optional)
JIRA_SERVER=https://yourorg.atlassian.net
JIRA_EMAIL=your-email@company.com
JIRA_API_TOKEN=your-api-token

# MCP Server (optional, used as Jira fallback)
MCP_SERVER_URL=https://mcp.atlassian.com/v1/mcp
```

### 13.2 Model Configuration

Defined in `config/model_config.py`:

| Setting | Source | Default |
|---|---|---|
| `OLLAMA_MODEL` | `OLLAMA_MODEL` env var | `llama3:8b` |
| `SUPPORTED_MODELS` | Hardcoded list | `llama3:8b`, `qwen2.5:7b`, `mistral:7b`, `llama3.2-vision:11b` |

### 13.3 Application Settings

Defined in `config/settings.py`:

| Setting | Source | Default |
|---|---|---|
| `DEBUG` | Hardcoded | `True` |
| `VECTOR_STORE_PATH` | Computed | `data/vectorstore/` |
| `MCP_SERVER_URL` | Env var | `https://mcp.atlassian.com/v1/mcp` |
| `JIRA_SERVER` | Env var | `""` |
| `JIRA_EMAIL` | Env var | `""` |
| `JIRA_API_TOKEN` | Env var | `""` |

---

## 14. Installation & Setup

### Prerequisites

- **Python** 3.10+
- **Ollama** installed and running ([ollama.com](https://ollama.com))
- **Tesseract OCR** (optional, for image/scanned PDF processing)

### Step-by-Step

```bash
# 1. Clone the repository
git clone <repository-url>
cd DeepSpeci_V2

# 2. Create and activate a virtual environment
python -m venv venv
source venv/bin/activate  # macOS/Linux
# venv\Scripts\activate   # Windows

# 3. Install Python dependencies
pip install -r requirements.txt

# 4. Pull Ollama models
ollama pull llama3:8b
# Optional additional models:
# ollama pull mistral:7b
# ollama pull qwen2.5:7b
# ollama pull llama3.2-vision:11b

# 5. Configure environment
cp .env.example .env
# Edit .env with your settings (see Section 13)

# 6. Start the application

# Terminal 1 — Backend
python -m uvicorn backend.main:app --reload --port 8000

# Terminal 2 — Frontend
streamlit run frontend/streamlit_app.py
```

The application will be available at:
- **Frontend**: http://localhost:8501
- **Backend API**: http://localhost:8000
- **API Docs**: http://localhost:8000/docs (Swagger UI)

### Install Tesseract (optional)

```bash
# macOS
brew install tesseract

# Ubuntu/Debian
sudo apt-get install tesseract-ocr

# Windows — download from https://github.com/UB-Mannheim/tesseract/wiki
```

---

## 15. API Reference

### `GET /health`

Health check endpoint.

**Response:**
```json
{ "status": "ok" }
```

---

### `POST /process`

Process a requirement document through the full AI pipeline.

**Request Body:**
```json
{
  "text": "string — The requirement text to analyze",
  "source": "string — Optional source identifier (default: 'direct_input')"
}
```

**Response:** Full `DeepSpecState` as JSON — includes `document_type`, `domain`, `user_stories`, `validation_score`, `validation_passed`, all quality reports, and more.

**Timeout:** Server keep-alive is set to 600 seconds to accommodate multi-agent processing.

---

### `GET /jira/status`

Test Jira connection credentials.

**Response:**
```json
{
  "connected": true,
  "user": "user@company.com",
  "server": "https://yourorg.atlassian.net"
}
```

---

### `POST /jira/fetch`

Fetch a Jira issue and extract its content.

**Request Body:**
```json
{
  "issue_key": "PROJ-123"
}
```

**Response:**
```json
{
  "key": "PROJ-123",
  "summary": "Issue title",
  "description": "Extracted plain text from ADF body",
  "status": "In Progress",
  "issue_type": "Story"
}
```

---

### `POST /jira/create`

Create a new Jira issue from generated user stories.

**Request Body:**
```json
{
  "project_key": "PROJ",
  "summary": "User story title",
  "description": "Full story description with acceptance criteria",
  "issue_type": "Story"
}
```

**Response:**
```json
{
  "key": "PROJ-456",
  "url": "https://yourorg.atlassian.net/browse/PROJ-456"
}
```

---

## License

*See project license file for details.*
