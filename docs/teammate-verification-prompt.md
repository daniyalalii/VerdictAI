# Prompt for the teammate’s coding agent

Verify VerdictAI end to end in the workspace where the corpus was originally collected. Start by reading [PROJECT_COMPLETION.md](../PROJECT_COMPLETION.md), [REMAINING_WORK.md](../REMAINING_WORK.md), [docs/local-verification.md](local-verification.md), and [docs/evidence/public-corpus-clearance.md](evidence/public-corpus-clearance.md). Use the checklist as a guide and verify each result against the current environment.

The project records an import of 1,529 cards across three sources. It lists 1,509 Hacker News cards, 10 GitHub cards, and 10 Product Hunt cards. A separate restored cluster returned zero cards, and the standalone UI was tested with synthetic replay. First locate the original populated index.

## 1. Locate and verify the corpus

- Check the original Kubernetes context, namespace, PostgreSQL volume, and any local or shared exports.
- Query the knowledge base’s `/coverage` and `/revision` endpoints. Record the card count, source breakdown, and index revision. Compare the result with the recorded import.
- If the corpus exists and private transfer is permitted, export it from the environment connected to that index. Run `python -m jobs.ingestion.export_public var/public-snapshot --require-course-coverage`, verify the manifest and checksums, and share the export through the team’s authorized private storage. Follow the [export guide](evidence-sources.md#export-the-approved-corpus).
- If the corpus is missing or has fewer cards, report the storage locations checked and the actual counts. Preserve the existing databases. Keep credentials and restricted corpus files out of Git.

## 2. Test the UI against the recovered corpus

- Start the knowledge base with the recovered index and configure the gateway with `VERDICT_KB_URL`. Verify `/coverage` before opening the UI. See the [README](../README.md#import-and-search-a-snapshot) for local startup commands.
- In a browser, test registration, profile saving, Discover with a niche present in the corpus, and Validate with an idea grounded in that niche. Confirm that displayed citations resolve to source records.
- Test Challenge, What-if, History, Compare, Metrics, and thin-evidence behavior. Test live approvals and hosted scoring when the relevant source access and model are configured.
- Capture screenshots and record the checked-out commit, run IDs, corpus revision, and whether each result used collected evidence or synthetic replay. Use the [evidence register](evidence-register.md) for the capture list.

## 3. Verify code and completion evidence

- Run Ruff, mypy, pytest, the Node UI tests, the synthetic evaluation, and the Compose smoke checks for PostgreSQL, Redis, and the authenticated gateway. Check Kubernetes manifests and current Jenkins delivery evidence. Fix reproducible code failures on a separate branch and rerun the affected checks.
- Check for the frozen corpus, at least 20 human-reviewed retrieval queries, Recall@3 and MRR@5 results, reviewed scorer and calibration labels, GPU training output, model comparison, and submission evidence. Record the artifact path for each completed item.
- Record the clearance status for private evaluation, public redistribution, and model training. Treat draft labels as drafts and record missing artifacts, credentials, or reviews explicitly.

Finish with the tested commit, corpus location and counts, how to open the corpus-backed UI, what passed, what you fixed, and what still needs input. Keep fixes local until the project owner explicitly requests a commit or push.
