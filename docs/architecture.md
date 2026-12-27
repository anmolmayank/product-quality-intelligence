
# Product Quality Intelligence — Architecture

## 1. Architecture Overview

PQI is a local-first modular application.

The frontend communicates with a FastAPI backend.
The backend handles ingestion, persistence, semantic analysis, clustering, prioritization and AI-assisted root cause analysis.

## 2. Technology Components

| Layer | Technology | Responsibility |
|---|---|---|
| Frontend | React + TypeScript | User interface |
| UI | Ant Design | Enterprise components |
| Charts | Recharts | Quality analytics |
| API | FastAPI | HTTP endpoints |
| Validation | Pydantic | Input and output validation |
| Persistence | SQLAlchemy + SQLite | Structured data |
| Embeddings | Sentence Transformers | Semantic representation |
| Vector retrieval | FAISS | Similarity search |
| Clustering | Deterministic cosine DBSCAN | Defect grouping with noise records |
| LLM | Ollama | Root cause reasoning |
| Testing | Pytest + Vitest | Automated verification |

## 3. Processing Pipeline

1. Import source files.
2. Validate and normalize records.
3. Detect duplicate submissions.
4. Generate local sentence embeddings in batches.
5. Retrieve similar records with FAISS when installed, otherwise exact cosine search.
6. Cluster related defects and retain unclustered noise records.
7. Calculate deterministic priority scores.
8. Retrieve supporting evidence.
9. Generate structured 5-Why analysis.
10. Generate corrective and preventive actions.
11. Track action implementation and effectiveness.

## 4. Data Ownership

SQLite is the source of truth.

Embeddings and cluster assignments are persisted, while the model-specific FAISS index
and its record-ID sidecar are rebuildable artifacts under the configured local index
directory. Index metadata is checked against persisted record IDs before loading. FAISS
index operations run in a short-lived worker process so its bundled OpenMP runtime
does not conflict with PyTorch's runtime in the API process.
Similarity scores and cluster-density confidence are separate values; cluster
confidence is not calibrated probability.

Original defect descriptions and source identifiers must remain available throughout processing.

## 5. Performance

The target is 1,000 records processed within 2 minutes.

Processing stages must be measured independently.
LLM inference time must be reported separately from embeddings and clustering.
Ingestion logs file-validation, normalization, and record-processing durations.
Embedding and clustering responses include elapsed times, and local Ollama generation
logs its duration without logging record content. The target is not considered met
until an end-to-end benchmark uses the actual local embedding model and reports each
stage separately.

Sentence Transformers, its local model, and FAISS are local runtime components.
Missing packages or model weights are reported explicitly; embeddings are never
fabricated or replaced by an LLM.

## 6. Architecture Principles

- Local-first execution.
- No paid external APIs.
- Modular monolith.
- Explicit data lineage.
- Evidence-based AI.
- Deterministic prioritization.
- Rebuildable indexes.
- Testable business logic.

## 5. 5-Why Root Cause Analysis

PQI provides evidence-backed 5-Why analysis.

Each analysis contains:
- Problem statement
- Five Why levels
- Supporting evidence references
- Facts, inferences and hypotheses
- Confidence and validation status
- Final root cause assessment
- Corrective and preventive actions

The system must support insufficient evidence,
multiple contributing causes and human review.

It must never fabricate missing causal explanations.

## Multi-file Ingestion

PQI supports up to five files per upload batch.

Initial supported format: CSV.

Each batch contains:
- Batch identifier
- Source files
- Individual file validation results
- Individual processing statuses
- Overall batch status

Each source file retains its original filename and source metadata.

Partial batch failures must be supported.
A failed file must not silently invalidate successfully processed files.

The backend enforces the five-file limit.
