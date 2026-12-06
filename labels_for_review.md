# Label review export

`labels_for_review.csv` currently contains only its header. No auto-generated scorer or verdict-calibration labels were present in this workspace (`var/` contains only the GitHub metadata candidate review files). Do not treat an empty export as labeled data. After authorized candidate drafting/calibration data are generated, export rows with the source record, draft label, citation/evidence IDs, and then have a human fill `human_verified`, `reviewer`, and `notes`.

The 20-row retrieval starter is `eval/retrieval/query_template.jsonl`. Replace every placeholder with a distinct human-authored query, set `author`, and populate `relevant_urls` with URLs from the frozen approved snapshot. It is intentionally incomplete and cannot yet be scored by the evaluator.
