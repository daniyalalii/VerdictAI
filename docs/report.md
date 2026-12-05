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

The 21-query synthetic fixture measured Recall@3 and MRR@5 of 1.0. A GitHub metadata pilot indexed 579 cards, added zero on repeat import and returned citations for six smoke queries. The checksummed export records coverage. The 1,500-card snapshot and human relevance judgments are pending.

## Scoring and LoRA

Four parallel groups produce Demand, Competition and Differentiation, Feasibility and Learning, and Risk. The scoring service checks JSON structure, evidence IDs and rubric versions, retries once, and can use a hosted fallback after approval. The scorer never outputs the verdict.

Training tooling targets Qwen2.5-1.5B-Instruct with LoRA rank 16, alpha 32, learning rate 0.0002, three epochs, batch size one and eight gradient accumulation steps. These are configured values awaiting a GPU run. The validator checks idea splits, at least 300 training rows and 60 human-checked test rows. Held-out accuracy, latency, cost, validation loss and a real failure example remain pending.

## AgenticOps evidence

Trace events record latency, cost, caching, fallbacks, approvals and blocked instructions. The ingestion job reports coverage, freshness and drift. The 11 synthetic checks include malformed JSON, poisoned and empty evidence, and timeouts. Two deployed runs declined up to 11 search requests each, reused evidence and completed with zero spend.

<!-- page -->

# Platform and remaining evidence

## CI/CD

Main requires one review and the PR quality gate. Actions run 47507439858 passed all 16 image builds and critical scans, schema checks, Compose and tests. The deliberate failure blocked run 47504984870. Approved-corpus retrieval awaits cards and labels.

Jenkins published 16 images and passed rollout, smoke and evaluation with the local startup-probe fixes. An unavailable gateway image caused a failed build. Jenkins restored the previous SHA and passed smoke and evaluation. Nightly build 4 archived 11 passing synthetic checks.

## Kubernetes

Calico release 0f29e1c passed ingress smoke and Job evaluation-20261205110516-221. The gateway served during a missing-image rollout, then returned to the original SHA at revision 3. M5 reached the probe endpoint, and the gateway was blocked. PostgreSQL and traces use persistent volumes.

## Local checks and limits

Local verification passed 63 Python tests, six UI tests and 11 synthetic release checks. Compose verified PostgreSQL citations and Redis invalidation. Kubernetes completed 18 synthetic workflows across three users with a p95 of 10.16 s. The HPA reached three ready gateway replicas. Production sizing awaits corpus and scorer traffic.

## Submission evidence still needed

Collect student reviews and signatures, conflict evidence, public corpus and model results, and delivery evidence from the reviewed Git revision. Capture CI, cluster, product and trace screenshots. The evidence register links completed checks.
