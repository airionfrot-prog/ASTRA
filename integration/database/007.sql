BEGIN IMMEDIATE;
-- P05 · локальные задания, шаги, outbox, эффекты, согласования и журнал.
CREATE TABLE jobs (
  space_id TEXT NOT NULL, id TEXT NOT NULL, kind TEXT NOT NULL, title TEXT NOT NULL,
  input_json TEXT NOT NULL, state TEXT NOT NULL CHECK(state IN
    ('QUEUED','RUNNING','WAITING','VERIFYING','SUCCEEDED','NEEDS_REVIEW','FAILED','CANCEL_REQUESTED','CANCELLED')),
  wait_reason TEXT NOT NULL DEFAULT '', progress INTEGER NOT NULL DEFAULT 0,
  result_json TEXT NOT NULL DEFAULT '{}', warnings_json TEXT NOT NULL DEFAULT '[]',
  error_code TEXT NOT NULL DEFAULT '', error_message TEXT NOT NULL DEFAULT '',
  execution_generation INTEGER NOT NULL DEFAULT 1, revision INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL, updated_at TEXT NOT NULL, created_by TEXT NOT NULL,
  PRIMARY KEY(space_id,id)
);
CREATE INDEX jobs_state ON jobs(space_id,state,updated_at);
CREATE TABLE job_steps (
  space_id TEXT NOT NULL, id TEXT NOT NULL, job_id TEXT NOT NULL, step_key TEXT NOT NULL,
  sequence INTEGER NOT NULL, state TEXT NOT NULL CHECK(state IN ('RUNNING','COMPLETED','FAILED','WAITING')),
  input_digest TEXT NOT NULL DEFAULT '', result_json TEXT NOT NULL DEFAULT '{}',
  error TEXT NOT NULL DEFAULT '', started_at TEXT NOT NULL, finished_at TEXT,
  revision INTEGER NOT NULL DEFAULT 1,
  PRIMARY KEY(space_id,id), UNIQUE(space_id,job_id,step_key),
  FOREIGN KEY(space_id,job_id) REFERENCES jobs(space_id,id)
);
CREATE TABLE job_outbox (
  space_id TEXT NOT NULL, id TEXT NOT NULL, job_id TEXT NOT NULL, event_type TEXT NOT NULL,
  payload_json TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'PENDING' CHECK(state IN ('PENDING','DELIVERED')),
  attempts INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL, delivered_at TEXT,
  PRIMARY KEY(space_id,id),
  FOREIGN KEY(space_id,job_id) REFERENCES jobs(space_id,id)
);
CREATE TABLE job_effects (
  space_id TEXT NOT NULL, id TEXT NOT NULL, job_id TEXT NOT NULL, effect_key TEXT NOT NULL,
  operation TEXT NOT NULL, account TEXT NOT NULL DEFAULT '', destination TEXT NOT NULL DEFAULT '',
  input_revision INTEGER NOT NULL DEFAULT 1, payload TEXT NOT NULL DEFAULT '',
  payload_digest TEXT NOT NULL, intent_id TEXT NOT NULL, fingerprint TEXT NOT NULL,
  state TEXT NOT NULL CHECK(state IN ('PREPARED','DISPATCHING','CONFIRMED','NOT_SENT','UNKNOWN')),
  external_id TEXT NOT NULL DEFAULT '', approval_id TEXT, attempts INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL, updated_at TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 1,
  PRIMARY KEY(space_id,id), UNIQUE(space_id,job_id,effect_key),
  FOREIGN KEY(space_id,job_id) REFERENCES jobs(space_id,id)
);
CREATE INDEX job_effects_state ON job_effects(space_id,state);
CREATE TABLE job_approvals (
  space_id TEXT NOT NULL, id TEXT NOT NULL, job_id TEXT NOT NULL, effect_id TEXT NOT NULL,
  fingerprint TEXT NOT NULL,
  state TEXT NOT NULL CHECK(state IN ('PENDING','APPROVED','DENIED','EXPIRED','REVOKED')),
  expires_at TEXT NOT NULL, decided_at TEXT, decided_by TEXT NOT NULL DEFAULT '',
  device_id TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
  revision INTEGER NOT NULL DEFAULT 1,
  PRIMARY KEY(space_id,id),
  FOREIGN KEY(space_id,effect_id) REFERENCES job_effects(space_id,id)
);
CREATE INDEX job_approvals_effect ON job_approvals(space_id,effect_id,created_at);
CREATE TABLE job_events (
  space_id TEXT NOT NULL, id TEXT NOT NULL, job_id TEXT NOT NULL, event_type TEXT NOT NULL,
  message TEXT NOT NULL DEFAULT '', data_json TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL,
  PRIMARY KEY(space_id,id),
  FOREIGN KEY(space_id,job_id) REFERENCES jobs(space_id,id)
);
CREATE INDEX job_events_job ON job_events(space_id,job_id,created_at,id);
CREATE TABLE job_send_log (
  space_id TEXT NOT NULL, id TEXT NOT NULL, effect_id TEXT NOT NULL, job_id TEXT NOT NULL,
  destination TEXT NOT NULL, payload_digest TEXT NOT NULL, payload TEXT NOT NULL,
  intent_id TEXT NOT NULL, created_at TEXT NOT NULL,
  PRIMARY KEY(space_id,id),
  FOREIGN KEY(space_id,effect_id) REFERENCES job_effects(space_id,id)
);
CREATE INDEX job_send_log_effect ON job_send_log(space_id,effect_id,created_at);
PRAGMA user_version=7;
COMMIT;
