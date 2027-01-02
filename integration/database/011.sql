BEGIN IMMEDIATE;
-- Existing occurrences and lesson/material relationships retain their identities.
ALTER TABLE occurrences ADD COLUMN description TEXT NOT NULL DEFAULT '';
ALTER TABLE schedules ADD COLUMN deleted_at TEXT;
CREATE INDEX calendar_utc ON occurrences(space_id,starts_at,ends_at) WHERE deleted_at IS NULL AND all_day=0;
CREATE INDEX calendar_dates ON occurrences(space_id,start_local,end_local) WHERE deleted_at IS NULL AND all_day=1;
CREATE INDEX calendar_tasks ON astrid_objects(stream,event_day,kind,status);
PRAGMA user_version=11;
COMMIT;
