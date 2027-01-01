BEGIN IMMEDIATE;
CREATE TABLE occurrences(
 space_id TEXT NOT NULL, id TEXT NOT NULL, origin TEXT NOT NULL,
 external_key TEXT NOT NULL, recurrence_key TEXT NOT NULL,
 cohort TEXT NOT NULL, subject TEXT NOT NULL, room TEXT NOT NULL,
 start_local TEXT NOT NULL, end_local TEXT NOT NULL, tz TEXT NOT NULL,
 starts_at TEXT NOT NULL, ends_at TEXT NOT NULL CHECK(ends_at>starts_at),
 revision INTEGER NOT NULL DEFAULT 1 CHECK(revision>0),
 created_at TEXT NOT NULL, updated_at TEXT NOT NULL, created_by TEXT NOT NULL,
 deleted_at TEXT, PRIMARY KEY(space_id,id), UNIQUE(space_id,origin,external_key)
);
PRAGMA user_version=1;
COMMIT;
