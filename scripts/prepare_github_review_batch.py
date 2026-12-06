"""Refresh license/description metadata for the local GitHub candidate review CSV.

Uses the authenticated GitHub CLI session without printing its token. The
``license_ok`` flag means only that GitHub currently reports one of the
requested SPDX identifiers; it is not human relevance or redistribution,
training, or legal approval.
"""

from __future__ import annotations

import argparse
import csv
import json
import subprocess
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

PERMISSIVE = {"MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC"}
FIELDS = ["id", "name", "description", "license", "license_ok", "human_approved"]
TOKEN = subprocess.run(
    ["gh", "auth", "token"], capture_output=True, text=True,
    encoding="utf-8", errors="replace", check=True, timeout=15,
).stdout.strip()


def get_repository(repo: str) -> dict:
    request = Request(
        f"https://api.github.com/repos/{repo}",
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {TOKEN}" if TOKEN else "",
            "User-Agent": "VerdictAI-local-review-preparation",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    for attempt in range(4):
        try:
            with urlopen(request, timeout=30) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as error:
            if error.code in {403, 429, 500, 502, 503, 504} and attempt < 3:
                time.sleep(2 ** attempt)
                continue
            raise RuntimeError(f"GitHub API returned HTTP {error.code}") from None
        except (TimeoutError, URLError) as error:
            if attempt < 3:
                time.sleep(2 ** attempt)
                continue
            raise RuntimeError(f"GitHub API request failed: {type(error).__name__}") from None
    raise RuntimeError("GitHub API request failed after retries")


def inspect(candidate: dict) -> tuple[int, dict, str | None]:
    repo = candidate["full_name"]
    try:
        current = get_repository(repo)
    except (RuntimeError, OSError) as error:
        return candidate["repository_id"], {
            "id": candidate["repository_id"],
            "name": repo,
            "description": "",
            "license": "",
            "license_ok": False,
            "human_approved": "",
        }, str(error)

    license_info = current.get("license")
    spdx = license_info.get("spdx_id") if isinstance(license_info, dict) else None
    row = {
        "id": current.get("id") or candidate["repository_id"],
        "name": current.get("name") or repo,
        "description": current.get("description") or "",
        "license": spdx or "",
        "license_ok": bool(spdx in PERMISSIVE),
        "human_approved": "",
    }
    return candidate["repository_id"], row, None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "candidates", type=Path,
        nargs="?", default=Path("var/github-corpus-pilot-recheck-20261206/candidates.jsonl"),
    )
    parser.add_argument(
        "output", type=Path, nargs="?", default=Path("github_review_batch.csv"),
    )
    parser.add_argument(
        "--errors", type=Path, default=Path("github_review_batch_errors.json"),
        help="Write API failures separately; failed repos are kept in the CSV with license_ok=False.",
    )
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()

    candidates = [
        json.loads(line)
        for line in args.candidates.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if len({row["repository_id"] for row in candidates}) != len(candidates):
        parser.error("Candidate input contains duplicate repository IDs")

    rows: dict[int, dict] = {}
    failures: list[dict[str, str | int]] = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(inspect, candidate) for candidate in candidates]
        for future in as_completed(futures):
            repository_id, row, error = future.result()
            rows[repository_id] = row
            if error:
                candidate = next(item for item in candidates if item["repository_id"] == repository_id)
                failures.append({"id": repository_id, "name": candidate["full_name"], "error": error})

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8-sig", newline="") as target:
        writer = csv.DictWriter(target, fieldnames=FIELDS, extrasaction="raise")
        writer.writeheader()
        writer.writerows(rows[candidate["repository_id"]] for candidate in candidates)
    args.errors.write_text(json.dumps(failures, indent=2) + "\n", encoding="utf-8")

    print(json.dumps({
        "candidates": len(candidates),
        "rows_written": len(rows),
        "license_ok": sum(bool(row["license_ok"]) for row in rows.values()),
        "api_failures": len(failures),
        "output": str(args.output),
        "errors": str(args.errors),
    }, indent=2))


if __name__ == "__main__":
    main()
