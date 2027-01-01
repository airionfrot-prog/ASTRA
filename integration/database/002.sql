BEGIN IMMEDIATE;
CREATE TABLE text_blobs (
  space_id TEXT NOT NULL, sha256 TEXT NOT NULL, content BLOB NOT NULL,
  PRIMARY KEY(space_id,sha256)
);
CREATE TABLE lesson_texts (
  space_id TEXT NOT NULL, id TEXT NOT NULL, occurrence_id TEXT NOT NULL,
  kind TEXT NOT NULL CHECK(kind IN ('source','note')), name TEXT NOT NULL,
  revision INTEGER NOT NULL CHECK(revision>0),
  sha256 TEXT NOT NULL, source_id TEXT, created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL, created_by TEXT NOT NULL, deleted_at TEXT,
  PRIMARY KEY(space_id,id),
  UNIQUE(space_id,occurrence_id,kind,name,revision),
  FOREIGN KEY(space_id,sha256) REFERENCES text_blobs(space_id,sha256),
  FOREIGN KEY(space_id,occurrence_id) REFERENCES occurrences(space_id,id),
  FOREIGN KEY(space_id,source_id) REFERENCES lesson_texts(space_id,id)
);
PRAGMA user_version=2;
COMMIT;
