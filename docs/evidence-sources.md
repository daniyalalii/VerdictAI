# Candidate source checks

Use official APIs for public project metadata and keep only the text and identifiers needed for idea cards. Store the original public URL and independent origin with each evidence item.

| Candidate | Reviewed | Activation still needed |
| --- | --- | --- |
| Hacker News | The collector uses the public HN Search API powered by Algolia: `search_by_date` filtered by the `show_hn` tag and the requested niche, with a 750 ms minimum between calls. It keeps title, story text, date, HN item URL and linked origin URL. The Firebase API remains documented by HN but its live Show HN feed is much smaller. [HN Search API](https://hn.algolia.com/api) [Official Firebase API](https://github.com/HackerNews/API) [YC terms](https://www.ycombinator.com/legal/#tou) | Team authorization covers private academic/prototype collection. Public redistribution and training remain pending; HN submissions remain authors' content. |
| GitHub | Repository search documents 10 requests per minute without authentication and 30 with authentication, subject to other limits. The adapter keeps selected public repository metadata. GitHub's user grant describes using content through GitHub and identifies additional rights under a repository's licence. [Search limits](https://docs.github.com/en/rest/search/search#rate-limit) [User-generated content](https://docs.github.com/en/site-policy/github-terms/github-terms-of-service#d-user-generated-content) [API terms](https://docs.github.com/en/site-policy/github-terms/github-terms-of-service#h-api-terms) | Verify the selected records' retention, redistribution and training rights, including any applicable repository licences. |
| Product Hunt | The API requires a token, offers public read access, reserves fair-use rate limits and restricts commercial use without approval. The adapter queries public post names, taglines, descriptions, dates and URLs. [API documentation](https://api.producthunt.com/v2/docs) [Terms of Service](https://www.producthunt.com/legal) | Obtain a public-scope token and confirm retention, redistribution and training rights for the selected fields. |

M5 has allow-listed official API adapters for these sources. It uses Protego for wildcard and end-anchor matching, applies a per-source interval and backoff, refuses redirects, strips HTML instructions and retains the public citation URL. GitHub repository search is paced at six seconds between unauthenticated requests and two seconds between authenticated requests, or longer when robots sets a crawl delay.

The 5 December check observed Hacker News Firebase HTTP 200, GitHub API HTTP 404 and Product Hunt API HTTP 200. On 6 December the deployed collection environment reached `https://hn.algolia.com/api/v1/search_by_date` (HTTP 200); `https://hn.algolia.com/robots.txt` returned HTTP 404, meaning no robots file was published there, not a grant of reuse rights. Product Hunt's GraphQL API returned HTTP 401 for the supplied token. Recheck at collection time. [HN Search API docs](https://hn.algolia.com/api) · [HN Search robots](https://hn.algolia.com/robots.txt) · [GitHub API robots](https://api.github.com/robots.txt) · [Product Hunt API robots](https://api.producthunt.com/robots.txt)

To enable a verified source on the cluster, add its name to VERDICT_SCOUT_SOURCES in verdict-tool-policy and configure any public API token through verdict-tool-credentials. Restart the tools Deployment after settings change. Unsuspend the public-corpus CronJob after verifying the policies and public-data authorization. It fetches through M4 and M5 and advances a persistent per-source cursor after ingestion.

For a one-page rehearsal, run the following in the ingestion environment against an enabled source. Use a dedicated cursor file for the rehearsal and the approved evidence store for the index.

```sh
python -m jobs.ingestion.scout --source hackernews --niche devtools --cursors var/rehearsal-cursors.json
```

The report identifies complete, partial and failed collections. A total source failure makes the Job fail and leaves the index and cursors untouched. A partial collection saves successful pages and keeps failed sources at their previous cursors for the next run. Capture the coverage report and repeat the page with a separate fresh cursor file to check that it adds zero duplicate cards.

For optional on-demand deep search, set VERDICT_DEEP_SEARCH_ENABLED to 1 and VERDICT_SCOUT_URL to http://scouts:8000 in the verdict-gateway-options ConfigMap, then restart the gateway and orchestrator deployments. In Compose, set the same values in .env before starting the services. The Validate form offers a broader search when enabled. Thin evidence triggers a prompt with a zero provider-cost estimate and a ceiling of 11 external requests. Declining keeps the original evidence. Hosted scoring has a separate approval.

GitHub public API access is subject to its Terms of Service and API Terms. Inspect licensing and retention permissions before redistributing a snapshot or using it for model training. [GitHub Terms of Service](https://docs.github.com/en/site-policy/github-terms/github-terms-of-service)

### Permission review refreshed 5 December 2026

The API and robots checks below establish which public endpoints can be queried; they do not, by themselves, grant rights to retain, redistribute or train on returned content. The 5 December 2026 recheck from the local review environment returned Hacker News Firebase robots HTTP 200 (JSON item/feed paths allowed; other paths disallowed), GitHub API robots HTTP 404 (no robots policy published at that URL), and Product Hunt API robots HTTP 200 (no rule matched the GraphQL API path). Repeat these checks immediately before collection. A 404 is recorded as “no robots file,” not as permission.

| Source | Public fields requested by the adapter | Retention, redistribution and training status |
| --- | --- | --- |
| GitHub | Public repository name, description, HTML URL, creation date and validated topic tags. Private repositories are excluded. | Review the license and relevance of every retained repository. The GitHub API terms govern access, while rights in descriptions and other repository content depend on the applicable repository license and the rights of its contributors. The API's public-access terms do not establish that every selected record can be redistributed or used for training. Keep the 579-record pilot excluded until its actual snapshot is available for item-level review. |
| Hacker News Show HN | Public Show HN item title and text, item timestamp, item URL, and the linked origin URL. Deleted and dead items are skipped. | The official Firebase API documents the data fields and currently says there is no rate limit; its MIT license covers the API repository's software/documentation, not submissions returned by the API. YC's site Terms of Use restrict copying, distribution, commercial use, and data-gathering methods unless authorized. The official material reviewed here does not grant a clear license to retain, redistribute, or train on other users' submission text. Written confirmation from YC or a documented rights basis is required before retaining text in the corpus. |
| Product Hunt | Public post name, tagline, description, URL and creation date, via a public-scope GraphQL request. | The API documentation says applications are read-only by default with public scope, but the API must not be used for commercial purposes without contacting Product Hunt. Product Hunt's site terms also restrict scraping, copying/storing a significant portion, and exploiting content without the owner's consent. A public read token grants endpoint access only; it does not itself establish permission to retain, redistribute, or train on launch text. Obtain a token and written use approval before collection. |

The 6 December 2026 team-provided authorization allows private noncommercial academic/prototype collection from Hacker News Show HN and Product Hunt. This is not a provider reply or blanket license: public redistribution and model training remain pending. A controlled cluster import later reported 1,509 HN, 10 GitHub and 10 Product Hunt cards (1,529 total); the rotated Product Hunt public-read token authenticated successfully. The cluster is no longer available in the current local Kubernetes context, and a frozen/exported and reviewed snapshot is not present here. A separate ignored local sample contains 119 cards (39 HN, 40 GitHub, 40 Product Hunt) for review-draft preparation only. The previous HTTP 401 is retained in the historical first-page evidence; see the updated [clearance record](evidence/public-corpus-clearance.md), [first-page evidence](evidence/hackernews-producthunt-first-import-20261206.json) and [year-partitioned batch evidence](evidence/hackernews-algolia-dates-20261206.json). Sources: [HN Search API](https://hn.algolia.com/api); [official Hacker News Firebase API](https://github.com/HackerNews/API); [YC Terms of Use](https://www.ycombinator.com/legal/); [Product Hunt API documentation](https://api.producthunt.com/v2/docs); [Product Hunt Terms](https://www.producthunt.com/legal).

## GitHub metadata pilot

### Dated recheck (6 December 2026)

The original `var/github-corpus-pilot/snapshot/` from 5 December is absent in this checkout. A separate, unauthenticated API recheck was run on 6 December and retained locally under `var/github-corpus-pilot-recheck-20261206/`. It returned 600 entries from 12 topic queries and deduplicated to 579 public, non-fork, non-archived repositories with a GitHub-reported MIT identifier. Only repository identifiers, names, URLs, dates, topics, reported license, stars, and matched query topics were retained; descriptions, README, code and profile data were excluded. The candidate files are gitignored and not approved for distribution. No records count toward the approved corpus until a human checks relevance and item-level retention, redistribution, and training status. [Recheck evidence and digests](evidence/github-pilot-recheck-20261206.json)

The current GitHub Terms of Service describe public repository content as accessible and the D.9 access-reciprocity restriction for Commercial AI Systems excludes access solely for academic research. This supports considering a narrow private, noncommercial academic metadata recheck under the API terms; it is not blanket approval for every repository or field, and does not settle public redistribution or model training. Review each candidate's current license and rights before counting or exporting it. [GitHub Terms of Service](https://docs.github.com/en/site-policy/github-terms/github-terms-of-service)

On 5 December 2026 the official GitHub REST API returned 600 entries across 12 repository-topic queries. After removing repeated repositories, the pilot indexed 579 cards. The queries selected public, non-archived repositories with an MIT license reported by GitHub. Cards retain repository names, links, topics, dates and factual descriptions assembled from that metadata. The pilot omitted README text and repository descriptions. A repeat import added zero cards. The local snapshot and checksum manifest are in `var/github-corpus-pilot/snapshot/`. Both checksums matched, and six search smoke queries returned GitHub citations. The course coverage gate rejected the pilot because it contains one source and 579 cards.

To reconstruct the pilot, call `GET /search/repositories` with `q=topic:<topic> is:public fork:false archived:false license:mit`, `sort=stars`, `order=desc`, and `per_page=50` for each topic in the evidence file. Check the returned MIT identifier, deduplicate by GitHub repository ID, and construct `IdeaCard` records from factual metadata. Search results change over time. Retain the original snapshot if you need the measured digest. [Pilot evidence](evidence/github-corpus-pilot.json)

Hacker News submission reuse for the intended corpus remains unverified, and the local environment and cluster have no Product Hunt read token. Keep the pilot local while the team clears the remaining source fields and confirms rights for sharing and training. [GitHub REST search](https://docs.github.com/en/rest/search/search) · [GitHub license detection](https://docs.github.com/en/rest/licenses/licenses) · [Product Hunt API access](https://www.producthunt.com/v2/docs)

## Migrate an existing SQLite index

Compose and Kubernetes use PostgreSQL for cards, source records and sparse vectors. The quick start still supports the local SQLite file. Before switching an existing deployment with real indexed data, mount its old index read-only and run the following command in an ingestion image with the new VERDICT_KB_DATABASE and database credentials in its environment.

```sh
python -m jobs.ingestion.migrate_legacy /legacy/kb.sqlite3
```

Use an empty target evidence store. The copy preserves card IDs, source links and vector chunk IDs, and refuses to overwrite a populated target. Verify coverage and sample citations before directing traffic to the new store. Keep the old database available until verification is complete.

## Export the approved corpus

After reviewing source retention rights, export the evidence as a new snapshot directory. The exporter reads a consistent revision and copies only card, source and vector tables. It writes a portable SQLite index with stable citation IDs, a JSONL corpus and a checksummed coverage manifest.

```sh
python -m jobs.ingestion.export_public var/public-snapshot --require-course-coverage
```

Set VERDICT_KB_DATABASE to the deployed PostgreSQL source or use --index for a local SQLite source. The coverage flag checks the 1,500-card and three-source minimum. The labels and policies still require human review. Point the public evaluator at the exported evidence.sqlite3 to reproduce a measured run.

## Evaluate the public snapshot

Prepare at least 20 distinct human-authored relevance queries as JSONL. Each row names its actual author, includes a search request, and lists the indexed source URLs that answer the query. This single example shows the file format.

```json
{"author":"Reviewer name","query":{"query":"offline college attendance tools","niches":["education"]},"relevant_urls":["https://example.test/replace-with-an-indexed-source"]}
```

Evaluate against a stable snapshot. Set VERDICT_KB_DATABASE for PostgreSQL or pass --index for a local SQLite snapshot.

```sh
python -m eval.retrieval.public public-labels.jsonl --require-course-coverage
python -m eval.retrieval.public public-labels.jsonl --require-course-coverage --baseline public-baseline.json
```

Save query_set_sha256, recall_at_3 and mrr_at_5 from the reviewed run in public-baseline.json. The report includes snapshot revision, coverage and per-query results. It counts duplicate source URLs for the same card once and rejects labels that are absent from the snapshot or baselines from a different query set.

Once the corpus is approved for repository distribution, put the exported cards.jsonl, human-reviewed labels.jsonl and baseline.json in `eval/retrieval/approved/`. Generate the CI baseline from the freshly rebuilt index using the same commands as the PR gate.

```sh
python -m jobs.ingestion.main eval/retrieval/approved/cards.jsonl --index var/public-ci-baseline.sqlite3
python -m eval.retrieval.public eval/retrieval/approved/labels.jsonl \
  --index var/public-ci-baseline.sqlite3 --require-course-coverage
```

Use a new SQLite path for baseline generation. Review the per-query results before saving the three baseline fields. The PR job rebuilds an empty index, checks course coverage and fails if either metric falls below its baseline. After the approved files land, the repository owner can set the Actions variable `REQUIRE_PUBLIC_RETRIEVAL=1` to make missing files fail the gate. The synthetic regression runs independently on every PR.
