# PQI Development Progress

## Current Status

The initial backend workflows are implemented as a local-first FastAPI modular
application. The React dashboard and configured Sentence Transformers/FAISS runtime
remain outstanding.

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
- [x] Focused backend tests; latest run: 50 passed.

## Local Dependencies

The backend environment has FastAPI, Pydantic, SQLAlchemy, Alembic, HTTPX, and Pytest.
Sentence Transformers, NumPy, FAISS, Pandas, scikit-learn, and the Ollama Python SDK
are not installed. No dependencies were installed. Ollama itself is available locally
with `qwen3:1.7b`; the application calls its local HTTP API.

Without Sentence Transformers and a local embedding model, embedding generation
returns an explicit unavailable response. FAISS is optional and its absence uses the
identified exact-cosine fallback. Clustering currently uses the included deterministic
cosine DBSCAN implementation.

## Migration and Performance Notes

The additive intelligence migration `20875be5387f` was tested against a temporary
database containing pre-migration ingestion rows, then applied to the project SQLite
database. The existing ingestion evidence was preserved.

A synthetic 1,000-record run measured approximately 594 ms for ingestion, including
about 2.5 ms normalization; synthetic embedding plus vector persistence took about
96 ms; cosine clustering took about 14.0 s. A separate local Ollama structured-output
sample took about 4.8 s. The embedding stage used synthetic vectors, and the LLM sample
was a single no-evidence prompt, so these measurements do not establish end-to-end
performance compliance. The 1,000-record/two-minute target remains unverified with
the configured real embedding model.

## Remaining Work

- [ ] Install/prepare local embedding dependencies and model only with approval.
- [ ] Benchmark the configured embedding model and full pipeline with stage timings.
- [ ] Implement the React dashboard and frontend integration.
- [ ] Perform end-to-end validation with representative, non-customer test data.
