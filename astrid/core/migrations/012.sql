BEGIN IMMEDIATE;
-- Additive feature extension; leave all pre-existing IDs and tables untouched.
CREATE TABLE rt_entity (
 id TEXT PRIMARY KEY, kind TEXT NOT NULL, title TEXT NOT NULL, body TEXT NOT NULL,
 meta TEXT NOT NULL, private INTEGER NOT NULL CHECK(private IN(0,1)), revision INTEGER NOT NULL,
 digest TEXT NOT NULL, created TEXT NOT NULL, updated TEXT NOT NULL, deleted INTEGER NOT NULL DEFAULT 0);
CREATE INDEX rt_kind ON rt_entity(kind,deleted,updated);
CREATE INDEX rt_digest ON rt_entity(kind,digest,private,deleted);
CREATE TABLE rt_version(id TEXT NOT NULL REFERENCES rt_entity(id),revision INTEGER NOT NULL,snapshot TEXT NOT NULL,PRIMARY KEY(id,revision));
CREATE TABLE rt_link(a TEXT NOT NULL REFERENCES rt_entity(id), b TEXT NOT NULL REFERENCES rt_entity(id),kind TEXT NOT NULL, PRIMARY KEY(a,b,kind), CHECK(a<>b));
CREATE INDEX rt_backlinks ON rt_link(b);
CREATE VIRTUAL TABLE rt_fts USING fts5(id UNINDEXED,title,body,tokenize='unicode61');
CREATE TRIGGER rt_add AFTER INSERT ON rt_entity WHEN NEW.private=0 AND NEW.deleted=0 BEGIN
 INSERT INTO rt_fts VALUES(NEW.id,NEW.title,NEW.body); END;
CREATE TRIGGER rt_change AFTER UPDATE ON rt_entity BEGIN
 DELETE FROM rt_fts WHERE id=OLD.id;
 INSERT INTO rt_fts SELECT NEW.id,NEW.title,NEW.body WHERE NEW.private=0 AND NEW.deleted=0; END;
CREATE TABLE rt_vec(id TEXT PRIMARY KEY REFERENCES rt_entity(id),model TEXT NOT NULL,revision INTEGER NOT NULL,dims INTEGER NOT NULL,vector BLOB NOT NULL);
CREATE TABLE rt_event(seq INTEGER PRIMARY KEY AUTOINCREMENT,topic TEXT NOT NULL,entity TEXT,at TEXT NOT NULL,data TEXT NOT NULL);
CREATE INDEX rt_topics ON rt_event(topic,seq);
CREATE TABLE rt_state(k TEXT PRIMARY KEY, v TEXT NOT NULL);
CREATE TABLE rt_receipt(id TEXT PRIMARY KEY,digest TEXT NOT NULL,response TEXT NOT NULL,at TEXT NOT NULL);
CREATE TABLE rt_run(id TEXT PRIMARY KEY,tool TEXT NOT NULL,args TEXT NOT NULL,state TEXT NOT NULL,
 priority INTEGER NOT NULL DEFAULT 0,due TEXT NOT NULL,created TEXT NOT NULL,updated TEXT NOT NULL,
 attempts INTEGER NOT NULL DEFAULT 0,result TEXT,error TEXT, parent TEXT);
CREATE INDEX rt_next ON rt_run(state,due,priority,created);
CREATE TABLE rt_proposal(id TEXT PRIMARY KEY, tool TEXT NOT NULL,args TEXT NOT NULL,reason TEXT NOT NULL,source TEXT NOT NULL, status TEXT NOT NULL,created TEXT NOT NULL,run TEXT,revision INTEGER NOT NULL DEFAULT 1);
PRAGMA user_version=12;
COMMIT;
