# Local verification

- The bootstrap shell and gateway page responded over loopback HTTP.
- The gateway used actual loopback requests to retrieve three fixture citations from M6 and call M11. The result passed the evidence gate and abstained because no scoring agent had evaluated the evidence.
- Ruff, mypy, 19 Python tests and three Node component tests passed. They cover engine rules, profile-dependent outcomes, account isolation, trace events, repeatable ingestion, filters and citation identity.
- The synthetic 21-query regression suite measured Recall@3 and MRR@5 of 1.0. The approved public corpus and human relevance assessment are pending.
- Compose configuration parsed and Kustomize rendered 18 Kubernetes objects. The deployment shell script passed syntax checking.
- The Docker daemon, Kubernetes credentials, GitHub HTTPS and browser automation were unavailable in this session. Container builds, PostgreSQL runtime, live rollout, browser screenshots and remote CI remain unverified.

## Completion checkpoint

- Ruff, mypy, 37 Python tests, and three Node component tests passed. Coverage includes the durable worker, Scout API replay, live-loopback gateway smoke, evidence-bounded Discover, clarification and approval, Challenge, What-if and trace replay.
- The nine synthetic release-evaluation checks passed, including malformed scorer JSON, poisoned content and an empty source. The 21-query retrieval regression retained Recall@3 and MRR@5 of 1.0.
- Kustomize rendered 54 base resources with 14 Deployments. Compose parsed with 16 image definitions in the shared build and scan catalog. The delivery, evaluator and egress-probe shell scripts passed syntax checks.
- The four-page report draft was rendered and its page count and extracted text were checked with PyPDF2.
- GitHub HTTPS still failed to connect on port 443. Docker's daemon pipe was unavailable and the Kubernetes configuration remained unreadable. Jenkins delivery, registry publication, protected branch checks, network-policy measurements and screenshots remain unverified.

## Browser contract, workflow and storage checkpoint

- The revised release smoke rejected the stale port 8000 backend. Both previews were restarted with their existing databases. The smoke then passed on ports 8000 and 8001 for account, profile, metrics, Validate and Discover.
- Ruff, mypy, 43 Python tests, four Node component tests and nine synthetic release checks passed. New checks cover action-specific search approval, incremental agent streaming, stable citation IDs after a legacy index copy, and the public evaluator's coverage and baseline rules.
- Compose configuration and 54 Kubernetes resources rendered. The new PostgreSQL retrieval smoke is configured in Compose CI. Docker, GitHub and Kubernetes remained unavailable from this session, so the PostgreSQL runtime and live delivery gates remain open.

## Redesigned workspace and corpus export checkpoint

- The redesigned Evaluate, Profile, History and Metrics views passed the HTML navigation checks and component tests. Both loopback previews passed the HTTP contract and authenticated smoke flow. No in-app browser session was available for visual inspection.
- Ruff, mypy, 44 Python tests, six Node UI tests and nine synthetic release checks passed. Snapshot export preserves citation IDs and excludes account data. Compose parsed and Kustomize rendered 54 resources.
- The Redis cache smoke is configured in the Compose PR job and needs a Docker-enabled runner. GitHub HTTPS and the Docker daemon were unreachable, Kubernetes credentials were unreadable, and PyTorch reported no available CUDA device.

## Release promotion and Discover checkpoint

- Ruff, mypy, 55 Python tests and six Node UI tests passed. The refreshed previews on ports 8000 and 8001 both passed the authenticated HTTP smoke. The updated report renders to four pages.
- The release rehearsal used the real deployment script with simulated `kubectl` responses. It verified promotion after smoke and evaluation, revision restoration on either failure, and scaling to zero on a failed initial release. Kustomize rendered 53 core resources, and the release script validated the separately managed CronJob against the simulated API.
- Recorded Discover checks verified rejection with independent evidence, preserved both citations in the trace and confirmed that rejection starts no child validation run. The synthetic release evaluator passed all 11 checks, including scorer timeout and duplicate rejection. Its 21 retrieval queries retained Recall@3 and MRR@5 of 1.0.

## Source collection and public retrieval checkpoint

- All 58 Python tests and six UI component tests passed, along with Ruff, mypy, 11 synthetic release checks and the authenticated HTTP smoke on port 8000. Recorded collection tests verify partial success, total failure, rejection of a mismatched response and stable card IDs on repeat ingestion.
- The public-corpus workflow step was run locally with a temporary synthetic set of 1,500 cards and 20 relevance queries. It passed against the measured baseline and rejected a stricter threshold. It also failed when the files were required but missing and allowed a checkout without files while the requirement was disabled.
- GitHub and the three source API hosts are unreachable over HTTPS from this workspace. The Docker service is stopped, the Kubernetes configuration is unreadable, CUDA is unavailable and the in-app Browser found no session. The corpus, hosted pipeline runs and screenshots remain pending.

## 5 December 2026 source policy checkpoint

- The GitHub dev ref resolved to `04183e3c06db558abcf76050927c976f0205ee9a`. The public branch endpoint reported main as protected with an empty required-check list. The Actions and PR endpoints initially returned zero runs and zero PRs.
- Live robots responses allowed the configured API paths. The existing Python parser denied Hacker News's allowed JSON feed. The updated collector matches those wildcard rules, enforces GitHub's public and authenticated search intervals and honors longer robots crawl delays.
- Ruff, mypy, 62 Python tests, six UI component tests, 11 synthetic release checks and the authenticated smoke against a clean local SQLite database passed. The synthetic 21-query retrieval regression measured Recall@3 and MRR@5 of 1.0. Kustomize rendered 53 resources.
- The Docker daemon was unavailable and the in-app Browser returned an empty session list. Live API collection, deployed browser checks and cluster runtime evidence remain open.

### Hosted delivery follow-up

- The collector task is tracked in [issue 1](https://github.com/daniyalalii/VerdictAI/issues/1) and [PR 2 into dev](https://github.com/daniyalalii/VerdictAI/pull/2). At head `3f4bd831ea3943bee784b7c8ded4e99ad3dec3b3`, the hosted test, manifest schema and Compose jobs passed. Compose exercised PostgreSQL ingestion, Redis worker cache behavior and the authenticated gateway smoke.
- The [image matrix and overall gate failed](https://github.com/daniyalalii/VerdictAI/actions/runs/47500170326) during job setup because GitHub could not resolve the old Trivy action reference. The local workflow now pins the signed [v0.36.0 release commit](https://github.com/aquasecurity/trivy-action/releases/tag/v0.36.0). Hosted verification of that update is pending.
- The [disposable draft PR](https://github.com/daniyalalii/VerdictAI/pull/3) adds one deliberate failing test in an isolated branch. Its [hosted run failed](https://github.com/daniyalalii/VerdictAI/actions/runs/47504984870). Keep the draft unmerged.
- Docker Desktop became reachable after startup. The existing Minikube profile reported its host and API server stopped.
- GitHub readback confirms that main requires one approval and the PR quality gate, including for admins. The check is bound to GitHub Actions. Force pushes and deletion are disabled.
- The [pinned-scanner run](https://github.com/daniyalalii/VerdictAI/actions/runs/47505323172) passed all 16 image builds. Trivy reported five critical Debian Bookworm findings per sampled image in SQLite, Perl and zlib. The scanner and overall gate failed as configured. The disposable test log separately confirms the deliberate pytest assertion fired.
- All 16 catalogued Python Dockerfiles move to Debian Trixie and apply current Debian package updates during runtime-image builds. The rebuilt tools image imports the application as UID 10001 and passed Trivy 0.70.0's local critical vulnerability scan. The full matrix remains a hosted check.
- The default Minikube profile has Kindnet, which does not enforce NetworkPolicy. A separate Kubernetes 1.34.1 profile named `verdictai-test` now responds. Its Calico, ingress and Metrics Server pods were still initializing at the first readiness check.
- The [hosted rerun](https://github.com/daniyalalii/VerdictAI/actions/runs/47507439858) passed every job at `0f29e1c0ba4ad8a1084c19698679623b82830824`. The isolated local Trixie Compose stack also passed the PostgreSQL evidence smoke, Redis cache smoke and authenticated gateway smoke. The local run used a longer startup probe window to accommodate the test host. The default Compose configuration passed in the hosted run.

## Local Kubernetes release rehearsal

- Recovered the isolated `verdictai-test` cluster after a Docker restart. The node's external API port changed, and kube-proxy lost DNS resolution for the control-plane name. Refreshing the kubeconfig, restoring local resolution against the verified node endpoint, and restarting Calico restored routing. The PostgreSQL image was loaded from the locally verified Compose image.
- At `0f29e1c0ba4ad8a1084c19698679623b82830824`, the deployment script rolled out all 13 application images. All 14 Deployments including Redis and the PostgreSQL StatefulSet were ready. The in-cluster gateway smoke passed, and Job `evaluation-20261205110516-221` passed all 11 synthetic checks. The release then created the `public-corpus` CronJob in its suspended state using the same SHA.
- The forwarded nginx ingress passed the authenticated smoke with Validate run `bb7d80803d644877865990454319b7c1` and Discover run `1b93ca537581423db094775e89dadd2c`. Running the egress probe against the same Hacker News robots URL returned HTTP 200 from M5 and a connection failure from the gateway.
- The isolated rollout rehearsal selected an intentionally absent gateway image. The candidate pod reached `ErrImagePull` while the previous gateway kept serving through ingress. `kubectl rollout undo` restored the original SHA at revision 3. The post-rollback smoke passed with Validate run `382a89b835ef481586352157af95da9d`.
- A repeated synthetic sample completed 18 Validate and Discover workflows across three prepared sessions in 51.6 seconds. Median end-to-end latency was 8.45 seconds and p95 was 10.16 seconds. The HPA scaled the gateway from one replica to three ready replicas with its existing 70% CPU target. A sample while two replicas were present measured the gateways at 74m/78 MiB and 63m/60 MiB, the orchestrator at 112m/83 MiB, and PostgreSQL at 222m/46 MiB. Requests and limits still need measurement with real corpus and model traffic.
- An earlier concurrent full smoke encountered HTTP 503 on registration, and an initial prepared-session sample encountered one ingress HTTP 502 on Discover while the gateway scaled. The repeated sample finished with zero workflow errors.

## Authentication and AgenticOps follow-up

- A later single ingress smoke reproduced the delegated authentication HTTP 503. The gateway now allows eight seconds for register and login, with a three-second deadline for identity lookups. The regression verifies the public gateway routes issue one request for each password operation. Ruff, mypy and 63 Python tests passed. A local patched gateway image passed the authenticated ingress smoke, then the cluster returned to the approved release. [Authentication PR](https://github.com/daniyalalii/VerdictAI/pull/5) · [Passing Actions run](https://github.com/daniyalalii/VerdictAI/actions/runs/47515378488)
- The deployed synthetic AgenticOps capture recorded two insufficient-evidence verdicts, six trace events, a 50% cache hit rate and zero spend. The temporary deep-search approval runs encountered a profile-service HTTP 503 before evidence capture. Their deployment settings were restored. [Trace and metrics](evidence/agentops-local-release.json)
- A local TLS registry authenticated successfully. The Jenkins service account could patch deployments in idea-validator and was denied the same operation in kube-system. Jenkins build 1 identified the missing Timestamper plugin during pipeline compilation. Installing it allowed the retry to start the Jenkinsfile's image build stage.
- Jenkins build 2 built and published all 16 images at `0f29e1c` and archived a passing synthetic delivery evaluation. The gateway rollout timed out. The pipeline restored the preceding deployment templates and then timed out verifying them. [Build result and evaluation](evidence/jenkins-local-build-2.json)
- Jenkins build 4 ran the nightly path with a timer trigger and evaluated deployed SHA `0f29e1c`. Kubernetes Job `evaluation-20261205124938-3793` completed and Jenkins archived 11 passing synthetic checks. [Nightly result](evidence/jenkins-local-build-4.json)
- The standalone preview passed HTTP smoke and the Portfolio replay with six scores, a weighted score of 70.5, a GO verdict and BORDERLINE stability for a two-person team. The same replay returned NO-GO for one person. The isolated cluster also passed authenticated ingress smoke at `0f29e1c`. Browser screenshots remain pending.
- In the standalone preview, Challenge created version 2 and Compare returned both immutable versions. A separate What-if run saved version 2 in History. Both revised runs returned insufficient evidence in the standalone preview, which has no approved corpus or model.
- Controlled Jenkins build 5 used an unavailable registry port. It built all 16 images and passed synthetic evaluation, then failed in Push and skipped Deploy and smoke test. [Controlled failure result](evidence/jenkins-local-build-5.json)
- PostgreSQL and the HTTP deployments received startup probes after kubelet restarted containers during slow initialization. The release script now waits for PostgreSQL and Redis before checking the app deployments. At `0f29e1c`, the local changes passed Kubernetes server validation, runtime rollout, the in-cluster smoke, Job `evaluation-20261205125806-1834` and ingress smoke. The public ingestion CronJob remained suspended. All 63 Python and six UI tests passed.
- Jenkins working-tree build 1 used published source `0f29e1c` and three local deployment files. It built and published all 16 images, completed rollout and HTTP smoke, and passed deployed Job `evaluation-20261205130648-6718`. The public ingestion schedule remained suspended. The evidence includes the local files' checksums. [Working-tree delivery](evidence/jenkins-working-tree-build-1.json)
- A fresh archive of authentication PR SHA `5ccf59704d641ad7674f4f746782b3c3c44335f4` started with a new SQLite database and the installed project dependencies. The authenticated HTTP smoke and all six UI component tests passed. This confirms that the PR can start independently of the development checkout and its data.
- The isolated Jenkins rollback rehearsal substituted an unavailable gateway tag. The candidate reached `ImagePullBackOff` while the prior gateway continued to respond through ingress. Jenkins restored `0f29e1c` and passed authenticated smoke and evaluation Job `evaluation-20261205144531-8822`. Jenkins reported failure for the candidate. The public ingestion schedule remained suspended. [Rollback result](evidence/jenkins-rollback-build-1.json)
- Two synthetic inputs on the deployed release paused for approval before public deep search. Each prompt recorded a ceiling of 11 requests and zero provider cost. Both declines were persisted, both runs reused their original evidence and completed as insufficient evidence, and the dashboard recorded two declines and no spend. [Approval and dashboard capture](evidence/agentops-declined-search.json)
