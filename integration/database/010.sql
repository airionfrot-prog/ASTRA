BEGIN IMMEDIATE;
CREATE TABLE astrid_assets(
 ref TEXT PRIMARY KEY, digest TEXT NOT NULL, mime TEXT NOT NULL,
 size INTEGER NOT NULL CHECK(size>0), parts INTEGER NOT NULL,
 ready INTEGER NOT NULL DEFAULT 0, indexed_pages INTEGER DEFAULT NULL,
 modified TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
) WITHOUT ROWID;
CREATE TABLE astrid_asset_parts(
 ref TEXT NOT NULL REFERENCES astrid_assets(ref) ON DELETE CASCADE,
 part INTEGER NOT NULL, bytes BLOB NOT NULL,
 PRIMARY KEY(ref,part)
) WITHOUT ROWID;
CREATE VIEW astrid_library_all AS
 SELECT oid,object_id,stream,
 CASE WHEN stream='memory' AND json_extract(payload,'$.academic') IS NOT NULL THEN 'study' ELSE stream END AS space,
 subject,kind,title,body,event_day,status,collection,revision,modified,
 json_extract(payload,'$.source') AS source,
 json_extract(payload,'$.parent') AS parent,
 json_extract(payload,'$.mediaKey') AS media_key
 FROM astrid_objects WHERE status IN ('active','done') AND stream NOT IN ('widgets','navigation');
CREATE VIEW astrid_connections AS
 SELECT DISTINCT a.oid AS origin,b.oid AS destination,
 CASE WHEN b.object_id=a.parent THEN 'parent' WHEN b.object_id=a.source THEN 'source'
 WHEN b.media_key=a.media_key THEN 'attachment' ELSE 'course' END AS relation
 FROM astrid_library_all a JOIN astrid_library_all b
 ON a.oid<>b.oid AND (b.object_id=a.parent OR b.object_id=a.source
 OR (a.media_key IS NOT NULL AND b.media_key=a.media_key)
 OR (a.subject IS NOT NULL AND a.subject=b.subject));
CREATE VIEW astrid_file_references AS
 SELECT oid,'media:'||media_key ref FROM astrid_library_all WHERE media_key IS NOT NULL
 UNION ALL SELECT oid,'doc:'||json_extract(payload,'$.docKey') FROM astrid_objects
 WHERE stream='workspace' AND status='active' AND json_extract(payload,'$.docKey') IS NOT NULL
 UNION ALL SELECT oid,'ppt:'||json_extract(payload,'$.sourceId') FROM astrid_objects
 WHERE stream='workspace' AND status='active' AND json_extract(payload,'$.sourceId') IS NOT NULL;
CREATE VIRTUAL TABLE astrid_passages USING fts5(origin UNINDEXED,location UNINDEXED,title,content,tokenize='unicode61');
CREATE TABLE astrid_index_state(oid INTEGER PRIMARY KEY REFERENCES astrid_objects(oid) ON DELETE CASCADE,revision INTEGER NOT NULL);
PRAGMA user_version=10;
COMMIT;
