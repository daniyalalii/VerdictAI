# Requirements and evidence

An item closes after its code, test and grading evidence are verified. Local test results do not establish external delivery or human work.

Use the [remaining completion to-do](implementation-plan.md#remaining-completion-to-do) for task order and acceptance checks.

| ID | Required behavior or artifact | Evidence |
| --- | --- | --- |
| U1 | Account, sign-in and editable profile used by runs | Local HTTP/API flow and saved snapshots tested in tests/test_validation_flow.py. Browser evidence pending. |
| U2 | Ranked Discover ideas with verdicts and reasons | Discover API and UI rank proposals from cited gaps. Recorded workflow tests verify saved child runs for surviving ideas and a traced rejection when independent evidence answers the gap. Public-corpus demonstration pending. |
| U3 | Live agent, tool and spend events | SSE trace and completion events verified in API tests. Loopback test confirms agents stream individually as they finish. Deployed browser evidence pending. |
| U4 | Estimated deep search and persisted approve/decline | Search and hosted scoring have independent approval prompts and limits. Local tests verify decline, resume, reuse and rejection of a crossed or repeated approval. Live provider verification pending. |
| U5 | Validate and clarify only outcome-changing inputs | Effort clarification is conditional on evidence adequacy. Tests verify stored answers and reuse of the evidence snapshot. |
| U6 | Verdict card, six scores, gates, weights, confidence and stability | Worked-example engine and browser rendering helpers tested. Live source citations and browser evidence pending. |
| U7 | Smallest feasible what-if and actual new version | Gateway proposes a labelled change and reruns the revised text as a new idea version. Verified with recorded scoring. |
| U8 | Critic defends or removes challenged claim | Extractive claim checking can defend a quote or abstain on the dimension in a new version. Verified with recorded scoring. |
| U9 | History, versions and six-dimension comparison | History and comparisons tested, including an immutable version 1 and recomputed version 2. |
| U10 | Explicit thin-evidence result with missing support | Local Validate returns the reason and six abstentions. Browser evidence pending. |
| M1 | Sole gateway, runtime routing, auth, limits and UI tests | Bootstrap HTTP smoke, local API tests and Node component tests passed. |
| M2 | Postgres migrations and layered state, versioned Redis TTL caching | SQLite tests and the hosted Compose integration passed. Hosted checks exercised PostgreSQL evidence ingestion, Redis retrieval and verdict cache reuse and invalidation, and the authenticated HTTP flow. [Compose job](https://github.com/daniyalalii/VerdictAI/actions/runs/47505323172/job/145628181524) |
| M3 | Bounded, resumable workflows with selective reruns and traces | Standalone worker claims the durable queue. Pauses store evidence and resume from persisted clarification or approval. HTTP timeouts bound tool calls, and expired claims fail without reissuing paid work. |
| M4 | Three compliant scouts, scheduled and on demand | Three official API adapters, scheduled ingestion and optional on-demand scouting. Recorded tests cover partial failures, cursor preservation and repeat ingestion. Live access and source-policy activation pending. |
| M5 | Sole external egress, sanitization, terms/robots, cache and rate limits | Internal fetch and hosted-scoring APIs, allow-list, robots, caching, throttling, sanitization and scoped HTTPS egress manifests. Live CNI and hosted provider checks pending. |
| M6 | Hybrid search, filters, reranker, freshness and 20-query gate | Hybrid search and filters tested. Synthetic gate passed. PR CI can rebuild the approved snapshot and require both retrieval metrics to meet the human-labelled baseline. Approved input and hosted Actions results pending. |
| M6i | Idempotent deduplication, chunks and 1,500-card snapshot | JSONL import, reruns and stable citation links tested. PostgreSQL now stores cards, source metadata and sparse vectors in Compose and Kubernetes. Scheduled import and the PostgreSQL smoke are configured. Live storage verification and the 1,500-card snapshot are pending. |
| M7 | Named niches, monthly trends and gaps | Analyst groups topical evidence by niche, counts dated mentions and launch signals and identifies attributed gaps. Production distribution pending. |
| M8 | Evidence-grounded, profile-fit ideas and three-round debate | Ideation evaluates up to three gap candidates against student fit and independent affirmative evidence, then submits survivors to Validate. Recorded tests verify rejection and retain both citations. |
| M9 | Four parallel scorers covering six dimensions, features and abstentions | Four parallel groups and six rubrics, with computed features, validated citations and abstention. Recorded tests verify concurrency and scorer behavior. Live model evidence pending. |
| M10 | Fine-tuned service, valid outputs, retry and hosted fallback | Scoring API validates JSON, prompt version and evidence IDs, retries once and can send approved fallback through M5. Optional offline GGUF import and runtime manifests are ready. Published weights and measured model evaluations pending. |
| M10t | 300 training examples, 60 human-checked evaluation examples, training and comparison | Candidate generation, hosted drafts, split/minimum validation, LoRA training and merge, and model comparison commands. Real examples, human review, GPU training and results pending. |
| M11 | Deterministic gates, weighted scores, thresholds, challenge, sensitivity and what-if | tests/test_verdict.py verifies calculation, boundaries, gate order, support checks, objections, sensitivity and proposal selection. Recorded workflow tests cover applying a change through a versioned run. Human tuning and live evaluation are pending. |
| M12 | Claim critic, injection defenses, input and approval checks | Extractive claim checks, instruction filtering and approval enforcement tested. The critic is conservative with paraphrases. |
| M13 | Traces, replay, budgets, registries, evaluation, drift and dashboard | Structured traces to stdout, database and M13 volume, redacted M11 replay, account-scoped metrics dashboard, ingestion drift calculations and 11 synthetic nightly checks, including timeout and abstention. Live screenshots and measured model/corpus evaluations pending. |
| M14 | GitHub protections/PRs, Actions/Jenkins, per-module images, Kubernetes | GitHub requires one approval and the Actions quality gate on main. Hosted tests, 16 image builds, manifest schema validation and Compose integration passed. The critical image scans still block the green gate. Script tests verify promotion and rollback against simulated Kubernetes responses. Jenkins delivery and live cluster measurements remain pending. [Actions run](https://github.com/daniyalalii/VerdictAI/actions/runs/47505323172) |
| Submission | Accessible repository, fresh setup, linked issues/PRs and intentional conflict | Pending |
| Submission | Report PDF up to ten pages excluding screenshots | Four-page report draft in docs/VerdictAI_Report.pdf. Real measured results and evidence still to attach. |
| Submission | Passing/failing CI and Jenkins, cluster, runtime and evaluation screenshots with captions | Evidence register lists capture points and the expected provenance. Live screenshots pending. |
| Submission | At least three design records and AI-usage log | Three draft records in docs/decisions and usage log in docs/ai-usage.md. Student review pending. |
| Submission | Signed contribution table matching history | Pending |
