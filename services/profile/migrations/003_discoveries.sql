CREATE TABLE IF NOT EXISTS discoveries (
    run_id TEXT PRIMARY KEY REFERENCES runs(id),
    recommendations TEXT NOT NULL DEFAULT '[]',
    note TEXT
);
