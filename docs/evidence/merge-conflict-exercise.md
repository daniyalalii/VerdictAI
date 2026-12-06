# Intentional merge-conflict rehearsal

Date: 2026-12-06. This rehearsal used a disposable local clone and did not modify the active worktree or contact GitHub.

- Base: `b83846e6f1298a81f73d3c5120f6356ff6585e92`.
- Task A commit: `4bd30d9017be5a1867053f82e7f568f033b17d64`.
- Task B commit: `c45105ee2fc501bff13c020c2b1a73305169f7c4`.
- The branches independently added the same scratch evidence path with different retrieval requirements. Merging task B into task A returned a conflict and produced the standard `<<<<<<<`, `=======`, and `>>>>>>>` markers.
- Resolution commit: `47e95428b13eff187237682bed14b91ab059c572`. The resolution retained both requests as one requirement: record the retrieval review and query-set digest.
- Follow-up checks ran on the resolved clone. Full command output is retained below.

## Conflict and resolution

```diff
 <<<<<<< HEAD
Conflict exercise: task A records the retrieval review requirement.
 =======
Conflict exercise: task B records the retrieval review requirement.
 >>>>>>> task/conflict-b
```

The resolved file combined both requests: `Conflict exercise resolution: combine both task requests by retaining the retrieval review and recording the query-set digest in the evidence register.`

## Command transcript

```text
$ git clone --no-hardlinks --local E:\SCD_remaining\VerdictAI C:\Users\ibrahim\AppData\Local\Temp\verdictai-conflict-rehearsal-qyky0l_h\repo
Cloning into 'C:\Users\ibrahim\AppData\Local\Temp\verdictai-conflict-rehearsal-qyky0l_h\repo'...
done.
(exit 0)
$ git rev-parse HEAD
b83846e6f1298a81f73d3c5120f6356ff6585e92
(exit 0)
$ git config user.name VerdictAI conflict rehearsal

(exit 0)
$ git config user.email conflict-rehearsal@local.invalid

(exit 0)
$ git switch -c task/conflict-a
Switched to a new branch 'task/conflict-a'
(exit 0)
$ git add docs/evidence/merge-conflict-exercise.txt

(exit 0)
$ git commit -m exercise: record task A evidence requirement
[task/conflict-a 4bd30d9] exercise: record task A evidence requirement
 1 file changed, 1 insertion(+)
 create mode 100644 docs/evidence/merge-conflict-exercise.txt
(exit 0)
$ git rev-parse HEAD
4bd30d9017be5a1867053f82e7f568f033b17d64
(exit 0)
$ git switch -c task/conflict-b b83846e6f1298a81f73d3c5120f6356ff6585e92
Switched to a new branch 'task/conflict-b'
(exit 0)
$ git add docs/evidence/merge-conflict-exercise.txt

(exit 0)
$ git commit -m exercise: record task B evidence requirement
[task/conflict-b c45105e] exercise: record task B evidence requirement
 1 file changed, 1 insertion(+)
 create mode 100644 docs/evidence/merge-conflict-exercise.txt
(exit 0)
$ git rev-parse HEAD
c45105ee2fc501bff13c020c2b1a73305169f7c4
(exit 0)
$ git switch task/conflict-a
Switched to branch 'task/conflict-a'
(exit 0)
$ git merge task/conflict-b
Auto-merging docs/evidence/merge-conflict-exercise.txt
CONFLICT (add/add): Merge conflict in docs/evidence/merge-conflict-exercise.txt
Automatic merge failed; fix conflicts and then commit the result.
(exit 1)
$ git add docs/evidence/merge-conflict-exercise.txt

(exit 0)
$ git commit -m resolve: combine retrieval evidence requirements
[task/conflict-a 47e9542] resolve: combine retrieval evidence requirements
(exit 0)
$ git rev-parse HEAD
47e95428b13eff187237682bed14b91ab059c572
(exit 0)
$ python -m ruff check .
All checks passed!
(exit 0)
$ python -m mypy services jobs eval
Success: no issues found in 70 source files
(exit 0)
$ python -m pytest -q
...............................................................          [100%]
============================== warnings summary ===============================
..\..\..\Programs\Python\Python312\Lib\site-packages\fastapi\testclient.py:1
  C:\Users\ibrahim\AppData\Local\Programs\Python\Python312\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
63 passed, 1 warning in 39.50s
(exit 0)
$ node --test tests/ui/components.test.mjs
[PASS] the verdict card preserves six abstentions and their weights (2.3271ms)
[PASS] comparison aligns by dimension and preserves a scored zero (0.7894ms)
[PASS] SSE event frames preserve agent, spend and completion (0.6737ms)
[PASS] the UI accepts a matching gateway and reports a stale backend (1.2598ms)
[PASS] verdict and gate states have readable labels independently of colour (0.3794ms)
[PASS] workspace navigation targets a unique view and keeps both run modes (1.0021ms)
INFO tests 6
INFO suites 0
INFO pass 6
INFO fail 0
INFO cancelled 0
INFO skipped 0
INFO todo 0
INFO duration_ms 160.1708
(exit 0)
$ python -m jobs.evaluation.main
{
  "engine": "m11@v1",
  "data": "synthetic",
  "checks": {
    "worked_verdict": true,
    "worked_total": true,
    "worked_borderline": true,
    "fit_changes_verdict": true,
    "thin_abstains": true,
    "retrieval_gate": true,
    "invalid_json_retried_and_abstained": true,
    "poisoned_quote_blocked": true,
    "empty_source_handled": true,
    "timeout_retried_and_abstained": true,
    "discover_rejects_proved_duplicate": true
  },
  "passed": true,
  "retrieval": {
    "queries": 21,
    "data": "synthetic",
    "index_version": "hashed-word-trigram@v1",
    "recall_at_3": 1.0,
    "mrr_at_5": 1.0,
    "missed_at_5": []
  }
}
(exit 0)
```
