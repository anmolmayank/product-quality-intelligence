
# Product Quality Intelligence (PQI)

**From defect discovery to evidence-based root cause analysis and prevention.**

Product Quality Intelligence (PQI) is a locally hosted, AI-powered quality intelligence platform designed to help organizations transform product defects, warranty claims, and customer support tickets into actionable quality insights.

The platform focuses on identifying recurring issues, discovering relationships between quality incidents, prioritizing risks, conducting evidence-based root cause analysis, and managing corrective and preventive actions.

## Project Overview

PQI aims to provide a unified quality intelligence workflow covering:

- Multi-source quality data ingestion.
- Semantic similarity detection and defect clustering.
- Explainable quality-risk prioritization.
- Evidence-based Five-Why root cause analysis.
- Corrective and Preventive Action (CAPA) management.
- Quality analytics and interactive dashboards.

The initial implementation follows a local-first architecture, using locally hosted AI models and lightweight infrastructure.

## Core Capabilities

### 1. Multi-Source Data Ingestion

Ingest quality-related information from multiple CSV files, including:

- Product defect reports.
- Warranty claims.
- Customer support tickets.

Key considerations:

- Support up to five CSV files per upload batch.
- Validate each file independently.
- Support partial batch failures.
- Preserve original source records and metadata.
- Identify duplicate submissions without double-counting independent occurrences.
- Track upload batches, source files, and ingestion jobs separately.

### 2. Semantic Similarity and Defect Clustering

Identify recurring and potentially related quality issues using:

- Sentence Transformer embeddings.
- FAISS-based similarity retrieval.
- Machine-learning-based clustering.

The objective is to identify patterns that may not be apparent through traditional keyword-based searches.

### 3. Quality Risk Prioritization

Prioritize quality issues using explainable criteria such as:

- Defect frequency.
- Severity.
- Customer impact.
- Business impact.

Safety-critical issues require appropriate escalation and must not rely solely on AI-generated assessments.

### 4. Evidence-Based Five-Why Analysis

Provide structured root cause analysis using the Five-Why methodology.

The analysis should distinguish:

- Observed facts.
- Evidence-supported conclusions.
- Inferences.
- Unverified hypotheses.

Each conclusion should reference supporting source records.

The platform should support multiple causal paths, conflicting evidence, alternative hypotheses, and human review.

If available evidence does not support five levels of analysis, the system should explicitly identify insufficient evidence rather than inventing explanations.

### 5. Corrective and Preventive Action Management

Manage corrective and preventive actions with:

- Action ownership.
- Target dates.
- Measurable success criteria.
- Implementation status.
- Verification evidence.
- Recurrence monitoring.

### 6. Quality Intelligence Dashboard

Provide an interactive dashboard with:

- Quality issue summaries.
- Defect trends.
- Recurring issue analysis.
- Risk prioritization.
- Pareto analytics.
- Root cause analysis insights.
- CAPA tracking.

## Backend API

The versioned API currently provides:

- `POST /api/v1/ingestion/batches`, batch status lookup, and per-file retries.
- Local embedding generation, similarity search, and rebuildable defect clusters.
- Deterministic risk assessments with explicit safety escalation.
- Evidence-cited Five-Why generation through local Ollama, insufficient-evidence
  handling, and human review.
- CAPA actions with status history and verification-evidence requirements.
- Paginated source-record retrieval and summary, trend, Pareto, and CAPA analytics.

SQLite remains the source of truth; uploaded files stay under the configured local
upload directory. Application startup does not create or migrate database tables.
Apply schema changes through Alembic.

Semantic inference is lazy and local-only. Sentence Transformers and the configured
embedding model must be installed/cached locally before generating embeddings. FAISS
is used when available; otherwise similarity search explicitly reports its exact
cosine fallback. Clustering currently uses a deterministic cosine-distance DBSCAN
implementation. Missing embedding dependencies produce an explicit unavailable
response rather than silent substitute embeddings. No dependencies were installed
for this implementation.

## Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React 19, TypeScript, Vite |
| UI | Ant Design |
| Charts | Recharts |
| Data Fetching | TanStack Query |
| HTTP Client | Axios |
| Backend | Python, FastAPI |
| Validation | Pydantic |
| ORM | SQLAlchemy |
| Database | SQLite |
| Migrations | Alembic |
| Embeddings | Sentence Transformers |
| Similarity Search | FAISS CPU |
| Clustering | scikit-learn |
| Data Processing | Pandas, NumPy |
| Local LLM | Ollama |
| Initial LLM Model | qwen3:1.7b |
| Testing | Pytest, Vitest, React Testing Library |
| Code Quality | Ruff, ESLint, Prettier |

## Architecture

```text
                    Product Quality Intelligence
                               |
              +----------------+----------------+
              |                                 |
         React Frontend                    FastAPI Backend
              |                                 |
              |                      +----------+----------+
              |                      |          |          |
              |                   Ingestion  Analytics   AI/RCA
              |                      |          |          |
              |                      +----------+----------+
              |                                 |
              |                         Local Data Layer
              |                                 |
              |                     +-----------+-----------+
              |                     |           |           |
              |                   SQLite      FAISS     File Storage
              |                                 |
              |                         Local AI Services
              |                                 |
              |                    Sentence Transformers
              |                              Ollama
              |
        Quality Dashboard
```

## Development Principles

- Local-first architecture.
- No dependency on paid AI APIs or cloud inference services.
- Evidence-driven AI-generated conclusions.
- Explainable and deterministic risk prioritization.
- Reproducible and auditable AI analysis.
- Lightweight infrastructure.
- Automated testing and code quality checks.
- Incremental development with measurable performance.

## Performance Objective

The initial performance target is to process 1,000 quality records in under two minutes.

Performance will be evaluated across individual processing stages, including:

- Data ingestion and normalization.
- Embedding generation.
- Similarity retrieval.
- Clustering.
- AI-assisted analysis.

This is a development target and will be validated through benchmarking.

## Project Status

Backend API foundations and the ingestion-to-quality-analysis workflows are
implemented and covered by automated backend tests. The React dashboard remains
unimplemented. The 1,000-record/two-minute objective has not yet been claimed:
measurements must include locally installed embedding dependencies and report each
processing stage independently.

## License

**Proprietary — All Rights Reserved**

Product Quality Intelligence (PQI) is publicly available for viewing and reference purposes only.

The source code and associated materials are proprietary. You may not copy, reproduce, modify, distribute, sublicense, publish, or use this project commercially without prior written permission from the copyright holder.

Public availability of this repository does not grant any open-source license or rights to reuse, redistribute, or create derivative works.

See the [LICENSE](LICENSE) file for details.

---

**Product Quality Intelligence (PQI)**  
Copyright © 2026 Anmol Mayank. All rights reserved.
