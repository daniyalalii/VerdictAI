ALTER TABLE run_workflow ADD COLUMN deep_search_requested INTEGER NOT NULL DEFAULT 0;
ALTER TABLE run_workflow ADD COLUMN deep_search_started INTEGER NOT NULL DEFAULT 0;
ALTER TABLE run_workflow ADD COLUMN pending_action TEXT;
ALTER TABLE run_workflow ADD COLUMN estimate_requests INTEGER;
