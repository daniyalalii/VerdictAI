CREATE TABLE IF NOT EXISTS run_workflow (
    run_id TEXT PRIMARY KEY REFERENCES runs(id),
    estimated_hours REAL,
    replay INTEGER NOT NULL DEFAULT 0,
    hosted_requested INTEGER NOT NULL DEFAULT 0,
    base_run_id TEXT REFERENCES runs(id),
    review TEXT,
    evidence_snapshot TEXT,
    question TEXT,
    estimate_usd REAL
);

CREATE TABLE IF NOT EXISTS approvals (
    run_id TEXT NOT NULL REFERENCES runs(id),
    action TEXT NOT NULL,
    decision TEXT NOT NULL CHECK (decision IN ('approve', 'decline')),
    decided_at TEXT NOT NULL,
    PRIMARY KEY (run_id, action)
);
