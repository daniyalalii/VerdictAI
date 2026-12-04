CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    hash TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id),
    expires_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS profiles (
    user_id TEXT PRIMARY KEY REFERENCES users(id),
    version INTEGER NOT NULL,
    data TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ideas (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id),
    title TEXT NOT NULL,
    source TEXT NOT NULL CHECK (source IN ('own', 'generated'))
);

CREATE TABLE IF NOT EXISTS idea_versions (
    idea_id TEXT NOT NULL REFERENCES ideas(id),
    version INTEGER NOT NULL,
    text TEXT NOT NULL,
    profile_snapshot TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (idea_id, version)
);

CREATE TABLE IF NOT EXISTS runs (
    id TEXT PRIMARY KEY,
    idea_id TEXT NOT NULL,
    version INTEGER NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('queued', 'running', 'completed', 'failed')),
    created_at TEXT NOT NULL,
    FOREIGN KEY (idea_id, version) REFERENCES idea_versions(idea_id, version)
);

CREATE TABLE IF NOT EXISTS verdicts (
    run_id TEXT PRIMARY KEY REFERENCES runs(id),
    idea_id TEXT NOT NULL,
    version INTEGER NOT NULL,
    verdict TEXT NOT NULL,
    score REAL,
    confidence REAL,
    data TEXT NOT NULL,
    FOREIGN KEY (idea_id, version) REFERENCES idea_versions(idea_id, version)
);

CREATE TABLE IF NOT EXISTS dimension_scores (
    verdict_id TEXT NOT NULL REFERENCES verdicts(run_id),
    dimension TEXT NOT NULL,
    score REAL,
    conf REAL NOT NULL,
    evidence TEXT NOT NULL,
    PRIMARY KEY (verdict_id, dimension)
);

CREATE TABLE IF NOT EXISTS traces_index (
    run_id TEXT NOT NULL REFERENCES runs(id),
    step_id INTEGER NOT NULL,
    cost REAL NOT NULL,
    latency REAL NOT NULL,
    data TEXT NOT NULL,
    PRIMARY KEY (run_id, step_id)
);

CREATE INDEX IF NOT EXISTS ideas_by_owner ON ideas(user_id);
CREATE INDEX IF NOT EXISTS runs_by_version ON runs(idea_id, version);
CREATE INDEX IF NOT EXISTS sessions_by_expiry ON sessions(expires_at);
