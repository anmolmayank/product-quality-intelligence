# Product Quality Intelligence (PQI) --- Local Usage Guide

This guide covers local setup, startup, CSV ingestion, semantic
analysis, clustering, risk assessment, root-cause review, CAPA, and
dashboard use.

> PQI is a local-first development application. Use synthetic or
> approved test data. The commands below assume macOS and the repository
> layout used by this project.

## 1. Prerequisites

-   macOS (Apple Silicon or Intel)
-   Python 3.11+
-   Node.js and npm
-   Git
-   Ollama installed locally
-   Repository cloned at
    `~/Desktop/Development/Fullstack/product-quality-intelligence`

Check tools:

``` bash
python3 --version
node --version
npm --version
git --version
ollama --version
```

## 2. First-time setup

### 2.1 Open the repository

``` bash
cd ~/Desktop/Development/Fullstack/product-quality-intelligence
```

### 2.2 Backend environment

If the project virtual environment already exists:

``` bash
cd backend
source .venv/bin/activate
```

If it does not exist, create it and install the declared backend
requirements:

``` bash
cd ~/Desktop/Development/Fullstack/product-quality-intelligence/backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 2.3 Database and migrations

PQI uses SQLite. The configured default database path is at the
repository root:

``` text
product-quality-intelligence/data/pqi.db
```

From the `backend` directory with `.venv` activated:

``` bash
alembic current
```

Apply pending migrations when setting up a fresh checkout or after
pulling schema changes:

``` bash
alembic upgrade head
```

Check the current migration again:

``` bash
alembic current
```

Do not delete `data/pqi.db` to resolve migration or application errors;
it contains local application data.

### 2.4 Local Ollama model

Start the Ollama service if it is not already running:

``` bash
ollama serve
```

Run this in a separate terminal if the service is not already managed by
the Ollama desktop application.

Check available models:

``` bash
ollama list
```

The configured root-cause model is `qwen3:1.7b`. If it is not listed,
download it:

``` bash
ollama pull qwen3:1.7b
```

Check the local Ollama API:

``` bash
curl -s http://127.0.0.1:11434/api/tags
```

### 2.5 Sentence Transformers embedding model

PQI uses `all-MiniLM-L6-v2` for embeddings. The application loads this
model with local-only mode, so model files must already be cached before
generating embeddings.

With the backend virtual environment activated, verify the model:

``` bash
python -c "from sentence_transformers import SentenceTransformer; m = SentenceTransformer('all-MiniLM-L6-v2', local_files_only=True); print('Model loaded'); print('Dimension:', m.get_embedding_dimension())"
```

Expected embedding dimension: `384`.

If the model is not cached, download/cache it once while internet access
is available:

``` bash
python -c "from sentence_transformers import SentenceTransformer; m = SentenceTransformer('all-MiniLM-L6-v2'); print('Model cached; dimension:', m.get_embedding_dimension())"
```

After caching, PQI can load it locally. This is a model-file download
only; embedding inference remains local.

## 3. Start PQI

Run the backend and frontend in separate terminal windows. Ollama must
also be running for root-cause analysis.

### Terminal 1 --- Backend

``` bash
cd ~/Desktop/Development/Fullstack/product-quality-intelligence/backend
source .venv/bin/activate
uvicorn app.main:app --reload
```

Backend URLs:

-   Health: http://127.0.0.1:8000/api/v1/health
-   Swagger API docs: http://127.0.0.1:8000/docs
-   OpenAPI schema: http://127.0.0.1:8000/openapi.json

Expected health response:

``` json
{
  "name": "Product Quality Intelligence API",
  "status": "healthy",
  "version": "1.0.0"
}
```

### Terminal 2 --- Frontend

``` bash
cd ~/Desktop/Development/Fullstack/product-quality-intelligence/frontend
npm install
cp .env.example .env
npm run dev
```

If `.env` already exists, do not overwrite it with the copy command.
Check that `VITE_API_BASE_URL` points to:

``` text
http://127.0.0.1:8000/api/v1
```

Open the Vite URL shown in the terminal. The usual local URL is:

http://localhost:5173

For later startups, dependencies are already installed, so the frontend
command is simply:

``` bash
npm run dev
```

### Terminal 3 --- Ollama (only if not already running)

``` bash
ollama serve
```

## 4. Recommended application workflow

Use this order for a complete quality investigation:

1.  Ingest CSV files.
2.  Review ingestion batches and source records.
3.  Generate embeddings.
4.  Search for similar records.
5.  Rebuild defect clusters.
6.  Assess record or cluster risk.
7.  Generate an evidence-based root-cause analysis.
8.  Review and approve or reject the analysis.
9.  Create and manage CAPA actions from eligible approved analyses.
10. Review dashboard, Pareto, severity, trends, and CAPA analytics.

## 5. CSV ingestion

PQI accepts up to five CSV files per batch. Each file needs these
required columns:

``` csv
external_record_id,description
DEF-1001,Product shuts down unexpectedly after normal operation.
DEF-1002,Device powers off intermittently during extended use.
```

Use one source type for each uploaded file:

-   `defect_report`
-   `warranty_claim`
-   `support_ticket`

### Upload through the UI

1.  Open the Ingestion page.
2.  Select up to five CSV files.
3.  Assign the correct source type to each file.
4.  Submit the batch.
5.  Review batch status, file status, valid records, rejected records,
    and validation errors.

### Upload through the API

Example for one defect-report CSV:

``` bash
curl -X POST "http://127.0.0.1:8000/api/v1/ingestion/batches" \
  -H "accept: application/json" \
  -F "files=@defect-reports.csv;type=text/csv" \
  -F "source_type=defect_report"
```

For multiple files, add one `-F "files=@..."` and one matching
`-F "source_type=..."` for each file.

List recent batches:

``` bash
curl -s "http://127.0.0.1:8000/api/v1/ingestion/batches?offset=0&limit=20"
```

Retrieve one batch using the returned `batch_reference`:

``` bash
curl -s "http://127.0.0.1:8000/api/v1/ingestion/batches/<BATCH_REFERENCE>"
```

List records:

``` bash
curl -s "http://127.0.0.1:8000/api/v1/records?offset=0&limit=50"
```

## 6. Semantic analysis and clustering

### Generate embeddings

In Swagger, use `POST /api/v1/semantic/embeddings`.

To embed selected records, supply their actual database IDs:

``` json
{
  "record_ids": [1, 2, 3, 4, 5]
}
```

Omit `record_ids` only when you intentionally want the API to process
all eligible independent records.

### Search similar records

Use `GET /api/v1/semantic/similar/{source_record_id}`. For example:

``` text
GET /api/v1/semantic/similar/1?top_k=10
```

The API applies the configured similarity threshold. An empty result
means no returned candidate met that threshold; it does not by itself
prove embedding generation failed.

### Rebuild clusters

Use `POST /api/v1/clusters/rebuild`.

The current configuration defaults are:

-   `epsilon`: `0.25`
-   `min_samples`: `2`

Example controlled experiment:

``` text
POST /api/v1/clusters/rebuild?epsilon=0.30&min_samples=2
```

Changing epsilon affects cluster membership. Treat non-default values as
experiments until evaluated against representative data.

List active clusters:

``` text
GET /api/v1/clusters
```

Retrieve a cluster:

``` text
GET /api/v1/clusters/{cluster_id}
```

## 7. Risk assessment

Assess a cluster:

``` text
POST /api/v1/risks/clusters/{cluster_id}/assess
```

Assess an individual record:

``` text
POST /api/v1/risks/records/{source_record_id}/assess
```

Review the returned score, category, frequency, severity, customer
impact, business impact, safety escalation, rule version, and
explanation.

Do not treat default or unknown severity and impact values as a
meaningful real-world risk assessment. Populate or validate source data
before interpreting risk results operationally.

## 8. Root-cause analysis and human review

Ensure Ollama is running and `qwen3:1.7b` is available before using
root-cause analysis.

Create an analysis using:

``` text
POST /api/v1/root-cause/analyze
```

Example cluster-based request:

``` json
{
  "problem_statement": "Multiple reports indicate unexpected product shutdown during normal operation.",
  "cluster_id": 1,
  "source_record_id": null
}
```

Inspect the generated analysis and verify:

-   Evidence record IDs belong to the selected evidence.
-   Each Why step cites supporting records.
-   Facts, inferences, and hypotheses are distinguished.
-   Missing evidence and alternative causal paths are visible.
-   The analysis does not invent unsupported causes to fill five Why
    levels.

Retrieve an analysis:

``` text
GET /api/v1/root-cause/analyses/{analysis_id}
```

Human review uses:

``` text
POST /api/v1/root-cause/analyses/{analysis_id}/review
```

Example rejection request:

``` json
{
  "decision": "rejected",
  "reviewer": "Quality Reviewer",
  "note": "Additional supporting evidence is required before confirming the root cause."
}
```

Only approve an analysis when its conclusions are supported by evidence
and the reviewer is satisfied. Do not approve an analysis merely because
the model generated it.

## 9. CAPA management

Create CAPA actions only from an eligible approved root-cause analysis:

``` text
POST /api/v1/capa/analyses/{analysis_id}/actions
```

Use the request schema displayed in Swagger for the current API version.

Review actions, ownership, due dates, measurable success criteria,
status transitions, and verification evidence. Use the CAPA detail
endpoint and history to verify lifecycle changes.

## 10. Dashboard and analytics

Use the dashboard to review:

-   Overall quality summaries.
-   Defect trends.
-   Severity distribution.
-   Pareto patterns and cluster drill-down.
-   Recent ingestion batches.
-   CAPA status and outcomes.

Pareto analytics exclude duplicate submissions from independent
occurrence counts. Investigate the linked source records and cluster
associations before drawing conclusions.

## 11. Useful development commands

### Backend

Run from `backend` with `.venv` activated:

``` bash
# Run API
uvicorn app.main:app --reload

# Run all backend tests
python -m pytest

# Check migration state
alembic current

# Apply migrations
alembic upgrade head

# Check formatting/lint rules
ruff check app tests
```

### Frontend

Run from `frontend`:

``` bash
# Start development server
npm run dev

# Production build and TypeScript checks
npm run build

# ESLint
npm run lint

# Preview production build
npm run preview
```

## 12. Troubleshooting

### Backend health endpoint does not respond

-   Confirm the backend terminal is running.
-   Check for startup errors in the terminal.
-   Confirm port `8000` is not occupied by another process.

### Frontend cannot reach the API

-   Confirm backend health at `http://127.0.0.1:8000/api/v1/health`.
-   Check `frontend/.env` and `VITE_API_BASE_URL`.
-   Restart Vite after changing environment variables.

### SQLite database file not found

The configured default database is:

``` text
../data/pqi.db
```

when viewed from the `backend` directory. Check the effective setting:

``` bash
python -c "from app.core.config import get_settings; print(get_settings().DATABASE_URL)"
```

Check migration state and apply pending migrations with
`alembic upgrade head`. Do not delete the database as a troubleshooting
shortcut.

### Embedding model unavailable

-   Activate `backend/.venv`.
-   Run the local-only model verification command in Section 2.5.
-   If weights are missing, cache the model once while online, then
    retry.

### Ollama model unavailable

``` bash
ollama list
ollama pull qwen3:1.7b
curl -s http://127.0.0.1:11434/api/tags
```

### Stop services

Press `Ctrl+C` in each terminal running Uvicorn, Vite, or Ollama.

## 13. Data and safety notes

-   Use synthetic or approved test data during development.
-   Keep the SQLite database and local uploads backed up if they contain
    data you need.
-   Do not commit `.env`, credentials, private customer data, or local
    model artifacts.
-   AI-generated root-cause output is a proposal for human review, not
    an automatically approved engineering conclusion.
-   Safety-critical concerns require appropriate escalation and human
    assessment.
-   The 1,000-record/two-minute performance objective must be
    benchmarked; it is not guaranteed by this guide.
