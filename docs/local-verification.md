# Local verification

- The bootstrap shell and gateway page responded over loopback HTTP.
- The gateway used actual loopback requests to retrieve three fixture citations from M6 and call M11. The result passed the evidence gate and abstained because no scoring agent had evaluated the evidence.
- Ruff, mypy, 19 Python tests and three Node component tests passed. They cover engine rules, profile-dependent outcomes, account isolation, trace events, repeatable ingestion, filters and citation identity.
- The synthetic 21-query regression suite measured Recall@3 and MRR@5 of 1.0. The approved public corpus and human relevance assessment are pending.
- Compose configuration parsed and Kustomize rendered 18 Kubernetes objects. The deployment shell script passed syntax checking.
- The Docker daemon, Kubernetes credentials, GitHub HTTPS and browser automation were unavailable in this session. Container builds, PostgreSQL runtime, live rollout, browser screenshots and remote CI remain unverified.
