# VerdictAI

VerdictAI helps students discover and validate project ideas for CS4032. A student can save a profile, retrieve proposals from cited gaps, validate an idea, watch run activity and compare saved verdicts. A deterministic engine computes the result from six scored dimensions and the student's team capacity. An instance without a corpus or scoring backend reports missing evidence or scores. The optional synthetic replay demonstrates the worked example and profile-dependent outcomes.

## Run locally

Use Python 3.12 or newer.

```sh
python -m pip install -r requirements.txt
python -m uvicorn services.gateway.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000`. Register, save a profile and submit an idea. The local database is `var/verdictai.sqlite3`.

To try the synthetic worked example, set `VERDICT_REPLAY_ENABLED=1` before launching the server. Save a **Portfolio** profile with **10 hours per week**, **10 weeks** and a **team of two**. Select **Try the synthetic worked example** under Validate. The Practice project feedback queue returns **GO**, **Borderline** stability and **70.5 / 100**, with six dimension scores. Save the same profile with a team of one and replay it to get **NO-GO** for the same 160-hour idea. The replay uses recorded scores and mock citations.

## Compose

Copy `.env.example` to `.env` and assign a local value to `POSTGRES_PASSWORD`. Run `docker compose up --build --wait`, then open the same address. The gateway submits durable requests to the shared PostgreSQL queue. A separate worker calls the analyst, ideation, validators, verdict and trace services. Redis holds versioned search and verdict caches. Only the gateway publishes a host port.

## Import and search a snapshot

Provide an approved, public IdeaCard JSONL snapshot in the format specified in Project_Guide.pdf §2.1. The importer validates records before writing and emits counts, coverage and freshness. It preserves stable citation identities across repeat imports.

```sh
python -m jobs.ingestion.main path/to/cards.jsonl
python -m uvicorn services.kb.main:app --port 8001
```

Set `VERDICT_KB_URL=http://127.0.0.1:8001` in the gateway environment before starting it to connect the local index. Search combines BM25 and deterministic hashed vectors, then reranks candidates and returns at most one citation per card. The local quick start uses SQLite. Compose and Kubernetes store cards, sources and chunk vectors in PVC-backed PostgreSQL. See [candidate APIs, activation prerequisites and SQLite migration](docs/evidence-sources.md).

## Verification

```sh
python -m pip install -r requirements-dev.txt
python -m ruff check .
python -m mypy services jobs eval
python -m pytest -q
node --test tests/ui/components.test.mjs
python -m eval.retrieval.run
python -m jobs.evaluation.main
kubectl kustomize k8s
```

Public APIs include `/auth/register`, `/auth/login`, `/profile`, `/discover`, `/validate`, `/runs/{id}`, `/runs/{id}/events`, `/runs/{id}/answer`, `/runs/{id}/approve`, `/ideas`, `/ideas/{id}/versions`, `/ideas/{id}/challenge`, `/ideas/{id}/whatif`, `/compare` and `/metrics`. Compare takes two run IDs as `left` and `right`. OpenAPI is available at `/openapi.json`. M11 exposes `/verdict` and `/whatif` internally.

Start with the [teammate handoff](REMAINING_WORK.md) to complete the remaining grading work. See the [implementation plan](docs/implementation-plan.md), [requirements checklist](docs/requirements-checklist.md), [test-cluster and pipeline setup](docs/test-cluster.md), and [model training instructions](docs/model-training.md) for details.
