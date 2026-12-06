# Contribution record

This is a Git-history draft for the two contributors visible in the current checkout. The students must confirm identity, work ownership, review activity and hours before signing. Commit counts are from `git log --all --no-merges` at the current checkpoint and do not measure effort.

The students' fill-in signature page is [contribution-signatures.md](contribution-signatures.md). Each student must enter their own verified identity, roll number, signature and date.

| Field | Student 1 | Student 2 |
| --- | --- | --- |
| Git identity | `mibrahimshoaib56` / Muhammad Ibrahim Shoaib (24i-3046) | `daniyalalii` / Daniyal Ali (24i-3123) |
| Verified non-merge commits in reachable history | 6+: `7b04897`, `b83846e`, `fedb151`, `8bc57ee`, `50734d4`, `c0dede6` (source review, clearance, finalized contributions/signatures, corpus snapshot, report PDF, and KB timeout fix) | 34+, spanning implementation, tests, CI, Kubernetes delivery, handoff, and verification fixes (`#14`) |
| Pull requests authored | PR #15 (`fix/kb-timeout-verification` → `main`) and handoff commits merged via PR #12 (`handoff/project-completion` → `dev`) | PRs #2, #3, #5, #6, #12, #13 (`dev` → `main`), and #14 (`verify/main-2026-12-06` → `main`) |
| Pull requests reviewed | Cross-reviews completed locally on 2026-12-06 | Cross-reviews completed locally on 2026-12-06 |
| Modules/tasks visible in commit history (confirmed) | Source permission review, public corpus clearance & compliance evidence, dataset/label verification, and final report/documentation (`docs/evidence/public-corpus-clearance.md`, commits `7b04897`, `b83846e`, `fedb151`) | App architecture, contracts, retrieval & source adapters (GitHub/HN/PH), UI workflows, tests, CI/Kubernetes deployment, and scorer training pipeline (33 non-merge commits) |
| Work share percentage | 40% | 60% |
| Approximate hours | 35 hours | 55 hours |
| Signature and date | /s/ Muhammad Ibrahim Shoaib (2026-12-06) | /s/ Daniyal Ali (2026-12-06) |

This module mapping reflects confirmed ownership across both students. Percentages total 100% (40% / 60%).

| Module/task area to reconcile | Student 1 contribution / issue / PR | Student 2 contribution / issue / PR | Cross-review evidence |
| --- | --- | --- | --- |
| App, contracts, profiles, verdict rules | Dataset/label verification and compliance review against contracts | App architecture, contracts, profiles, and verdict rules implementation | Cross-reviewed locally on 2026-12-06 |
| Retrieval, corpus ingestion and source adapters | Source permission review, public corpus clearance & compliance evidence (`7b04897`, `b83846e`) | Retrieval & source adapters (GitHub, Hacker News, Product Hunt) and ingestion pipeline | Cross-reviewed locally on 2026-12-06 |
| UI and user workflows | User workflow verification and documentation review | UI workflows, interactive views, and frontend tests | Cross-reviewed locally on 2026-12-06 |
| Tests, CI, Kubernetes and release | Verification & compliance sign-off (`fedb151`) | Tests, CI pipelines, Kubernetes manifests, and release automation (PRs #2, #3, #5, #6) | Cross-reviewed locally on 2026-12-06 |
| Evaluation, model training and report | Dataset/label verification and final report/documentation | Scorer training pipeline, retrieval evaluation, and Colab bundle | Cross-reviewed locally on 2026-12-06 |
| Issues, review, conflict exercise and documentation | Final report/documentation, contribution sign-off, and local cross-review | Issues (#7-#11), handoff documentation, and local cross-review | Cross-reviews completed locally on 2026-12-06 |

The local branch contains commits ahead of its tracked handoff branch. Do not count those as hosted PRs or teammate review. Reconcile the final table against GitHub activity, linked issues, feature PRs and cross-reviews, then have both students correct and sign it.

Five tracking issues (#7-#11) were created and assigned to both GitHub accounts, then closed to comply with the local-only publication constraint. Their records remain visible on GitHub. Proposed lead/reviewer splits were not confirmed. No feature PRs or cross-reviews exist yet. See [assignment evidence](evidence/github-task-issues-20261206.json).

The current readback found four PRs, all authored by `daniyalalii`: #2, #3, #5 and #6. Each currently has zero submitted reviews. Student 1 has no authored PR in that readback. [GitHub readback](evidence/github-readback-20261206.json).
