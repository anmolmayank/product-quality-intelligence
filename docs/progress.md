# PQI Development Progress

## Current Status

The initial backend workflows are implemented as a local-first FastAPI modular
application. The React dashboard and configured Sentence Transformers/FAISS runtime
remain outstanding. Runtime and test dependency manifests are available at
`backend/requirements.txt` and `backend/requirements-dev.txt`; packages were not
installed during this verification.

## Implemented

- [x] FastAPI configuration, SQLite sessions, and Alembic migrations.
- [x] Multi-file CSV ingestion, independent validation, retries, raw-row preservation,
  and duplicate-submission lineage.
- [x] Local embedding abstraction, validated vector persistence, similarity search,
  and rebuildable cosine DBSCAN clustering with noise handling.
- [x] Deterministic risk scoring and safety-critical escalation.
- [x] Evidence-first Five-Why generation through local Ollama, evidence citation
  checks, insufficient-evidence handling, and human review.
- [x] Corrective/preventive actions, lifecycle history, and verification evidence.
- [x] Paginated record retrieval and summary, trend, Pareto, risk, and CAPA analytics.
- [x] Focused backend tests; latest run: 51 passed, 2 optional integration tests
  skipped because Sentence Transformers and FAISS are absent.

## Local Dependencies

The current backend environment has FastAPI, Pydantic, SQLAlchemy, Alembic, HTTPX,
Pytest, and Uvicorn. Sentence Transformers, NumPy, FAISS CPU, scikit-learn, PyTorch,
Transformers, Pandas, and the Ollama Python SDK are not installed. The
`all-MiniLM-L6-v2` model weights are not cached locally. No dependencies were
installed. Ollama itself is available locally with `qwen3:1.7b`; the application calls
its local HTTP API.

Without Sentence Transformers and a local embedding model, embedding generation
returns an explicit unavailable response. FAISS is optional and its absence uses the
identified exact-cosine fallback. When installed, FAISS indexes and record-ID
sidecars are persisted under the configured, git-ignored `data/indexes` directory and
rebuilt when the indexed record IDs change. The index persistence/load test is optional
and could not run in this environment. Clustering uses the included deterministic
cosine DBSCAN implementation and does not currently import scikit-learn.

## Migration and Performance Notes

The additive intelligence migration `20875be5387f` was tested against a temporary
database containing pre-migration ingestion rows, then applied to the project SQLite
database. The existing ingestion evidence was preserved.

A fresh 1,000-record synthetic CSV run measured 676 ms ingestion wall time, including
2.9 ms file validation, 2.8 ms normalization, and 605 ms record processing/persistence.
Risk scoring for the 1,000 independent occurrences took 11.9 ms. The real embedding
attempt stopped in 6.1 ms with an explicit missing-Sentence-Transformers error, so
similarity and real-vector clustering were blocked. Python process peak RSS was 59 MB
for this ingestion-only run; model memory was not measured. A separate local Ollama
structured-output probe completed in 4.8 s with insufficient evidence and no causal
paths. A prior synthetic-vector clustering timing is not evidence of real-model
performance. The 1,000-record end-to-end/two-minute target remains unverified.

## Remaining Work

- [ ] With approval, install dependencies from `backend/requirements.txt` and cache
  `all-MiniLM-L6-v2` locally.
- [ ] Run the optional real-embedding/FAISS workflow and benchmark all stages,
  including similarity, clustering, Five-Why, and CAPA.
- [ ] Implement the React dashboard and frontend integration.
- [ ] Perform end-to-end validation with representative, non-customer test data.
