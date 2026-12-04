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

## Completion checkpoints

1. Make the PR gate exercise the PostgreSQL-backed Compose path, validate all Kubernetes objects, and build and scan every catalogued image. Have Jenkins verify the image set, deploy the candidate, smoke it and roll back on failure. Run the deployed evaluation Job nightly.
2. Connect the scoring contracts to M9 and M10, pin rubrics and prompts, and enforce evidence, timeout and budget rules. Add explicit replay checks for malformed or unsupported model output.
3. Complete the measured workflows, public-evidence connectors and approved data ingestion. Verify Discover, validation, clarification, approval, challenge and saved revisions through their public routes.
4. Run the required remote and human verification from the course checklist. Attach actual run IDs, PRs, metrics and screenshots to evidence.
