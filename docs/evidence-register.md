# Submission evidence register

Record the actual commit SHA, PR, Jenkins build or Kubernetes Job with each captured screenshot. Use one file per row or a single labelled composite. The captions below describe the planned capture points. Add the observed result once the evidence exists.

| Evidence | Capture point and caption | Status |
| --- | --- | --- |
| Branch protection | Main requires a pull request, teammate approval and the PR quality gate. | API readback confirms one approval, the GitHub Actions gate, enforcement for admins, and disabled force pushes and deletion. Screenshot pending. |
| Reviewed PR | Linked issue and reviewed task branch with all required Actions checks. | [Collector PR 2](https://github.com/daniyalalii/VerdictAI/pull/2) links [issue 1](https://github.com/daniyalalii/VerdictAI/issues/1). Teammate review pending. |
| Intentional conflict | Task PR shows the two conflicting edits and the resolved result. | Awaiting team exercise |
| Actions green | A PR passes unit, UI, retrieval, image, schema and integration checks. | [Pinned-scanner run](https://github.com/daniyalalii/VerdictAI/actions/runs/47505323172) passed tests, schema, Compose and all image builds. The critical-image scans failed. |
| Actions failure | A PR check fails and blocks the quality gate. | [Disposable PR run](https://github.com/daniyalalii/VerdictAI/actions/runs/47504984870) shows the deliberate pytest assertion failure and failed gate. Screenshot pending. |
| Jenkins green | Full SHA builds, publishes, rolls out, passes smoke and archives evaluation. | Awaiting test registry and cluster |
| Jenkins failure | A controlled rehearsal fails and Jenkins blocks promotion or restores the preceding release. | Awaiting Jenkins rehearsal |
| Cluster workloads | Pods, Jobs and services are shown under idea-validator. | Awaiting cluster |
| Rollout and rollback | The candidate and restored deployment revisions are identified by SHA. | Awaiting cluster |
| NetworkPolicy | The same public API target is reachable from M5 and blocked from the gateway. | Awaiting CNI verification |
| Profile | Goal, available time, skills, interests and team size in one saved student profile. | Local HTTP smoke passed. Screenshot awaits an available browser session. |
| Discover | Ranked proposals show cited gaps and linked validation results. | Awaiting live corpus and browser |
| Verdict card | Four hard gates and six dimensions show citations, confidence and stability. | Awaiting browser |
| Challenge | The critic explains the supported quote or records the removed claim in a revision. | Awaiting browser |
| What-if | A hypothetical change is applied, resulting in a newly scored version 2 beside version 1. | Awaiting scored browser run |
| Thin evidence | The evidence gate explains what is missing and dimensions show abstentions. | Awaiting browser |
| Trace, dashboard and drift | Run ID, cost, latency, cache state and ingestion distribution change are visible. | Awaiting deployed run |
| Retrieval evaluation | The public-corpus relevance gate identifies the snapshot, labels and metric values. | PR workflow prepared. Awaiting approved cards, human-authored labels and baseline. |
| Fine-tuning comparison | Base, LoRA and hosted runs use the same human-checked test ideas and show one failure case. | Awaiting annotations and GPU artifact |
