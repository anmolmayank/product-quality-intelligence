# PQI Development Progress

## Current Status

The local backend workflows and primary React application workspaces are implemented.
Runtime and test dependencies are declared in `backend/requirements.txt` and
`backend/requirements-dev.txt`.

## Verified

- [x] CSV ingestion, normalization, evidence retention, and duplicate lineage.
- [x] Actual `all-MiniLM-L6-v2` embeddings, persisted FAISS search index, cosine
  retrieval, and DBSCAN on generated embeddings in the local integration test.
- [x] Deterministic risk scoring, evidence traceability, root-cause review, and CAPA
  lifecycle in the integrated workflow test. The workflow test uses deterministic
  mocked RCA output; a separate test executes local Ollama structured generation.
- [x] Ingestion responses expose source-file IDs for upload, status retrieval, and
  retry workflows.
- [x] CAPA action detail, paginated/filterable root-cause analysis listing, and risk
  assessment detail endpoints.
- [x] CAPA action listing returns pagination metadata with the existing status
  filtering and ordering.
- [x] Source-record listing filters by validated SHA-256 content fingerprint while
  preserving pagination and duplicate controls.
- [x] Pareto analytics includes independent record IDs and active cluster IDs for
  drill-down while excluding duplicate submissions and retaining full-population
  cumulative percentages.
- [x] Severity distribution analytics reports independent records for all six
  supported severities, including zero-count categories.
- [x] Recent ingestion batches are paginated newest-first with stable ordering and
  concise file summaries.
- [x] Frontend ingestion workspace supports CSV upload, batch history/details, and
  retrying eligible files.
- [x] Dashboard displays summary, trend, severity, Pareto, CAPA, and recent-batch
  data from existing API contracts.
- [x] Source-record browsing supports pagination, search, source type, duplicate,
  fingerprint, and cluster filters, with record detail and drill-down links.
- [x] Semantic similarity, embedding generation, cluster rebuild/list/detail, and
  risk assessment workflows are connected to local API endpoints.
- [x] Root-cause analyses support evidence-backed 5-Why display and human review;
  CAPA actions support creation from approved analyses, history, and lifecycle
  transitions with verification evidence.
- [x] Frontend production build, ESLint, and `git diff --check` pass. The build
  reports a large-chunk warning; the main JavaScript chunk is approximately 717 kB
  minified. No frontend test runner is configured.
- [x] Complete thread-limited backend suite: 64 passed in one pytest process.

## Native Runtime Note

On macOS, the installed FAISS CPU and PyTorch wheels each bundle a separate
`libomp.dylib`. Performing FAISS native work and subsequently importing/using Torch in
one process triggers OpenMP error 15 and aborts Python; reversing import order also
aborts. Thread-count environment settings do not resolve duplicate runtimes. FAISS
index build/load/search now runs in a short-lived worker process, while the API/test
process uses PyTorch for embeddings. Real FAISS round-trip and embedding integration
tests both pass with this isolation.

## Local Environment and Limits

The current Python 3.11.2 environment has Sentence Transformers 5.7.0, PyTorch 2.16.0,
NumPy 2.4.6, FAISS CPU 1.16.1, scikit-learn 1.9.1, and Transformers 5.27.1. The
`all-MiniLM-L6-v2` weights are cached locally. No packages were installed as part of
the native-abort fix. The application uses its own deterministic cosine DBSCAN
implementation; it does not currently depend on scikit-learn.

The earlier 1,000-row benchmark measured ingestion and risk scoring but could not
execute embeddings because the model dependencies were unavailable at that time.
The real model pipeline has now been verified on the focused three-record integration
fixture, but a 1,000-record run with actual embeddings has not been measured. The local
Ollama probe verifies structured no-evidence output; a full real-model causal analysis
is not part of the mocked workflow test.

## Remaining Work

- [ ] Add and run frontend automated/component and browser-level workflow tests.
- [ ] Add severity filtering to the source-record API if that filter is required by
  the product UI; the current backend record-list contract does not support it.
- [ ] Benchmark 1,000 records with the actual embedding model and report each stage.
- [ ] Validate full Ollama causal analysis with representative synthetic evidence.
