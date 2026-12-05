# Public corpus source clearance record

Use one record per provider and retain the provider's written response with this evidence. API credentials grant access only; do not infer content reuse rights from a successful API request or a public token.

## Decision record

| Source | Contact / approver | Date | API access approved | Retain fields internally | Redistribute corpus | Use for model training | Restrictions / expiry | Evidence file |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| GitHub | Pending | Pending | Public REST API; recheck terms and rate limits at collection time | Pending item-level review | Pending item-level review | Pending item-level review | Repository license and contributor rights must be checked per record | Pending |
| Hacker News | Pending | Pending | Public Firebase API; API access does not establish reuse rights | Pending written confirmation | Pending written confirmation | Pending written confirmation | Show HN title/text requested; exclude deleted/dead items; confirm any attribution, retention, removal, and training conditions | Pending |
| Product Hunt | Pending | Pending | Public read token required | Pending written confirmation | Pending written confirmation | Pending written confirmation | Post name, tagline, description, URL, and date requested; confirm commercial-use status and any attribution, retention, removal, and training conditions | Pending |

Do not mark a use approved unless the response identifies the covered fields, purpose, distribution audience, retention period, and any restrictions. Preserve a copy of the response and the terms/API version reviewed. If a source grants access but does not address one of these uses, leave that use pending.

## Request to Hacker News / Y Combinator

Send to the appropriate YC contact (the official API documentation lists `api@ycombinator.com`; the YC Terms of Use list `yclegal@ycombinator.com` for terms questions).

> Subject: Permission to retain and evaluate public Show HN submission metadata and text
>
> We are working on VerdictAI, a course project that evaluates startup ideas using cited public evidence. We would like to use the official Hacker News Firebase API to collect public Show HN submissions. The requested fields are item title, text, timestamp, HN item URL, and the linked origin URL. We will exclude deleted and dead items and identify HN as the source.
>
> Please confirm whether we may (1) retain those fields in a private evaluation corpus, (2) redistribute the fields in a public course repository and report, and (3) use the retained text as input to train or fine-tune a model. Please state any attribution, retention/deletion, rate, or other conditions. If any of these uses is not permitted, please identify the permitted fields and uses. A public API response alone will not be treated as permission for these uses.

## Request to Product Hunt

Send to `hello@producthunt.com` or the contact channel named in the current API documentation. Obtain the public-scope token separately from the account owner and place it only in the approved secret store.

> Subject: Public API access and content-use approval for a course evaluation corpus
>
> We are working on VerdictAI, a course project that evaluates startup ideas using cited public evidence. We would like to use the official Product Hunt API with public read scope. The requested fields are post name, tagline, description, public URL, and creation date. We will attribute Product Hunt and retain the public source URL.
>
> Please confirm whether this project and its intended use qualify under the API's commercial-use restriction, and whether we may (1) retain those fields in a private evaluation corpus, (2) redistribute them in a public course repository and report, and (3) use the retained launch text as input to train or fine-tune a model. Please state any attribution, retention/deletion, rate, or other conditions, and whether approval covers a public academic submission. If any use is not permitted, please identify the permitted fields and uses.

## GitHub item review

The public GitHub pilot is not available in this checkout (`var/` is gitignored and absent). Restore the original pilot snapshot and review the 579 records before counting them. For each record, confirm public visibility, relevance to the chosen course niche, the repository's current license and license evidence, requested metadata fields, and whether redistribution and training are covered. Exclude records with missing, ambiguous, or incompatible rights. A GitHub API token must not be used to exceed rate limits.

## Activation checklist

- [ ] Provider response or other documented rights basis is stored in this directory.
- [ ] A reviewer records field-by-field permissions for private retention, public redistribution, and training.
- [ ] The GitHub pilot's records are reviewed and eligible counts are recorded.
- [ ] The Product Hunt public-read token is stored in `verdict-tool-credentials`; its value is never committed.
- [ ] The isolated Kubernetes context and certificates are restored and verified.
- [ ] Only approved sources are enabled in `verdict-tool-policy`.
- [ ] One-page imports, cursor preservation on partial failure, and zero-duplicate repeat imports are recorded before enabling the CronJob.
