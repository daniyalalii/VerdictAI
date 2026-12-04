# VerdictAI

CS4032 Software Construction and Development · Implementation report draft

## Project summary

VerdictAI helps students discover project ideas supported by public evidence and validate an idea against their skills, team hours, compute and goal. It presents evidence, six dimension scores, the deterministic verdict, and sensitivity. Clarification, hosted approval, Challenge and scope revisions use persisted run state.

## Modules and architecture

M1 is the public web gateway. M2 manages accounts, profiles and sessions and uses PostgreSQL and Redis. M3 claims durable workflows. M4 and M5 collect through controlled public APIs. M6 and M6i import and retrieve evidence, and M7 and M8 produce and debate niche ideas. M9 calls the M10 scoring API in four parallel groups. M11 computes the verdict, M12 checks extractive claims, M13 stores operational evidence and M14 delivers releases.

The browser workspace separates evaluation, profile, history and metrics. Verdict cards surface the decision first and link each dimension to its evidence. Local development can use SQLite. Container deployments use PVC-backed PostgreSQL for application records, evidence cards, source records and sparse chunk vectors. Discover uses evidence-backed rules and bounded debate. Public deep search and hosted scoring use separate approvals.

<!-- architecture -->

<!-- page -->

# Verdict design

## Ordered gates and decision

The engine checks independent evidence, effort, a documented legal or safety blocker, then a same-user duplicate. The evidence gate requires three independent origins and two platforms. Effort compares the idea estimate to hours per week × weeks × team size. A duplicate is allowed when Differentiation reaches 3. Unknown or unsupported scores remain abstentions.

Weighted total equals Σ(weight × score) ÷ 5. Confidence equals 0.7 × mean score confidence plus 0.3 × min(1, independent origins ÷ 5). Below 0.5 the engine abstains. GO requires 70 and a floor of 1.5 on the first five dimensions. Scores below 50 are NO-GO. The remaining scored results PIVOT.

## Baseline goal weights

Order is Demand, Competition, Differentiation, Feasibility, Risk and Learning. Startup uses 25 / 20 / 20 / 15 / 15 / 5. Portfolio uses 15 / 15 / 15 / 25 / 10 / 20. Course project uses 10 / 10 / 15 / 35 / 10 / 20. The six rubrics have worked examples and anchors for all integer levels.

## Worked example

Portfolio scores 3.5 / 2 / 3 / 4 / 3.5 / 4.5 yield 70.5 and GO. A 20% drop in Feasibility weight redistributes five points and produces about 69.9, so the result is BORDERLINE. Narrowing the competition segment is modelled at 73.5 in the synthetic case. Applying a change creates a fresh run and preserves the old version.

## Tuning evidence

The separate calibration command computes before/after holdout confusion matrices and counts predicted GO on human NO-GO. The human labels and measured matrices remain pending. The repository retains and identifies the baseline weights and thresholds.

<!-- page -->

# Evidence, model and operations

## Knowledge base and retrieval

The official-API adapters target Hacker News, GitHub and Product Hunt. Activation requires verified source policies and any applicable public API token. Cards link back to their public sources. Hybrid search combines BM25 and hashed word/trigram vectors with a reranker, independent origins and source, date and niche filters.

The 21-query synthetic fixture measured Recall@3 and MRR@5 of 1.0. The public exporter writes cards, a citation-preserving index and checksummed coverage. A separate evaluator checks human-authored queries, relevance labels and the stored baseline. The live card counts, 1,500-card public snapshot and human relevance judgments are pending.

## Scoring and LoRA

Four parallel groups produce Demand, Competition and Differentiation, Feasibility and Learning, and Risk. The scoring service checks JSON structure, evidence IDs and rubric versions, retries once, and can use a hosted fallback after approval. The scorer never outputs the verdict.

Training tooling targets Qwen2.5-1.5B-Instruct with LoRA rank 16, alpha 32, learning rate 0.0002, three epochs, batch size one and eight gradient accumulation steps. These are configured values awaiting a GPU run. The validator checks idea splits, at least 300 training rows and 60 human-checked test rows. Held-out accuracy, latency, cost, validation loss and a real failure example remain pending.

## AgenticOps evidence

The application stores structured events, latency, costs, cache hits, fallbacks, approvals and blocked instructions. It mirrors redacted records to a trace volume and records replay inputs for M11. The ingestion job reports coverage, freshness and verdict distribution change. The 11 synthetic checks cover the worked example, thin evidence, malformed JSON, poisoned or empty sources, timeout, and rejection of a Discover proposal when an independent source confirms the feature already exists.

<!-- page -->

# Platform and remaining evidence

## CI/CD

GitHub Actions checks each PR with lint, type checks, unit tests, UI component tests, synthetic retrieval and verdict regressions, image builds and scans, manifest schemas and a Compose smoke test. The PR quality gate requires all checks to pass.

Jenkins builds and tags images by commit SHA, verifies the evaluation image, pushes to the registry, deploys the test release, then runs a gateway smoke test and an evaluation Job. The ingestion schedule updates after both checks pass. Local script tests verify rollback to preceding deployment revisions on failure and scaling to zero when there is no preceding release. The nightly job evaluates the deployed SHA and archives its JSON.

## Kubernetes

A single ingress routes traffic to M1 in idea-validator. Internal services use scoped policies and non-root containers. PostgreSQL, corpus vectors and traces use persistent volumes. The gateway uses an HPA. Serving deployments specify maxUnavailable zero. Only M5 has public HTTPS egress. The offline model import verifies the released GGUF checksum before handing it to the internal runtime.

## Local checks and limits

Local Python and JavaScript tests, lint, type checking, loopback smoke, Kubernetes rendering and Compose configuration passed. Docker daemon, Jenkins, registry, Kubernetes credentials and live GitHub access were unavailable from the implementation session. Resource requests and limits are starting estimates. Measure them with kubectl top under representative load before reporting production values.

## Submission evidence still needed

Obtain the two students' verified contributions and signatures, linked issues and PR reviews, intentional conflict evidence, live source and model evaluations, protected-branch screenshots, green and failing Actions and Jenkins runs, rollout and rollback evidence, and product and observability screenshots. See the project requirements checklist for the tracking record.
