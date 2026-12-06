# VerdictAI teammate handoff

For a fresh agent session, use the [teammate verification prompt](docs/teammate-verification-prompt.md).

The development branch includes the collector, Debian Trixie image changes, and authentication timeout fix. The `handoff/project-completion` branch adds Kubernetes startup probes, database-aware rollout checks, and verification evidence. Review the handoff branch into `dev` first. The main grading dependency is the approved corpus. The corpus and release work can proceed in parallel.

## 1. Check out and verify the handoff

```sh
git clone https://github.com/daniyalalii/VerdictAI.git
cd VerdictAI
git switch --track origin/handoff/project-completion
git rev-parse HEAD
python -m pip install -r requirements-dev.txt
python -m ruff check .
python -m mypy services jobs eval
python -m pytest -q
node --test tests/ui/components.test.mjs
python -m jobs.evaluation.main
```

Use Python 3.12 or later, Node.js for UI tests, Docker with Compose for the integrated stack, and `kubectl` for the isolated cluster. Follow the [README](README.md) to launch locally. In the replay demo, a Portfolio profile with 10 hours per week, 10 weeks and two people returns GO, Borderline stability and 70.5. One person returns NO-GO. The demo uses recorded scores and mock citations.

**Done when** a teammate can start the app with a fresh database, the checks pass, and the review records the branch SHA. Use the [verification log](docs/local-verification.md) and [evidence register](docs/evidence-register.md) for existing run IDs and screenshot destinations.

## 2. Complete and freeze the public corpus

- [ ] **Confirm the fields and uses for each source.** Use the official GitHub, Hacker News Show HN, and Product Hunt APIs. Record the terms, robots check, public-only access and permitted fields for retained copies, redistribution and training. Obtain a Product Hunt public read token and confirm permitted uses for its launch text. Confirm Hacker News submission reuse before retaining that text in the corpus. Store credentials in the test environment or namespace secrets. [Source and activation guide](docs/evidence-sources.md)
- [ ] **Check GitHub pilot eligibility.** The local metadata pilot verified **579 deduplicated records from one source**. Review their relevance and permitted uses before counting them. If all 579 qualify, collect at least **921 more cards** and cover **two additional sources**. Use the [pilot evidence](docs/evidence/github-corpus-pilot.json) for counts, search topics and snapshot digests. The pilot files live under `var/github-corpus-pilot/` in the original workspace.
- [ ] **Collect in an isolated environment.** Configure `VERDICT_SCOUT_SOURCES` in `verdict-tool-policy` and the public credentials in `verdict-tool-credentials`. Restart the tools Deployment, run a one-page import for each approved source, and check status, source counts and cursor changes. A partially failed collection should preserve the failed source's cursor. Repeat a page using a separate cursor file and verify zero new duplicates. Enable the routine `public-corpus` CronJob after the source checks. Save its logs and verify the separately approved on-demand search through Validate.

Run the collector from the ingestion environment, using the configured PostgreSQL index and a persistent cursor path. Choose the niche and repeat for each approved source.

```sh
python -m jobs.ingestion.scout --source github --niche education --cursors var/rehearsal-cursors.json
python -m jobs.ingestion.export_public var/approved-snapshot --require-course-coverage
```

**Done when** the export has at least **1,500 deduplicated cards across three sources** and the checksummed snapshot includes `cards.jsonl`, `evidence.sqlite3`, and `manifest.json`. Retain source counts, collection dates, exclusions and repeat-import output. Keep any snapshot with restricted distribution in the team's authorized storage.

## 3. Evaluate retrieval and capture product evidence

- [ ] Have the team write and label at least **20 distinct relevance queries** against the frozen snapshot. Each JSONL row includes `author`, a `query` object, and `relevant_urls` from the snapshot. Review labels before recording benchmark numbers.
- [ ] Run the public evaluator, review misses, and record Recall@3, MRR@5, and `query_set_sha256` in `baseline.json`. Run again with the baseline to verify it. Where distribution is permitted, add `cards.jsonl`, `labels.jsonl`, and `baseline.json` under `eval/retrieval/approved/`. After the files land, set the repository Actions variable `REQUIRE_PUBLIC_RETRIEVAL=1` and save the passing run. [Exact evaluation and CI steps](docs/evidence-sources.md#evaluate-the-public-snapshot)

```sh
python -m eval.retrieval.public public-labels.jsonl --index var/approved-snapshot/evidence.sqlite3 --require-course-coverage
python -m eval.retrieval.public public-labels.jsonl --index var/approved-snapshot/evidence.sqlite3 --require-course-coverage --baseline public-baseline.json
```

- [ ] In the deployed UI, register and save a profile. Use **Discover** to show ranked, cited results and a candidate rejected by independent evidence. Use **Validate** to show progress, real citations, all six dimensions, confidence and stability. Exercise approved and declined deep search, separate hosted-scoring approval, and an outcome-changing clarification.
- [ ] Record a **Challenge** that defends a supported claim and one that removes an unsupported claim. Apply a **What-if** action and use **History/Compare** to show versions 1 and 2. Run a thin-evidence case that reports insufficient evidence. Capture Metrics and the associated trace. Caption each image with the deployed SHA and relevant run ID. [Screenshot checklist](docs/evidence-register.md)

**Done when** the reviewed retrieval results can be reproduced and the screenshots trace to actual deployed runs.

## 4. Train, compare and deploy the scorer

- [ ] Use training-cleared evidence to prepare the scorer dataset and a separate verdict-calibration dataset. Reserve verdict idea IDs before generating scorer candidates so they cannot leak across datasets. Keep at least **300 usable training examples**, a separate validation split and **60 human-checked test examples**, split by idea. Record who checked each label and validate citation IDs. For calibration, label GO, NO-GO, borderline and thin-evidence cases and reserve a holdout before tuning.
- [ ] Generate candidate rows with `jobs.finetune.candidates`, produce draft labels through an authorized hosted tool if used, and validate the corrected data with `jobs.finetune.data`. Configure hosted credentials and the spending budget outside Git. The [training guide](docs/model-training.md) gives the input schemas, exact commands, model revision and tool settings.
- [ ] Train LoRA on a CUDA-capable host using the pinned Qwen revision. Archive `training.json`, hyperparameters and validation loss. Publish the merged checkpoint to the authorized artifact store. Build the checksummed GGUF artifact, import it with `k8s/jobs/model-import.yaml`, and point M10 at the internal model runtime. Check ready state, four parallel groups, six dimensions, citations, retry and hosted fallback. [Model deployment procedure](docs/model-training.md#gpu-run-and-evaluation)
- [ ] Run `jobs.finetune.compare` on the same reviewed examples for the base, tuned and hosted models. Record score error, shares within one point, citation and valid-JSON rates, latency, cost, and a concrete example where tuning failed to improve results. Run `python -m eval.tuning verdict-labels.json` and record the before-and-after holdout confusion matrices and false GO counts. Version and deploy the reviewed verdict policy.

**Done when** the scorer artifact is pinned and served, and both evaluation reports can be reproduced from the archived inputs and configuration.

## 5. Rehearse the reviewed release and measure operations

- [ ] Review the handoff PR into `dev`. Confirm its current Actions gate passes, including the 16 image builds and scans, Kubernetes schemas and PostgreSQL/Redis Compose smoke. Capture the green run, deliberately failing CI run, branch protection rules and actual teammate review. [Evidence register](docs/evidence-register.md)
- [ ] Set up the isolated Calico test cluster, ingress, Metrics Server, storage, registry and scoped Jenkins credentials. Use the `dev` multibranch job with `REHEARSE=true` and the test `IMAGE_REGISTRY` after the handoff merges. Record the exact reviewed SHA and capture build, image publication, rollout, authenticated smoke and the deployed evaluation. Rehearse an unavailable image in the isolated environment and record the failed build, restored SHA and successful post-rollback verification. Capture the nightly job and its deployed-SHA JSON artifact. [Cluster and Jenkins setup](docs/test-cluster.md) · [Local rollback evidence](docs/evidence/jenkins-rollback-build-1.json)
- [ ] Repeat the egress policy comparison with `sh scripts/verify-egress.sh` against the isolated cluster. Exercise representative real corpus and scorer traffic. Record requests, limits, CPU, memory, errors, p95 latency and HPA behavior with `kubectl top pods` and `kubectl get hpa`. Use the measurements to justify any resource changes.
- [ ] Complete AgenticOps evidence for accepted and declined approvals, hosted spend and fallback, trace replay and live ingestion drift. Include the dashboard and the relevant Jenkins and evaluation artifacts. [Approval traces](docs/evidence/agentops-declined-search.json) · [Nightly evidence](docs/evidence/jenkins-local-build-4.json)

**Done when** the reviewed release and controlled failure are documented with reproducible checks and measured runtime results.

## 6. Assemble and submit

- [ ] Assign the remaining tasks to both students using linked GitHub issues and feature PRs. Record substantive commits and cross-reviews from both. Conduct the intentional merge-conflict exercise on task branches and capture the conflict, resolution and passing follow-up checks. Reconcile the contribution table with Git history, obtain both signatures, and complete the [AI usage log](docs/ai-usage.md).
- [ ] Update [the report source](docs/report.md) with measured results. Run `python scripts/make_report.py` and verify [the PDF](docs/VerdictAI_Report.pdf) is within **10 pages excluding screenshots**. Attach the captioned screenshots, design records and evaluation files or authorized links. [Design decisions](docs/decisions/)
- [ ] Open the final `dev` → `main` PR. Confirm the final SHA from a fresh checkout, the required `PR quality gate`, teammate approval and grader access. Assemble the repository link, report, screenshots, evaluation results and signed contribution table for GCR submission. Use [PROJECT_COMPLETION.md](PROJECT_COMPLETION.md) to record the closed checklist items.
