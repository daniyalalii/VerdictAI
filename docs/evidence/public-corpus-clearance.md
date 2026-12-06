# Public corpus source clearance record

Use one record per provider and retain the provider's written response with this evidence. API credentials grant access only; do not infer content reuse rights from a successful API request or a public token.

## Current official-terms review (6 December 2026)

This is a terms review, not provider permission or legal advice. The official texts change; verify them again at collection time.

- **GitHub:** Sections D.8 and H of the [current Terms of Service](https://docs.github.com/en/site-policy/github-terms/github-terms-of-service) describe public-repository access and lawful use, while API use remains subject to API terms and rate limits. Section D.9's access-reciprocity clause for Commercial AI Systems expressly excludes access solely for academic research. This supports considering a private, noncommercial academic metadata recheck without a blanket permission email; it is not blanket permission for individual repository fields, redistribution, or training. The original 5 December snapshot is absent. A distinct 6 December candidate recheck exists locally; all 579 records remain pending human relevance and use review and count as zero approved cards. See [recheck evidence](github-pilot-recheck-20261206.json).
- **Hacker News:** The official Firebase [API](https://github.com/HackerNews/API) documents item fields; the collector now uses the public [HN Search API powered by Algolia](https://hn.algolia.com/api), which documents `show_hn` tag filtering, title/story text and paging without an API key. The HN API repository's MIT license does not license authors' submissions. YC's current [Terms of Use](https://www.ycombinator.com/legal/) prohibit data mining/robots/similar extraction absent authorization and restrict copying/distribution/exploitation. The user has authorized private, noncommercial academic/prototype collection; this is a team attestation, not YC permission. Redistribution and training remain pending.
- **Product Hunt:** The [API docs](https://api.producthunt.com/v2/docs) define a public read scope and say API use must not be commercial by default; a token is required. The [site terms](https://www.producthunt.com/legal) grant other users access to public submissions as enabled by Product Hunt functionality, but do not clearly grant this project's corpus redistribution or model-training rights. Ask `hello@producthunt.com` whether this noncommercial academic project and each proposed use are permitted. The account owner must create the token in the Product Hunt dashboard and place it in the approved secret store.

The Gmail sender is not connected in this workspace. Drafts below are prepared locally; no permission request has been sent and no provider has approved a use.

## Team-provided collection authorization (6 December 2026)

The project owner supplied a Product Hunt public-read token and authorized private noncommercial academic/prototype collection of public Product Hunt and Hacker News Show HN records. The original token returned HTTP 401. On 6 December, the owner reported rotating it in the ignored local `.env`; the subsequent Product Hunt public API read returned HTTP 200 with no GraphQL errors. A controlled isolated-cluster import then received 10 cards from each source (Hacker News, GitHub, Product Hunt); 28 were added and 2 updated, yielding reported coverage of 1,529 cards (1,509 Hacker News, 10 GitHub, 10 Product Hunt). The cluster is no longer available in the current local Kubernetes context. For draft preparation, a separate local ignored SQLite index was freshly populated and contains 119 deduplicated cards (39 Hacker News, 40 GitHub, 40 Product Hunt); this is a review sample, not the frozen 1,500-card snapshot. API access is not provider permission. This records the team's attestation for **private internal collection/evaluation only**, not a provider reply, independent legal finding, or blanket permission to publish corpus content or train on submission text. Redistribution and training remain pending unless written clearance covers those uses. Do not copy the token into Git, logs, screenshots, or this record. See [Firebase first page](../evidence/hackernews-producthunt-first-import-20261206.json), [Algolia collection](../evidence/hackernews-algolia-dates-20261206.json), and the ignored [local sample report](../../var/review-draft-collection-report.json).

## Decision record

| Source | Contact / approver | Date | API access approved | Retain fields internally | Redistribute corpus | Use for model training | Restrictions / expiry | Evidence file |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| GitHub | Pending item-level reviewer | 6 December 2026 terms review and metadata recheck | Public metadata queried under API terms/rate limits; narrow noncommercial academic basis only | 579 candidates held locally; item review pending | Pending per-record license/field review | Pending per-record license/field review | Zero approved cards; current reported MIT identifier is not a substitute for review | github-pilot-recheck-20261206.json |
| Hacker News | User/project owner instruction; provider response not received | 6 December 2026 | User-authorized Algolia HN Search API collection for noncommercial academic/prototype work | 1,509 reported in isolated index; 39 in separate local sample | Pending | Pending | No provider reply or independent legal finding; no public corpus release or training under this entry | Firebase and Algolia collection evidence; ignored local sample report |
| Product Hunt | User/project owner supplied rotated token; provider response not received | 6 December 2026 | Public-read authentication succeeded (HTTP 200); access is not content-use permission | 10 reported in isolated index; 40 in separate local sample | Pending | Pending | Token is not a reuse license; no public corpus release or training under this entry | Token remains only in ignored `.env`; value excluded from evidence |

Do not mark a use approved unless the response identifies the covered fields, purpose, distribution audience, retention period, and any restrictions. Preserve a copy of the response and the terms/API version reviewed. If a source grants access but does not address one of these uses, leave that use pending.

## Request to Hacker News / Y Combinator

Send this terms question to `yclegal@ycombinator.com`. The API documentation lists `api@ycombinator.com` for API bugs; that address is not presented as the legal-approval channel.

> Subject: Permission to retain and evaluate public Show HN submission metadata and text
>
> We are working on VerdictAI, a course project that evaluates startup ideas using cited public evidence. We would like to use the official Hacker News Firebase API to collect public Show HN submissions. The requested fields are item title, text, timestamp, HN item URL, and the linked origin URL. We will exclude deleted and dead items and identify HN as the source.
>
> YC's current Terms of Use restrict data mining, robots, and similar data gathering absent authorization. Please confirm whether our proposed collection through the official Firebase API is permitted for this noncommercial academic project. If permitted, may we (1) retain Show HN title/text, timestamp, HN item URL and linked origin URL in a private evaluation corpus, (2) redistribute those fields in a public course repository/report, and (3) use the text as model-training input? Please state attribution, retention/deletion, rate, and other conditions, or the permitted fields/uses if only some are allowed.

## Request to Product Hunt

Send to `hello@producthunt.com` or the contact channel named in the current API documentation. Obtain the public-scope token separately from the account owner and place it only in the approved secret store.

> Subject: Public API access and content-use approval for a course evaluation corpus
>
> We are working on VerdictAI, a course project that evaluates startup ideas using cited public evidence. We would like to use the official Product Hunt API with public read scope. The requested fields are post name, tagline, description, public URL, and creation date. We will attribute Product Hunt and retain the public source URL.
>
> Please confirm whether this project and its intended use qualify under the API's commercial-use restriction, and whether we may (1) retain those fields in a private evaluation corpus, (2) redistribute them in a public course repository and report, and (3) use the retained launch text as input to train or fine-tune a model. Please state any attribution, retention/deletion, rate, or other conditions, and whether approval covers a public academic submission. If any use is not permitted, please identify the permitted fields and uses.

## GitHub item review

The original public GitHub pilot is not available in this checkout. A separate 6 December candidate snapshot is present under the gitignored `var/github-corpus-pilot-recheck-20261206/`; its digests and query counts are recorded in [the recheck evidence](github-pilot-recheck-20261206.json). Review all 579 candidate records before counting any. For each record, confirm public visibility, relevance to the chosen course niche, current license and license evidence, requested metadata fields, and whether redistribution and training are covered. Exclude records with missing, ambiguous, or incompatible rights. A GitHub API token must not be used to exceed rate limits.

## Activation checklist

- [x] Team-provided basis to collect for private academic/prototype evaluation is documented above; provider-specific terms and broader uses remain unresolved.
- [ ] A reviewer records field-by-field permissions for private retention, public redistribution, and training.
- [ ] The GitHub pilot's records are reviewed and eligible counts are recorded.
- [x] The Product Hunt token is stored in ignored local `.env` and authenticated successfully; value is never committed. Recreate/update the cluster secret when that isolated cluster is restored.
- [ ] The isolated Kubernetes context and certificates are restored and verified.
- [ ] Only approved sources are enabled in `verdict-tool-policy`.
- [ ] One-page imports, cursor preservation on partial failure, and zero-duplicate repeat imports are recorded before enabling the CronJob.
