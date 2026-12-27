
# Product Quality Intelligence (PQI)

## 1. Project Objective

Build a local-first AI-powered Product Quality Intelligence platform.

The platform processes:
- Product defect reports
- Warranty claims
- Customer support tickets

It identifies recurring defects, detects similar issues, prioritizes quality risks, performs evidence-based root cause analysis and recommends corrective and preventive actions.

## 2. Development Constraints

- Target environment: Apple Silicon MacBook Air, 16 GB RAM.
- Use free and locally executable tools.
- No paid APIs or cloud AI services.
- No Docker, Kubernetes, Redis, Celery or microservices.
- Avoid unnecessary dependencies.
- Keep architecture modular but simple.
- Never install dependencies without explaining why and obtaining approval.

## 3. Technology Stack

### Frontend
- React 19
- TypeScript
- Vite
- Ant Design
- Recharts
- TanStack Query
- Axios
- React Router

### Backend
- Python 3.11+
- FastAPI
- Pydantic
- SQLAlchemy
- Alembic
- SQLite

### AI and Data
- Ollama
- Existing model: qwen3:1.7b
- Sentence Transformers
- FAISS CPU
- NumPy
- Pandas
- scikit-learn

## 4. Product Domain Rules

### Defect ingestion
- Preserve original source records.
- Maintain source identifiers and source types.
- Normalize records without losing original values.
- Distinguish duplicate submissions from independent defect occurrences.
- Validate incoming data.

### Semantic analysis
- Use local sentence embeddings.
- Use FAISS for similarity retrieval.
- Use clustering algorithms for grouping.
- Keep similarity scores and cluster confidence distinct.
- Support records that do not belong to any cluster.

### Prioritization
- Consider frequency, severity, customer impact and business impact.
- Keep priority scoring deterministic and explainable.
- Never allow an LLM to independently determine criticality.
- Escalate safety-critical defects.

### Root cause analysis
- Retrieve evidence before generating conclusions.
- Use evidence-backed 5-Why analysis.
- Reference supporting record identifiers.
- Separate observed facts from hypotheses.
- Return insufficient evidence when necessary.
- Never fabricate root causes.

### Corrective and preventive actions
- Distinguish corrective actions from preventive actions.
- Include owner, timeline and measurable success criteria.
- Track action status.
- Require verification evidence before declaring effectiveness.

## 5. Performance Requirements

- Target: process 1,000 records in under 2 minutes.
- Measure ingestion, normalization, embedding, clustering and LLM stages separately.
- Benchmark before claiming performance compliance.
- Avoid unnecessary LLM calls per record.

## 6. Engineering Standards

- Use TypeScript strict mode.
- Use Python type hints.
- Keep API routes thin.
- Separate business logic and database access.
- Validate API inputs and outputs.
- Write focused automated tests.
- Handle errors explicitly.
- Never commit secrets or uploaded customer data.

## 7. AI Coding Workflow

For every requested task:

1. Inspect relevant existing files.
2. Explain the proposed approach briefly.
3. Identify files to create or modify.
4. Implement only the requested scope.
5. Run relevant tests and checks.
6. Report actual results and changed files.

Do not refactor unrelated modules.
Do not invent existing implementations.
Do not proceed to another feature without approval.

## 8. Token Efficiency

- Read only relevant files.
- Avoid scanning the entire repository.
- Prefer targeted code changes.
- Avoid repeating project context.
- Do not regenerate correct files.
- Use terminal tools for deterministic operations.
- Keep explanations concise but technically meaningful.

## 9. AI Inference

- All application inference must use local Ollama.
- Keep model configuration in environment variables.
- Validate structured AI outputs.
- Never treat self-reported LLM confidence as calibrated confidence.
- Keep embeddings separate from LLM generation.
- Mock Ollama in unit tests.


### Mandatory 5-Why Methodology

5-Why analysis is a first-class product capability.

The analysis must contain:

1. Problem statement.
2. Why 1: Immediate cause.
3. Why 2: Contributing cause.
4. Why 3: Process cause.
5. Why 4: Systemic cause.
6. Why 5: Underlying root cause.
7. Evidence references for every supported conclusion.
8. Final root cause assessment.
9. Corrective and preventive actions.

Rules:

- Each Why must logically follow from the previous answer.
- Every conclusion must reference supporting source records.
- Distinguish observed facts, inferences and hypotheses.
- Do not force five answers when evidence is insufficient.
- Support multiple contributing causes and alternative hypotheses.
- Identify missing, conflicting or insufficient evidence.
- Allow human review and modification.
- Never present an unverified hypothesis as an established root cause.
- Generate corrective and preventive actions from validated causes.

A completed 5-Why analysis must be traceable,
reviewable and reproducible.


## Multi-file Upload Requirements

- Support multiple files in a single upload batch.
- Maximum allowed files per batch: 5.
- Initially support CSV files only.
- Validate file count, file extension, MIME type and file content.
- Validate each file independently.
- Report validation errors with the corresponding filename.
- Preserve the original filename and source metadata.
- Track individual file processing status.
- Track overall batch processing status.
- Support partial batch failure.
- Never silently discard invalid files.
- Enforce the five-file limit on the backend, not only in the UI.
- Prevent unsafe file paths and arbitrary file execution.
- Store uploaded files locally.
