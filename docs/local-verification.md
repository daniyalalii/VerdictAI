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
