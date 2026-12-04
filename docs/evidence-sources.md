# Candidate source checks

Use official APIs for public project metadata and keep only the text and identifiers needed for idea cards. Store the original public URL and independent origin with each evidence item.

| Candidate | Reviewed | Activation still needed |
| --- | --- | --- |
| Hacker News | The official Firebase API provides public items and currently documents no provider rate limit. The collector still needs a conservative cap. [Official API](https://github.com/HackerNews/API) | Confirm the deployed collector can retrieve and interpret the API host's robots response. Use HN discussion links as source attribution. |
| GitHub | GitHub documents primary and secondary quotas, backoff, authenticated quota and public unauthenticated access. [API rate limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api) | Verify applicable terms and API-host robots response. Restrict queries to public repositories or public project reports and inspect selected fields. |
| Product Hunt | Public read-only API access uses a token. The API is limited to non-commercial use unless approved by Product Hunt. [API documentation](https://api.producthunt.com/v2/docs) | Confirm the student project's access, service terms for snapshot retention, API-host robots response and public-only authorization. |

API-host robots requests were inaccessible from the development session. These are candidate sources. Production collection remains disabled pending verification.
