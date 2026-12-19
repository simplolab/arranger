CREATE TABLE IF NOT EXISTS arranger_metadata.manual_task_history (
    issue TEXT PRIMARY KEY,
    task_state TEXT NOT NULL DEFAULT 'done',
    closed_at TIMESTAMPTZ NOT NULL,
    actor TEXT,
    domain TEXT,
    source_repo TEXT NOT NULL DEFAULT 'infra-tasks',
    source_path TEXT NOT NULL,
    source_commit TEXT,
    date_source TEXT NOT NULL,
    imported_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT manual_task_history_issue_check
        CHECK (issue ~ '^DS-[0-9]+$'),
    CONSTRAINT manual_task_history_task_state_check
        CHECK (task_state = 'done'),
    CONSTRAINT manual_task_history_date_source_check
        CHECK (date_source IN ('closed_entry', 'last_dated_entry'))
);

-- statement
CREATE INDEX IF NOT EXISTS manual_task_history_closed_at_idx
ON arranger_metadata.manual_task_history (closed_at DESC);
