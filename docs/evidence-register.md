# Submission evidence register

Record the actual commit SHA, PR, Jenkins build or Kubernetes Job with each captured screenshot. Use one file per row or a single labelled composite. The captions below describe the planned capture points. Add the observed result once the evidence exists.

| Evidence | Capture point and caption | Status |
| --- | --- | --- |
| Branch protection | Main requires a pull request, teammate approval and the PR quality gate. | API readback confirms one approval, the GitHub Actions gate, enforcement for admins, and disabled force pushes and deletion. Screenshot pending. |
| Reviewed PR | Linked issue and reviewed task branch with all required Actions checks. | [Collector PR 2](https://github.com/daniyalalii/VerdictAI/pull/2) merged into dev. [Authentication PR 5](https://github.com/daniyalalii/VerdictAI/pull/5) links [issue 4](https://github.com/daniyalalii/VerdictAI/issues/4) and passed [Actions](https://github.com/daniyalalii/VerdictAI/actions/runs/47515378488). Teammate review pending. |
| Intentional conflict | Task PR shows the two conflicting edits and the resolved result. | Awaiting team exercise |
| Actions green | A PR passes unit, UI, retrieval, image, schema and integration checks. | [Green Trixie run](https://github.com/daniyalalii/VerdictAI/actions/runs/47507439858) passed the full workflow at `0f29e1c`. Screenshot pending. |
| Actions failure | A PR check fails and blocks the quality gate. | [Disposable PR run](https://github.com/daniyalalii/VerdictAI/actions/runs/47504984870) shows the deliberate pytest assertion failure and failed gate. Screenshot pending. |
| Jenkins green | Full SHA builds, publishes, rolls out, passes smoke and archives evaluation. | [Working-tree build 1](evidence/jenkins-working-tree-build-1.json) published all 16 images and passed rollout, smoke and evaluation at `0f29e1c` with three local deployment files. Reviewed Git revision and screenshots pending. |
| Jenkins failure | A controlled rehearsal fails and Jenkins blocks promotion or restores the preceding release. | [Build 5](evidence/jenkins-local-build-5.json) failed at an unavailable registry and skipped deployment. The [missing-image rehearsal](evidence/jenkins-rollback-build-1.json) restored `0f29e1c` and passed smoke and deployed evaluation. Screenshot pending. |
| Jenkins nightly | The scheduled path evaluates the deployed image SHA and archives its result. | [Build 4](evidence/jenkins-local-build-4.json) ran Job `evaluation-20261205124938-3793` at `0f29e1c` and archived 11 passing synthetic checks. |
| Cluster workloads | Pods, Jobs and services are shown under idea-validator. | Local Calico release verified at `0f29e1c`. Job `evaluation-20261205125806-1834` passed after the startup-probe changes. Screenshot pending. |
| Rollout and rollback | The candidate and restored deployment revisions are identified by SHA. | Kubernetes rejected the missing image and kept the previous gateway ready. Jenkins restored `0f29e1c`, then passed smoke and evaluation Job `evaluation-20261205144531-8822`. Screenshot pending. [Jenkins rollback result](evidence/jenkins-rollback-build-1.json) |
| NetworkPolicy | The same public API target is reachable from M5 and blocked from the gateway. | The live Calico probe returned HTTP 200 from M5 and blocked the gateway. Screenshot pending. |
| Profile | Goal, available time, skills, interests and team size in one saved student profile. | Local HTTP smoke passed. Screenshot awaits an available browser session. |
| Discover | Ranked proposals show cited gaps and linked validation results. | Awaiting live corpus and browser |
| Search approval | An approval prompt shows the request ceiling and records the decision in the trace. | Two deployed synthetic runs declined a search estimated at up to 11 requests and zero provider cost. Both reused their original evidence. Approved search, hosted scoring and screenshots pending. [Approval traces](evidence/agentops-declined-search.json) |
| Verdict card | Four hard gates and six dimensions show citations, confidence and stability. | Awaiting browser |
| Challenge | The critic explains the supported quote or records the removed claim in a revision. | Awaiting browser |
| What-if | A hypothetical change is applied, resulting in a newly scored version 2 beside version 1. | Awaiting scored browser run |
| Thin evidence | The evidence gate explains what is missing and dimensions show abstentions. | Awaiting browser |
| Trace, dashboard and drift | Run ID, cost, latency, cache state and ingestion distribution change are visible. | The deployed synthetic runs captured six trace events and a 50% cache hit rate. [Account-scoped trace and metrics](evidence/agentops-local-release.json). Live corpus drift, hosted scoring and screenshots remain pending. |
| Retrieval evaluation | The public-corpus relevance gate identifies the snapshot, labels and metric values. | The 579-card GitHub pilot returned citations for six search smoke queries. The course coverage gate rejected the single-source pilot. Approved three-source snapshot, human-authored labels and baseline pending. |
| Fine-tuning comparison | Base, LoRA and hosted runs use the same human-checked test ideas and show one failure case. | Awaiting annotations and GPU artifact |
