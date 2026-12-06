ALTER TABLE run_workflow ADD COLUMN execution_deadline TEXT;
ALTER TABLE run_workflow ADD COLUMN discover_parent TEXT REFERENCES runs(id);
ALTER TABLE discoveries ADD COLUMN niche TEXT;

CREATE INDEX IF NOT EXISTS runs_by_state ON runs(status, created_at);
