BEGIN IMMEDIATE;
CREATE TABLE schedules(
 space_id TEXT NOT NULL, uid TEXT NOT NULL, origin TEXT NOT NULL,
 definition TEXT NOT NULL, sequence INTEGER NOT NULL, revision INTEGER NOT NULL DEFAULT 1,
 created_at TEXT NOT NULL, updated_at TEXT NOT NULL, created_by TEXT NOT NULL,
 PRIMARY KEY(space_id,uid)
);
ALTER TABLE occurrences ADD COLUMN schedule_uid TEXT;
ALTER TABLE occurrences ADD COLUMN all_day INTEGER NOT NULL DEFAULT 0;
ALTER TABLE occurrences ADD COLUMN subgroup TEXT NOT NULL DEFAULT '';
ALTER TABLE occurrences ADD COLUMN anchor TEXT NOT NULL DEFAULT '';
CREATE INDEX schedule_dates ON occurrences(space_id,schedule_uid,recurrence_key);
CREATE INDEX local_dates ON occurrences(space_id,start_local,end_local);
-- Keep identities and lesson links for manually created pre-series appointments.
INSERT INTO schedules(space_id,uid,origin,definition,sequence,created_at,updated_at,created_by)
 SELECT space_id,id||'@astrid.local',origin,json_object(
 'uid',id||'@astrid.local','seq',revision-1,'name',subject,'room',room,'group',cohort,
 'start',start_local,'end',end_local,'subgroup','','anchor','','rule',json('{}'),
 'moves',json('{}'),'except',json('[]')),revision-1,created_at,updated_at,created_by
 FROM occurrences WHERE origin='manual' AND deleted_at IS NULL;
UPDATE occurrences SET schedule_uid=id||'@astrid.local',recurrence_key=start_local
 WHERE origin='manual' AND deleted_at IS NULL;
PRAGMA user_version=3;
COMMIT;
