# VerdictAI completion handoff

**Checkpoint from 5 December 2026.** GitHub `dev` includes [collector PR 2](https://github.com/daniyalalii/VerdictAI/pull/2) and [authentication PR 5](https://github.com/daniyalalii/VerdictAI/pull/5), which merged at `da4bb59741cb970927ff8209f34660e2fb987b39`. The [teammate handoff](REMAINING_WORK.md) gives the steps and acceptance checks for the remaining work.

## What is done

| Area | Implemented and checked locally |
| --- | --- |
| Student workspace | Sign-in, saved profiles, Discover, Validate, History and Metrics. The redesigned UI presents the verdict, six scores, citations and stability. The release smoke checks the UI/API contract that previously caused the Discover, Metrics and Validate errors. |
| Evaluation workflows | Deterministic verdict rules, progress streaming, clarification, separate search and hosted approvals, Challenge, What-if, version comparison and trace replay. Discover rejects a proposal when independent evidence shows the requested feature exists, records both citations and skips child validation. |
| Corpus and retrieval | Three configured public API adapters, scheduled and on-demand collection, cursor persistence, deduplication, stable citation IDs, PostgreSQL-backed evidence storage in Compose and Kubernetes, and reproducible snapshot export. The collector reports total failure and preserves failed-source cursors during partial outages. |
| CI/CD and runtime | GitHub Actions PR checks, Jenkins delivery and nightly evaluation, commit-tagged images, Kubernetes manifests and Redis/PostgreSQL smoke checks. A local release rehearsal exercised promotion and rollback with simulated Kubernetes responses. The approved-corpus PR step rebuilds the index and checks coverage and retrieval baselines when the inputs are available. |
| Training and submission | Scorer dataset validation, draft labelling, LoRA training, model comparison and verdict tuning tools. A four-page [report draft](docs/VerdictAI_Report.pdf), [evidence register](docs/evidence-register.md) and [AI usage log](docs/ai-usage.md) are in place. |

The collector fix passed **62 Python tests, six UI tests and 11 synthetic release checks**, with Ruff, mypy and the authenticated HTTP smoke. The [green hosted run](https://github.com/daniyalalii/VerdictAI/actions/runs/47507439858) passed all 16 image builds and critical scans, Kubernetes schema validation and PostgreSQL/Redis Compose integration after migrating the application images to patched Debian Trixie. The [local verification log](docs/local-verification.md) records the test scope and run links.

## Completion checklist

### P0 · Publish and verify delivery

1. [x] **Verify GitHub and branch protection.** The remote `dev` SHA is confirmed. GitHub API readback confirms `main` requires one approving review and `PR quality gate`, applies the rules to admins and disallows force pushes and deletion. The branch protection screenshot is tracked with the submission screenshots.
2. [ ] **Run GitHub Actions and Compose.** The [collector run](https://github.com/daniyalalii/VerdictAI/actions/runs/47507439858) and [authentication follow-up run](https://github.com/daniyalalii/VerdictAI/actions/runs/47515378488) passed. The [disposable draft PR](https://github.com/daniyalalii/VerdictAI/pull/3) demonstrates that the deliberate test failure fails the gate. Capture screenshots and record actual teammate review on the handoff PR.
3. [ ] **Rehearse Jenkins delivery.** The [working-tree delivery](docs/evidence/jenkins-working-tree-build-1.json) published all 16 images, rolled out, passed smoke and ran the deployed evaluation. It used `0f29e1c` plus three local deployment files. A [missing-image rehearsal](docs/evidence/jenkins-rollback-build-1.json) failed the build, restored `0f29e1c` and passed smoke and evaluation on the restored release. The [registry failure](docs/evidence/jenkins-local-build-5.json) skipped deployment, and [nightly build 4](docs/evidence/jenkins-local-build-4.json) archived 11 passing synthetic checks. Repeat delivery from the reviewed Git revision and capture the grading screenshots.
4. [ ] **Measure Kubernetes controls.** The isolated Calico cluster passed authenticated ingress smoke, synthetic evaluation, rollback and the M5 versus gateway egress check at `0f29e1c`. Under repeated synthetic load, all 18 workflows finished and the gateway HPA reached three ready replicas. A fresh rollout with local startup-probe and release-wait changes passed both smoke paths and Job `evaluation-20261205125806-1834`. Collect screenshots and measure requests and limits under the real corpus and scorer workload before adjusting them.

### P1 · Collect real evidence and verify the product

5. [ ] **Approve and collect from three public sources.** A local GitHub metadata pilot produced **579 deduplicated cards across 12 queried topics**. Repeat ingestion added zero cards. The course export still requires at least **1,500 cards across three sources**. Complete source authorization and access, then verify scheduled and on-demand collection, source counts, freshness and checksums. [Source and export guide](docs/evidence-sources.md)
6. [ ] **Measure retrieval on the approved snapshot.** Have the team write and label at least **20 distinct queries**. Review the per-query results, Recall@3 and MRR@5. Where repository distribution is permitted, place `cards.jsonl`, `labels.jsonl` and `baseline.json` in `eval/retrieval/approved/`, then set `REQUIRE_PUBLIC_RETRIEVAL=1` in Actions after the files land. Save the hosted gate result and exact snapshot revision.
7. [ ] **Verify Discover and Validate in a live browser.** Exercise saved profile, Discover ranking and rejection, real citations and six dimension scores, progress, approvals, Challenge defense and removal, What-if version 2, version comparison and explicit thin-evidence abstention. Capture screenshots with the deployed SHA and run IDs.

### P2 · Train, tune and evaluate

8. [ ] **Prepare scorer and verdict datasets.** Generate candidates from the approved corpus and review the draft labels. Split scorer data by idea, keep at least **300 usable training examples**, a separate validation split and **60 human-checked test examples**. Record the actual reviewers. Prepare a separate verdict-tuning set with GO, NO-GO, borderline and thin-evidence cases and exclude its ideas from scorer training.
9. [ ] **Train and serve the scoring model.** On a CUDA host, train LoRA against the pinned base revision, record settings and validation loss, publish the merged artifact and load it in the test runtime. Exercise all four scorer groups, six dimensions, valid citations, retries and the approved hosted fallback. Use the commands in the [training guide](docs/model-training.md).
10. [ ] **Compare models and tune verdict rules.** Run base, tuned and hosted scoring on the same reviewed test examples. Record accuracy, latency, cost and one case where tuning failed to help. Run verdict calibration on its separate labelled set, report both confusion matrices and false GO counts, then version and deploy the reviewed policy.
11. [ ] **Complete AgenticOps evidence.** Two deployed synthetic runs paused for public-search approval, recorded the declines, reused their evidence and completed with zero spend. Jenkins archived the deployed synthetic evaluation. Live approved search and hosted scoring, dashboard screenshots, approved-corpus drift and model results are pending. [Approval trace](docs/evidence/agentops-declined-search.json) · [Nightly evaluation](docs/evidence/jenkins-local-build-4.json)

### P3 · Assemble the graded submission

12. [ ] **Complete team Git evidence.** Link tasks to issues and reviewed PRs. Record substantive work and cross-reviews from both students, carry out and document the intentional merge-conflict exercise, reconcile contributions against Git and obtain both signatures. Update the AI usage record with the students’ own review and edits.
13. [ ] **Finalize the PDF and screenshots.** Update `docs/report.md` with the measured results, regenerate the PDF with `python scripts/make_report.py`, and check the course limit of **10 pages excluding screenshots**. Use the [evidence register](docs/evidence-register.md) to attach screenshots with captions and commit, build or run IDs.
14. [ ] **Open the final `dev` → `main` PR.** A fresh archive of PR 5 passed startup, authenticated smoke and six UI tests. Repeat the fresh-checkout check at the final head SHA and verify required checks, teammate review and grader access. Assemble the repository URL, report, screenshots, evaluations and signed contribution table for the students’ GCR submission. [Setup guide](README.md)

## Where to start

Obtain teammate review and capture the hosted delivery evidence for P0. The local registry and Jenkins controller are connected to the isolated `verdictai-test` cluster. The live robots checks for all three configured endpoints passed. The team still needs to confirm retention, redistribution and training permissions and arrange public API access. The approved corpus unlocks retrieval labelling, product screenshots and training data. No browser session or CUDA device was available for the local checks.
