# Project Implementation Plan: RAG Chatbot Evaluation Framework

**Current Status:** Greenfield (0% implemented — starting from repository initialization)  
**Target Stack:** Python 3.11, FastAPI, SQLAlchemy 2.0 (Async), PostgreSQL, LiteLLM, RAGAS, DeepEval, React.js (JavaScript), Tailwind CSS, Recharts  
**Estimated Timeline:** 10–11 Weeks across 8 Execution Phases

---

## Architectural & Execution Guardrails

Before starting Phase 1, lock in these baseline conventions so every phase integrates cleanly:

1. **API Versioning:** Standardize all REST endpoints under `/api/v1/...` across FastAPI routers and `frontend/.env` (`REACT_APP_API_URL=http://localhost:8000/api/v1`).
2. **Async Event-Loop Safety:** Execute synchronous LiteLLM / RAGAS / DeepEval SDK calls inside `asyncio.to_thread(...)` within `EvaluationEngine` so long-running evaluations never block FastAPI status polling.
3. **Credential Hygiene:** Encrypt all cloud API keys at rest via Fernet (`ENCRYPTION_KEY`), mask keys (`****1234`) in every API response, and filter `api_key` / `sk-` patterns out of application logs.
4. **Fault Isolation:** Persist results per record/metric as they complete so partial results survive single-record failures, rate limits, or user-initiated cancellations.

---

## Phase-by-Phase Build Plan

### Phase 1: Project Scaffolding, Database & App Shells (Week 1)
**Goal:** Stand up a running backend, local PostgreSQL database with all 7 tables, and a routed frontend shell.

* **Step 1.1 — Repository & Environment Setup**
  * Initialize `backend/` (Python 3.11 `venv`, `requirements.txt`, `.env.example`, `.env`, `.gitignore`) and `frontend/` (Create React App in JavaScript, `react-router-dom`, `axios`, `recharts`, `@headlessui/react`, Tailwind CSS, `.env`).
  * Create the full package tree under `backend/app/` (`api/v1/`, `schemas/`, `services/`, `repositories/`, `models/`, `evaluation/frameworks/`, `evaluation/metrics/`, `llm/`, `parsers/`, `utils/`, `database/migrations/`).
* **Step 1.2 — Core Configuration & Database Layer**
  * Implement `app/config.py` (`pydantic-settings`), `app/utils/exceptions.py` (custom exception hierarchy), `app/utils/logger.py` (secret-redacting logger), and `app/database/session.py` (async SQLAlchemy engine + connection pool).
  * Create local PostgreSQL database `rag_evaluation_dev` and define all 7 ORM models: `datasets`, `dataset_records`, `field_mappings`, `llm_configs`, `evaluation_runs`, `run_metrics`, and `evaluation_results`.
  * Configure async Alembic, generate the initial migration, and apply `alembic upgrade head`.
* **Step 1.3 — Backend & Frontend Skeletons**
  * Build `app/main.py` with CORS, global `RAGEvaluationError` exception handlers, `GET /health`, and stub routers for `datasets`, `llm`, `metrics`, `evaluations`, and `exports`.
  * Build `frontend/src/context/AppContext.js`, shared UI primitives (`Button`, `Input`, `Select`, `Card`, `Alert`, `Loader`, `Modal`, `Table`), top navigation bar, and stub pages for all 8 routes (`/`, `/upload`, `/mapping/:datasetId`, `/llm-config`, `/metrics`, `/evaluation/:evaluationId`, `/results/:evaluationId`, `/history`).

**Exit Criteria:** `/health` returns `200 OK`, Swagger UI loads at `/docs`, all 7 PostgreSQL tables exist, and all 8 React routes render cleanly.

---

### Phase 2: Dataset Ingestion, Field Mapping & Validation (Week 2)
**Goal:** Enable users to upload JSON/CSV/Excel datasets, auto-detect or manually map columns, and validate records.

* **Step 2.1 — Multi-Format Parsers**
  * Implement `BaseParser` and concrete parsers (`JSONParser`, `CSVParser`, `ExcelParser` reading worksheet 1) behind `ParserFactory`.
  * Enforce upload constraints: supported extensions (`.json`, `.csv`, `.xlsx`), magic-byte verification, max size `50 MB`, and `1–10,000` records.
* **Step 2.2 — Dataset & Field Mapping Backend**
  * Implement `DatasetRepository`, `DatasetService` (`upload`, `get_preview`, `validate_mapping`), `FieldMappingRepository`, and `FieldMappingService` (`suggest_mappings` with exact/partial matching, `save_mapping`, `load_mapping`).
  * Expose endpoints:
    * `POST /api/v1/datasets/upload`
    * `GET /api/v1/datasets/{id}/preview`
    * `POST /api/v1/datasets/{id}/mapping` & `GET /api/v1/datasets/{id}/mappings`
    * `POST /api/v1/datasets/{id}/validate`
* **Step 2.3 — Upload & Mapping UI**
  * Build `FileUploader` (drag-and-drop with client-side format/size checks), `DatasetPreview` (first 10 rows), and `DatasetUpload.js`.
  * Build `ColumnMapper` (prevents duplicate column assignment, highlights required `Query` and `Response` fields, supports optional context delimiter and reusable mapping names) and `FieldMapping.js` with live mapped preview.

**Exit Criteria:** Users can upload `.json`, `.csv`, and `.xlsx` files, inspect previews, accept or override auto-suggested mappings, save mappings, and catch missing/invalid required fields before proceeding.

---

### Phase 3: LiteLLM Gateway & Provider Configuration (Week 3)
**Goal:** Provide a unified, secure interface for configuring and testing Judge and Embedding models across cloud providers and Ollama.

* **Step 3.1 — Security & LiteLLM Wrapper**
  * Implement `EncryptionService` (Fernet `encrypt`, `decrypt`, `mask_api_key`).
  * Implement `LiteLLMWrapper` (`complete`, `embed`, `test_connection` with a strict 10-second timeout and provider-specific model formatting such as `ollama/<model>`) and `TokenTracker` (prompt/completion/total token accumulation + configurable provider cost estimation).
* **Step 3.2 — LLM Configuration Backend**
  * Implement `LLMConfigRepository`, `LLMService`, and endpoints:
    * `POST /api/v1/llm/configure`
    * `GET /api/v1/llm/configs`
    * `PUT /api/v1/llm/configs/{id}`
    * `POST /api/v1/llm/test`
* **Step 3.3 — LLM Configuration UI**
  * Build `LLMConfiguration.js` supporting OpenAI, Google Gemini, Anthropic, Groq, Ollama (Base URL instead of API key), and custom LiteLLM providers, separate Judge vs. Embedding model forms, saved-config loader, and inline connection test feedback.

**Exit Criteria:** Cloud and local Ollama models can be saved with encrypted keys, listed with masked keys, and connection-tested within 10 seconds with actionable error messages.

---

### Phase 4: Metric Catalogue & Compatibility Validation (Week 4)
**Goal:** Expose all RAGAS and DeepEval metrics with metadata and validate dataset/model compatibility prior to execution.

* **Step 4.1 — Metric Definitions**
  * Define `MetricDefinition` registries for all 8 RAGAS metrics (`faithfulness`, `answer_relevancy`, `context_precision`, `context_recall`, `context_relevancy`, `context_entity_recall`, `answer_correctness`, `answer_similarity`) and all 9 DeepEval metrics (`answer_relevancy`, `faithfulness`, `contextual_relevancy`, `contextual_precision`, `contextual_recall`, `hallucination`, `g_eval`, `bias`, `toxicity`).
* **Step 4.2 — Metric API & Selection UI**
  * Implement `MetricService` (`list_metrics`, `validate_compatibility`) and endpoints `GET /api/v1/metrics` and `POST /api/v1/metrics/validate`.
  * Build `MetricCard`, `MetricCatalogue`, and `MetricSelection.js` allowing mixed RAGAS + DeepEval selection, DeepEval threshold sliders (`0.0–1.0`), `GEval` custom criteria input, and live compatibility badges.

**Exit Criteria:** Selecting metrics dynamically validates required mapped columns (`retrieval_context`, `expected_answer`) and required Embedding/Judge models, blocking invalid runs with clear reasons.

---

### Phase 5: Core Evaluation Engine & Framework Adapters (Weeks 5–6)
**Goal:** Build the asynchronous evaluation engine supporting dataset normalization, RAGAS batch execution, DeepEval record-level execution, retries, progress tracking, and cancellation.

* **Step 5.1 — Dataset Normalizer**
  * Implement `DatasetNormalizer` to map custom columns to `NormalizedRecord` (`query`, `response`, `retrieval_context`, `expected_answer`), normalizing JSON arrays, delimited strings, and plain strings into `List[str]`, and skipping malformed rows with warnings.
* **Step 5.2 — Framework Adapters**
  * Define `IEvaluationFramework` base interface.
  * Implement `RAGASAdapter` (`LiteLLMLangChainLLM` + `LiteLLMLangChainEmbeddings` bridges, HuggingFace `Dataset` conversion, batch evaluation).
  * Implement `DeepEvalAdapter` (`DeepEvalLLMWrapper` bridge, metric factory with thresholds/criteria, `LLMTestCase` execution returning score + explanation).
* **Step 5.3 — Engine, Progress Tracker & Endpoints**
  * Implement `ProgressTracker`, `EvaluationRepository`, `ResultRepository`, and `EvaluationEngine` featuring:
    * Optional random dataset sampling (`sample_size`).
    * `tenacity` exponential-backoff retries (3 attempts) for transient rate limits/timeouts, immediate fail on auth errors.
    * Per-record/per-metric `try/except` isolation storing `status="failed"` + error details without aborting remaining records.
    * Cooperative cancellation flag checked between records, preserving partial results.
  * Implement `EvaluationService` (using FastAPI `BackgroundTasks`) and endpoints:
    * `POST /api/v1/evaluations` (`202 Accepted`)
    * `GET /api/v1/evaluations/{id}/status`
    * `GET /api/v1/evaluations/{id}/results`
    * `DELETE /api/v1/evaluations/{id}/cancel`
    * `GET /api/v1/evaluations` & `DELETE /api/v1/evaluations/{id}`

**Exit Criteria:** Submitting an evaluation immediately returns `202 Accepted`, runs asynchronously in the background, updates progress every $\le 5$ seconds, survives individual record errors, and supports clean cancellation.

---

### Phase 6: Progress Monitoring, Results Dashboard & Export (Weeks 7–8)
**Goal:** Deliver real-time progress tracking, interactive result visualizations, record-level inspection, and CSV/Excel exports.

* **Step 6.1 — Export Service & Endpoint**
  * Implement `ExportService` (`export_csv` via Pandas; `export_excel` via OpenPyXL with `"Summary"` and `"Results"` worksheets) and `GET /api/v1/evaluations/{id}/export?format=csv|xlsx`.
* **Step 6.2 — Progress & Results UI**
  * Build `usePolling` hook (5-second interval, auto-stops on `completed` / `failed` / `cancelled`) and `EvaluationProgress.js` (`ProgressBar`, `StatusIndicator`, token/cost counters, Cancel and View Results actions).
  * Build `Results.js` with `SummaryStats`, `MetricChart` (Recharts bar/line/radar views, RAGAS vs. DeepEval filtering), `RecordTable` (search, metric filter, score sorting, color-coded badges, expandable text/explanation modals), sample-run banner, collapsible **Failed Records** section, and CSV/Excel download buttons.

**Exit Criteria:** Users can monitor active runs live, inspect aggregate and per-record scores/explanations, troubleshoot failed records, and export 1,000-record runs to CSV/XLSX in under 30 seconds.

---

### Phase 7: Evaluation History & Run Comparison (Week 9)
**Goal:** Enable historical tracking across runs and side-by-side regression/improvement comparison.

* **Step 7.1 — Dashboard & History Views**
  * Implement `Dashboard.js` (recent runs overview, completion banner, quick launch to `/upload`) and `EvaluationHistory.js` (paginated table, delete with confirmation modal, two-run selection checkboxes).
* **Step 7.2 — Side-by-Side Comparison View**
  * Build `ComparisonView.js` calculating absolute delta ($\Delta$) and percentage change across two selected runs, color-coding improvements/regressions, handling mismatched metric sets (`N/A`), and rendering grouped Recharts comparison bars.

**Exit Criteria:** Users can browse, delete, and compare any two historical evaluation runs side-by-side.

---

### Phase 8: Automated Testing, Security Hardening & Release Readiness (Weeks 10–11)
**Goal:** Achieve $\ge 80\%$ test coverage, verify security invariants, and validate full end-to-end workflows.

* **Step 8.1 — Test Suite (Unit, Integration & Frontend)**
  * **Unit tests (pytest):** Parsers, `DatasetNormalizer`, `FieldMappingService`, `EncryptionService` + log filter, `RAGASAdapter`, `DeepEvalAdapter`, `ExportService`.
  * **Integration tests (pytest + transactional test DB + `httpx` mock):** End-to-end API flow (upload $\rightarrow$ map $\rightarrow$ LLM config $\rightarrow$ evaluate $\rightarrow$ poll $\rightarrow$ results $\rightarrow$ export), auth/timeout failure handling, and cancellation.
  * **Frontend tests (Jest + React Testing Library):** `FileUploader`, `ColumnMapper`, `EvaluationProgress`, and `Results`.
  * Enforce `pytest --cov=app --cov-fail-under=80`.
* **Step 8.2 — Security, Performance & Smoke Validation**
  * Audit all LLM endpoints to verify plaintext `api_key` is never returned; enforce 50 MB request size limit middleware; verify SQLAlchemy connection pool settings and list pagination limits.
  * Write root `README.md` with setup, migration, and test instructions.
  * Run full manual smoke tests against both a cloud LLM provider and local Ollama (`http://localhost:11434`).

**Exit Criteria:** $\ge 80\%$ backend coverage passes in CI, zero plaintext key leaks, and both cloud and local Ollama end-to-end runs succeed.

---

## Dependency & Parallelization Summary

```mermaid
graph LR
    P1[Phase 1: Setup & DB] --> P2[Phase 2: Datasets & Mapping]
    P1 --> P3[Phase 3: LiteLLM & Config]
    P1 --> P4[Phase 4: Metric Catalogue]
    P2 --> P5[Phase 5: Evaluation Engine]
    P3 --> P5
    P4 --> P5
    P5 --> P6[Phase 6: Results & Export]
    P6 --> P7[Phase 7: History & Compare]
    P7 --> P8[Phase 8: Tests & Hardening]
```

* **Parallelizable Work:** Once Phase 1 finishes, **Phase 2 (Dataset Pipeline)**, **Phase 3 (LiteLLM Integration)**, and **Phase 4 (Metric Catalogue)** have no mutual dependencies and can be built concurrently.
* **Critical Path:** $\text{Phase 1} \rightarrow \text{Phase 2} \rightarrow \text{Phase 5} \rightarrow \text{Phase 6} \rightarrow \text{Phase 8}$.