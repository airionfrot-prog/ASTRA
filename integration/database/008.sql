BEGIN IMMEDIATE;
CREATE TABLE astrid_streams(
  name TEXT PRIMARY KEY CHECK(name IN ('memory','organizer','study','workspace','widgets','navigation')),
  revision INTEGER NOT NULL CHECK(revision>0),
  changed TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
) WITHOUT ROWID;
CREATE TABLE astrid_objects(
  oid INTEGER PRIMARY KEY,
  stream TEXT NOT NULL REFERENCES astrid_streams(name),
  object_id TEXT NOT NULL CHECK(length(object_id)>0),
  position INTEGER NOT NULL,
  kind TEXT NOT NULL,
  status TEXT NOT NULL CHECK(status IN ('active','pending','rejected','done','deleted')),
  subject TEXT, event_day TEXT, collection TEXT,
  title TEXT NOT NULL, body TEXT NOT NULL,
  payload TEXT NOT NULL CHECK(json_valid(payload)),
  revision INTEGER NOT NULL CHECK(revision>0),
  modified TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE(stream,object_id)
);
CREATE INDEX astrid_timeline ON astrid_objects(event_day,status);
CREATE INDEX astrid_subjects ON astrid_objects(subject,kind);
CREATE INDEX astrid_library ON astrid_objects(stream,status,collection,position);
CREATE TABLE astrid_versions(
  oid INTEGER NOT NULL REFERENCES astrid_objects(oid),
  revision INTEGER NOT NULL, status TEXT NOT NULL,
  payload TEXT NOT NULL CHECK(json_valid(payload)),
  recorded TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY(oid,revision)
) WITHOUT ROWID;
CREATE TRIGGER astrid_added AFTER INSERT ON astrid_objects BEGIN
 INSERT INTO astrid_versions(oid,revision,status,payload) VALUES(new.oid,new.revision,new.status,new.payload);
END;
CREATE TRIGGER astrid_edited AFTER UPDATE OF revision ON astrid_objects
WHEN new.revision<>old.revision BEGIN
 INSERT INTO astrid_versions(oid,revision,status,payload) VALUES(new.oid,new.revision,new.status,new.payload);
END;
CREATE TABLE astrid_edges(
  origin INTEGER NOT NULL, origin_revision INTEGER NOT NULL,
  relation TEXT NOT NULL CHECK(relation IN ('topic','person','source','parent','course','project')),
  target TEXT NOT NULL, evidence TEXT NOT NULL,
  PRIMARY KEY(origin,relation,target),
  FOREIGN KEY(origin,origin_revision) REFERENCES astrid_versions(oid,revision)
) WITHOUT ROWID;
CREATE INDEX astrid_reverse ON astrid_edges(relation,target);
CREATE VIEW astrid_graph AS
 SELECT o.stream,o.object_id,e.* FROM astrid_edges e JOIN astrid_objects o ON o.oid=e.origin
 WHERE o.status IN ('active','done');
CREATE VIEW astrid_assessments AS
 SELECT o.subject,o.object_id,j.key AS attempt,json_extract(j.value,'$.card') card,
 json_extract(j.value,'$.date') day,json_extract(j.value,'$.ok') correct,
 json_extract(j.value,'$.oral') oral,json_extract(j.value,'$.mode') mode
 FROM astrid_objects o,json_each(o.payload,'$.tests') j
 WHERE o.kind='progress' AND o.status='active';
CREATE VIEW astrid_grades AS
 SELECT o.subject,j.key AS ordinal,j.value AS grade FROM astrid_objects o,json_each(o.payload,'$.grades') j
 WHERE o.kind='progress' AND o.status='active';
CREATE VIEW astrid_agenda AS
 SELECT object_id,event_day,title,status,subject,json_extract(payload,'$.time') AS clock,
 json_extract(payload,'$.minutes') AS minutes FROM astrid_objects
 WHERE stream='organizer' AND kind='task' AND status IN ('active','done');
CREATE VIEW astrid_workspace_versions AS
 SELECT o.object_id,o.title,j.key AS ordinal,json_extract(j.value,'$.text') AS body,
 json_extract(j.value,'$.time') AS saved FROM astrid_objects o,json_each(o.payload,'$.history') j
 WHERE stream='workspace' AND o.status='active';
PRAGMA user_version=8;
COMMIT;
