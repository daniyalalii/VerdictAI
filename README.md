# VerdictAI

VerdictAI helps students discover and validate project ideas for CS4032. The current development slice covers accounts, editable profiles, validation, run activity, saved verdicts and comparison. Ordinary validation uses an empty development corpus and explains the evidence shortfall. The optional synthetic replay demonstrates the scoring rules and profile-dependent outcomes.

## Run locally

Use Python 3.12 or newer.

```sh
python -m pip install -r requirements.txt
python -m uvicorn services.gateway.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000`. Register, save a profile and submit an idea. The local database is `var/verdictai.sqlite3`. To enable the synthetic worked example, set `VERDICT_REPLAY_ENABLED=1` before launching the server. For the 70.5 Portfolio example, use 10 hours per week, 10 weeks and a team of two. Reducing the team to one yields NO-GO for the same 160-hour idea.

## Compose

Copy `.env.example` to `.env` and assign a local value to `POSTGRES_PASSWORD`. Run `docker compose up --build`, then open the same address. Compose uses Postgres and a separate M11 service. Postgres and M11 are reachable only on the Compose network.

## Verification

```sh
python -m pip install -r requirements-dev.txt
python -m ruff check .
python -m mypy services
python -m pytest -q
node --test tests/ui/components.test.mjs
kubectl kustomize k8s
```

Public APIs implemented in this slice are `/auth/register`, `/auth/login`, `/profile`, `/validate`, `/runs/{id}`, `/runs/{id}/events`, `/ideas`, `/ideas/{id}/versions` and `/compare`. Compare takes two run IDs as `left` and `right`. OpenAPI is available at `/openapi.json`. M11 exposes `/verdict` and `/whatif` internally.

See [the implementation plan](docs/implementation-plan.md), [the requirements checklist](docs/requirements-checklist.md) and [test-cluster setup](docs/test-cluster.md).
