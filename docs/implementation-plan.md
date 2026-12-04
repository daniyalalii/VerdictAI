# VerdictAI implementation plan

Project.pdf defines product behavior and grading. Project_Guide.pdf defines minimum contracts and delivery evidence. VerdictAI_Codex_Guide.md defines sequencing and project-specific interpretations. The PDFs are six and eight pages respectively and were reviewed in full.

1. Bootstrap a browser shell and verify an HTTP response. Publish and protect main, then branch dev from the bootstrap. Keep feature commits on task branches linked to GitHub issues and PRs. Request actual teammate reviews, stage an intentional merge conflict and record the resolution. Open the final dev-to-main PR for the team after verification.
2. Define shared versioned contracts and implement M11 first so the thin slice uses the real verdict rules. Verify hard gate order, threshold edges, challenge, sensitivity and what-if using the worked example. Deliver registration, profile, validation, history and traces with explicit development evidence. Deploy this path to Kubernetes as soon as a cluster is accessible.
3. Add tool egress, scouts, ingestion, RAG and trends. Verify terms and robots before enabling each connector. Collect a reproducible snapshot of at least 1,500 deduplicated cards from three sources. Evaluate hybrid search on at least 20 human-authored queries.
4. Complete Discover and Validate, including bounded parallel scoring, approval, clarification, claim checking, live traces, version comparison and ranked Discover. Verify all ten flows with user-facing evidence.
5. Prepare the hosted-model-labelled dataset, obtain human review, prevent idea-level leakage, train and publish the adapter, and compare base, tuned and hosted scores. Tune M11 on a separate human-labelled set and run the behavior, replay and drift evaluation.
6. Run Actions and Jenkins on the actual repository. Verify Kubernetes deployment, routing policies, rollout and rollback, and measure resource requests and limits. Capture required screenshots, complete the report and reconcile contribution records with Git history.

## Workspace and delivery dependencies

- GitHub HTTPS failed before bootstrap. The repository refs, access and protection state are unverified. Before publishing, check the actual remote history and preserve any existing commits.
- Git initialized an empty workspace repository but could not create its index lock under the read-only .git path. Local commits use a separate Git directory at var/git-history with the same work tree. The original Git metadata is left intact. Create a portable bundle for transferring the local history.
- Docker is installed but its Windows daemon pipe is unavailable. The Kubernetes config is inaccessible and Minikube could not inspect its Docker host. Cluster and pipeline evidence requires an accessible environment.
- Two real students own peer approvals, labelling, contribution records and signatures. Hosted scoring credentials, GPU training, artifact publication and Jenkins/registry access require real infrastructure. Record results only after execution.

## Decisions for the first slice

- Use Python/FastAPI and a browser-native UI. Keep M11 pure and called through the same JSON contract when deployed independently.
- Treat profile hours as per person, multiplied by weeks and team size. Treat the effort estimate as total person-hours.
- Apply the flowchart with hard gates in order. A passed gate does not override a prior failure. After confidence, scores below T_no are NO-GO. A GO-range score with a floor breach is PIVOT. Learning has no floor. Use the least-confident dimension for the score perturbation, with contract dimension order as the tie-break.
- Assign Learning to the Feasibility scorer when the four-agent validation path is integrated.

## Local checkpoint and Git handoff

The portable VerdictAI-dev.bundle contains the bootstrap main, local dev and the task branches. It can be opened with `git clone --branch dev VerdictAI-dev.bundle <new-directory>`. The course PDFs and supplied Codex guide remain in the source workspace. The bundle contains implementation files and the authored project documentation.

The local task branches were integrated into dev without remote PRs. Once GitHub is reachable, verify remote refs and access first. For an empty remote, publish the bootstrap main, protect it, then establish remote dev. Recreate reviewable task PRs from the saved task branches and record the actual teammate reviews. Preserve remote history if refs already exist.

## Remaining completion to-do

Start with one verified release and test environment. Product hardening and source approval can proceed in parallel. The approved corpus supplies the retrieval and model datasets, which are required for final evaluation and report results. Keep the [requirements checklist](requirements-checklist.md) and [evidence register](evidence-register.md) current as tasks close.

### P0 · Establish a repeatable release

- [ ] **Verify GitHub and branch rules (M14).** Confirm the intended dev SHA is on GitHub and main requires a PR, teammate approval and the PR quality gate. Record the PR and rule evidence. This requires GitHub access and the repository owner's permissions.
- [ ] **Run the PR and Compose gates (M2, M14).** Run Actions against the reviewed commit. Verify a passing run and a controlled failing run. The passing run must build and scan all catalogued images, validate manifests and complete the PostgreSQL-backed smoke flow. Confirm Redis cache hits and invalidation using a changed corpus revision or rule configuration.
- [ ] **Run Jenkins delivery on the isolated test cluster (M14).** Configure the registry, Jenkins credentials, Kubernetes access, ingress, CNI and Metrics Server. Record a successful deployment and a failed rehearsal that restores the previous SHA. Confirm the nightly Job evaluates the deployed SHA and archives its result.
- [ ] **Verify cluster controls (M5, M14).** Record running workloads, ingress access, rolling updates, rollback, HPA metrics and resource usage under representative load. Run the same external probe from M5 and a non-M5 pod, then record the results and update resource requests and limits from the measurements.

### P1 · Close product and corpus gaps

- [ ] **Prevent mixed-version UI/API failures (U1–U10, M1, M14).** Extend the release smoke test to exercise Discover, metrics and validation with the current request schema. Verify those calls through the browser on the same deployed address. Reproduce the old 405, 404 and 422 errors against the stale backend and confirm the matched release avoids all three.
- [ ] **Verify the approval boundary and live activity (U3, U4, M3, M12, M13).** The current approval prompt covers hosted scoring fallback. Implement and test the course's separately budgeted deep-search approval if that action can exceed the run budget. Verify approve and decline paths, persisted decisions, live agent/tool progress and spend, and reuse of unchanged evidence or scores on resumed and revised runs.
- [ ] **Verify source policies and collect the corpus (M4–M6i).** Confirm terms, robots, allowed fields, quotas and public-only credentials before enabling each of three sources. Run scheduled and on-demand scouting, retain a reproducible snapshot of at least 1,500 deduplicated cards, and record per-source counts, freshness, exclusions and a repeat-ingestion check.
- [ ] **Verify storage and retrieval against course contracts (M6, M6i).** Check the current SQLite-backed card and vector snapshot against the Guide's PostgreSQL card storage and persistent vector-store requirements. Close any gap, then run at least 20 human-authored relevance queries against the approved corpus. Record the metric, baseline and a CI regression threshold.
- [ ] **Verify Discover and validation with live evidence (U2, U5–U10, M7–M12).** Capture real niche trends and gaps, ranked ideas, six grounded scores, evidence links, Challenge defense and removal, What-if version 2, version comparison and explicit thin-evidence abstention. Confirm Discovery's bounded debate drops a proposal when an evidence-backed objection defeats it.

### P2 · Train and evaluate with human-reviewed data

- [ ] **Prepare scorer and verdict datasets (M10t, M11).** Assign idea-level splits. Retain at least 300 usable training examples after splitting, a separate validation split and at least 60 human-checked test examples. Record the students who reviewed the labels. Keep the independent verdict-tuning set out of scorer training and include GO, NO-GO, borderline and thin-evidence examples.
- [ ] **Train and serve the scoring model (M9, M10, M10t).** Run LoRA on the pinned 1B–3B base model, record settings and validation loss, publish the merged model and load it into the test runtime. Verify all four scorer groups, six dimensions, valid citations, retries and approved fallback with the live setup.
- [ ] **Measure scoring and tune M11 (M10t, M11).** Compare base, tuned and hosted scoring on the same reviewed examples and document one case where fine-tuning failed to help. Report before/after verdict confusion matrices and the count of predicted GO on human NO-GO. Version and deploy the reviewed policy.
- [ ] **Run the final AgenticOps evaluation (M13).** Attach the live trace and dashboard, drift output and nightly evaluation result. Include the measured corpus/model results and recorded failure cases for malformed scorer JSON, timeouts, empty sources and poisoned evidence.

### P3 · Finish the graded submission

- [ ] **Complete the team Git evidence.** Link one issue per task to its PR, record both students' substantive commits and cross-reviews, and document the intentional merge conflict and its resolution. Reconcile contributions with Git history, update the AI-usage log and have both students sign the contribution table.
- [ ] **Finalize the report and screenshots.** Replace pending statements in the report draft with verified measurements, keep the report at most ten pages excluding screenshots, and attach the evidence register's screenshots with captions and their commit or run IDs.
- [ ] **Open the final dev-to-main PR.** Verify the final SHA, required checks, reviewer access and fresh-checkout instructions. Prepare the repository URL, report, screenshots, records and signed contribution table for the students' GCR submission.
