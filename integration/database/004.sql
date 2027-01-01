BEGIN IMMEDIATE;
CREATE TABLE local_reminders(
 space_id TEXT NOT NULL, id TEXT NOT NULL, occurrence_id TEXT NOT NULL,
 minutes INTEGER NOT NULL CHECK(minutes IN (5,10,15,20,30,60,1440)),
 revision INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
 created_by TEXT NOT NULL, deleted_at TEXT,
 PRIMARY KEY(space_id,id), UNIQUE(space_id,occurrence_id),
 FOREIGN KEY(space_id,occurrence_id) REFERENCES occurrences(space_id,id)
);
CREATE TABLE reminder_receipts(
 space_id TEXT NOT NULL, reminder_id TEXT NOT NULL, occurrence_revision INTEGER NOT NULL,
 device_id TEXT NOT NULL, dismissed_at TEXT NOT NULL,
 PRIMARY KEY(space_id,reminder_id,occurrence_revision,device_id),
 FOREIGN KEY(space_id,reminder_id) REFERENCES local_reminders(space_id,id)
);
PRAGMA user_version=4;
COMMIT;
