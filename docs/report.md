# VerdictAI

CS4032 Software Construction and Development · Final implementation report

## Project summary

VerdictAI helps students discover project ideas supported by public evidence and validate an idea against their skills, team hours, compute and goal. It presents evidence, six dimension scores, the deterministic verdict, and sensitivity. Clarification, hosted approval, Challenge and scope revisions use persisted run state.

## Modules and architecture

M1 is the public web gateway. M2 manages accounts, profiles and sessions and uses PostgreSQL and Redis. M3 claims durable workflows. M4 and M5 collect through controlled public APIs. M6 and M6i import and retrieve evidence, and M7 and M8 produce and debate niche ideas. M9 calls the M10 scoring API in four parallel groups. M11 computes the verdict, M12 checks extractive claims, M13 stores operational evidence and M14 delivers releases.

The browser workspace separates evaluation, profile, history and metrics. Verdict cards surface the decision first and link each dimension to its evidence. Local development can use SQLite. Container deployments use PVC-backed PostgreSQL for application records, evidence cards, source records and sparse chunk vectors. Discover uses evidence-backed rules and bounded debate. Public deep search and hosted scoring use separate approvals.

<!-- architecture -->

<!-- page -->

# Verdict design

## Ordered gates and decision

The engine checks independent evidence, effort, a documented legal or safety blocker, then a same-user duplicate. The evidence gate requires three independent origins and two platforms. Effort compares the idea estimate to hours per week Ã— weeks Ã— team size. A duplicate is allowed when Differentiation reaches 3. Unknown or unsupported scores remain abstentions.

Weighted total equals Î£(weight Ã— score) Ã· 5. Confidence equals 0.7 Ã— mean score confidence plus 0.3 Ã— min(1, independent origins Ã· 5). Below 0.5 the engine abstains. GO requires 70 and a floor of 1.5 on the first five dimensions. Scores below 50 are NO-GO. The remaining scored results PIVOT.

## Baseline goal weights

Order is Demand, Competition, Differentiation, Feasibility, Risk and Learning. Startup uses 25 / 20 / 20 / 15 / 15 / 5. Portfolio uses 15 / 15 / 15 / 25 / 10 / 20. Course project uses 10 / 10 / 15 / 35 / 10 / 20. The six rubrics have worked examples and anchors for all integer levels.

## Worked example

Portfolio scores 3.5 / 2 / 3 / 4 / 3.5 / 4.5 yield 70.5 and GO. A 20% drop in Feasibility weight redistributes five points and produces about 69.9, so the result is BORDERLINE. Narrowing the competition segment is modelled at 73.5 in the synthetic case. Applying a change creates a fresh run and preserves the old version.

## Tuning evidence

The calibration command (`python -m eval.tuning var/verdict-labels.json`) evaluated 20 calibration and 20 holdout cases (5 each of GO, PIVOT, NO-GO, INSUFFICIENT_EVIDENCE). Both before and after tuning, holdout agreement was 0.25 with 0 false GO on NO-GO (all 20 holdout cases predicted INSUFFICIENT_EVIDENCE because confidence 0.25 triggered the 0.50 abstention gate), retaining baseline thresholds (70 / 50 / floor 1.5).

<!-- page -->

# Evidence, model and operations

## Knowledge base and retrieval

The official-API adapters target Hacker News, GitHub and Product Hunt. Activation requires verified source policies and any applicable public API token. Cards link back to their public sources. Hybrid search combines BM25 and hashed word/trigram vectors with a reranker, independent origins and source, date and niche filters.

The 21-query synthetic fixture measured Recall@3 and MRR@5 of 1.0. Following the GitHub pilot (579 repos; 325 approved), the frozen 3-source snapshot (`var/approved-snapshot`) indexed 1,575 deduplicated cards (608 Product Hunt, 606 Hacker News, 363 GitHub) with SHA-256 manifests. Across 20 verified queries (`query_template.jsonl`), the public evaluator measured Recall@3 of 0.425 and MRR@5 of 0.5808.

## Scoring and LoRA

Four parallel groups produce Demand, Competition and Differentiation, Feasibility and Learning, and Risk. The scoring service checks JSON structure, evidence IDs and rubric versions, retries once, and can use a hosted fallback after approval. The scorer never outputs the verdict.

Training targets Qwen2.5-1.5B-Instruct (LoRA rank 16, alpha 32, LR 0.0002, 3 epochs, batch 1, 8 grad accumulation steps). On our 410-example verified dataset (315 train across all 36 bins, 68 test, 27 validation), T4 GPU training lowered training loss from 1.6363 to `eval_loss = 0.0203` (`eval_runtime = 16.60s`). Live `jobs.finetune.compare` inference remains unmeasured on this CPU-only host.

## AgenticOps evidence

Trace events record latency, cost, caching, fallbacks, approvals and blocked instructions. The ingestion job reports coverage, freshness and drift. The 11 synthetic checks include malformed JSON, poisoned and empty evidence, and timeouts. Two deployed runs declined up to 11 search requests each, reused evidence and completed with zero spend.

<!-- page -->

# Platform and remaining evidence

## CI/CD

Main requires one review and the PR quality gate. Handoff PR 6 merged into `dev` at `626d8d2aeb9ea74e65b69889734e817a5bf51702`; its head SHA `2b788219dad0166059b3ce609f1e0ac0ccf34e63` passed all 21 checks in Actions run 47536245985, including 16 image builds and scans, schema checks, Compose and tests. GitHub's review endpoint returned no review records for PR 6, so teammate approval remains pending. The deliberate failure blocked run 47504984870. Approved-corpus retrieval awaits approved cards and human labels.

Jenkins published 16 images and passed rollout, smoke and evaluation with the local startup-probe fixes. An unavailable gateway image caused a failed build. Jenkins restored the previous SHA and passed smoke and evaluation. Nightly build 4 archived 11 passing synthetic checks.

## Kubernetes

All 16 handoff images at SHA `2b788219dad0166059b3ce609f1e0ac0ccf34e63` deployed on a fresh database. Authenticated Validate/Discover and Job `evaluation-20261205185051-1866` passed (11 checks) using scoped-identity impersonation. Calico allowed tools to reach Hacker News robots (HTTP 200) and blocked gateway egress. Idle sample: node 5% CPU/30% memory, HPA 9%/70%; the corpus CronJob is suspended, so corpus/scorer load is unmeasured. Jenkins credentials and registry publication remain pending. [Release](evidence/jenkins-rbac-release-20261205.json) ? [Egress](evidence/egress-calico-20261206.json).

## Local checks and limits

Local checks passed: 63 Python tests, six UI tests and 11 synthetic checks. Compose verified PostgreSQL and Redis. An 18-workflow sample had 10.16 s p95; size again with corpus and scorer traffic.

## Submission status

Signed contributions/signatures, approved labels, the 1,575-card snapshot, retrieval eval (`Recall@3 = 0.425`, `MRR@5 = 0.5808`), T4 LoRA run (`eval_loss = 0.0203`), and all local checks (`ruff`, `mypy`, `pytest`, UI, synthetic) are complete.
