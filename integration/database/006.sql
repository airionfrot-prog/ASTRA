BEGIN IMMEDIATE;
-- P04 · словарь, карточки, FSRS-журнал, настройки и блоки повторения.
CREATE TABLE study_concepts (
  space_id TEXT NOT NULL, id TEXT NOT NULL, title TEXT NOT NULL,
  summary TEXT NOT NULL DEFAULT '', revision INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL, updated_at TEXT NOT NULL, created_by TEXT NOT NULL, deleted_at TEXT,
  PRIMARY KEY(space_id,id)
);
CREATE TABLE study_senses (
  space_id TEXT NOT NULL, id TEXT NOT NULL, concept_id TEXT NOT NULL,
  gloss_ru TEXT NOT NULL, definition TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'verified' CHECK(status IN ('verified','needs_review','unverified')),
  revision INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
  created_by TEXT NOT NULL, deleted_at TEXT,
  PRIMARY KEY(space_id,id),
  FOREIGN KEY(space_id,concept_id) REFERENCES study_concepts(space_id,id)
);
CREATE INDEX study_senses_concept ON study_senses(space_id,concept_id);
CREATE TABLE study_lexemes (
  space_id TEXT NOT NULL, id TEXT NOT NULL, sense_id TEXT NOT NULL, language TEXT NOT NULL,
  lemma TEXT NOT NULL, dictionary_form TEXT NOT NULL, part_of_speech TEXT NOT NULL DEFAULT '',
  gender TEXT NOT NULL DEFAULT '', pronunciation TEXT NOT NULL DEFAULT '',
  variants TEXT NOT NULL DEFAULT '[]', source TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'verified' CHECK(status IN ('verified','needs_review','unverified')),
  revision INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
  created_by TEXT NOT NULL, deleted_at TEXT,
  PRIMARY KEY(space_id,id),
  FOREIGN KEY(space_id,sense_id) REFERENCES study_senses(space_id,id)
);
CREATE INDEX study_lexemes_sense ON study_lexemes(space_id,sense_id);
CREATE TABLE study_forms (
  space_id TEXT NOT NULL, id TEXT NOT NULL, lexeme_id TEXT NOT NULL, form TEXT NOT NULL,
  features TEXT NOT NULL DEFAULT '{}', gloss_ru TEXT NOT NULL DEFAULT '',
  is_lemma INTEGER NOT NULL DEFAULT 0,
  status TEXT NOT NULL DEFAULT 'verified' CHECK(status IN ('verified','needs_review','unverified')),
  revision INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
  created_by TEXT NOT NULL, deleted_at TEXT,
  PRIMARY KEY(space_id,id),
  FOREIGN KEY(space_id,lexeme_id) REFERENCES study_lexemes(space_id,id)
);
CREATE INDEX study_forms_lexeme ON study_forms(space_id,lexeme_id);
CREATE INDEX study_forms_text ON study_forms(space_id,form);
CREATE TABLE study_contexts (
  space_id TEXT NOT NULL, id TEXT NOT NULL, sense_id TEXT NOT NULL, snippet TEXT NOT NULL,
  source_label TEXT NOT NULL DEFAULT '', lesson_id TEXT, item_id TEXT, block_id TEXT,
  revision INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
  created_by TEXT NOT NULL, deleted_at TEXT,
  PRIMARY KEY(space_id,id),
  FOREIGN KEY(space_id,sense_id) REFERENCES study_senses(space_id,id)
);
CREATE INDEX study_contexts_sense ON study_contexts(space_id,sense_id);
CREATE TABLE card_templates (
  space_id TEXT NOT NULL, id TEXT NOT NULL, name_ru TEXT NOT NULL,
  front_label TEXT NOT NULL, back_label TEXT NOT NULL, created_at TEXT NOT NULL,
  PRIMARY KEY(space_id,id)
);
CREATE TABLE study_cards (
  space_id TEXT NOT NULL, id TEXT NOT NULL, sense_id TEXT NOT NULL, concept_id TEXT NOT NULL,
  template_id TEXT NOT NULL, goal TEXT NOT NULL, direction TEXT NOT NULL,
  content_hash TEXT NOT NULL, front TEXT NOT NULL, back TEXT NOT NULL,
  explanation TEXT NOT NULL DEFAULT '', context_json TEXT NOT NULL DEFAULT '[]',
  source_ref TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active','needs_review','archived')),
  revision INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
  created_by TEXT NOT NULL,
  PRIMARY KEY(space_id,id),
  UNIQUE(space_id,goal,template_id,direction,concept_id,content_hash),
  FOREIGN KEY(space_id,sense_id) REFERENCES study_senses(space_id,id),
  FOREIGN KEY(space_id,concept_id) REFERENCES study_concepts(space_id,id),
  FOREIGN KEY(space_id,template_id) REFERENCES card_templates(space_id,id)
);
CREATE INDEX study_cards_status ON study_cards(space_id,status);
CREATE TABLE card_states (
  space_id TEXT NOT NULL, card_id TEXT NOT NULL, state_json TEXT NOT NULL,
  due_at TEXT NOT NULL, last_review_at TEXT, reps INTEGER NOT NULL DEFAULT 0,
  lapses INTEGER NOT NULL DEFAULT 0, algorithm TEXT NOT NULL, algorithm_version TEXT NOT NULL,
  parameters_version TEXT NOT NULL, updated_at TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 1,
  PRIMARY KEY(space_id,card_id),
  FOREIGN KEY(space_id,card_id) REFERENCES study_cards(space_id,id)
);
CREATE INDEX card_states_due ON card_states(space_id,due_at);
CREATE TABLE review_events (
  space_id TEXT NOT NULL, id TEXT NOT NULL, card_id TEXT NOT NULL,
  kind TEXT NOT NULL CHECK(kind IN ('review','undo')), target_id TEXT,
  rating INTEGER CHECK(rating IS NULL OR rating BETWEEN 1 AND 4), result TEXT,
  error_kind TEXT NOT NULL DEFAULT '', occurred_at TEXT NOT NULL, duration_ms INTEGER NOT NULL DEFAULT 0,
  before_json TEXT NOT NULL, after_json TEXT NOT NULL,
  algorithm TEXT NOT NULL, algorithm_version TEXT NOT NULL, parameters_version TEXT NOT NULL,
  device_id TEXT NOT NULL DEFAULT 'demo', created_by TEXT NOT NULL, created_at TEXT NOT NULL,
  PRIMARY KEY(space_id,id),
  FOREIGN KEY(space_id,card_id) REFERENCES study_cards(space_id,id)
);
CREATE INDEX review_events_card ON review_events(space_id,card_id,occurred_at,id);
CREATE INDEX review_events_target ON review_events(space_id,target_id);
CREATE TABLE study_settings (
  space_id TEXT PRIMARY KEY, new_cards_per_day INTEGER NOT NULL DEFAULT 10
    CHECK(new_cards_per_day BETWEEN 0 AND 500), updated_at TEXT NOT NULL
);
CREATE TABLE study_blocks (
  space_id TEXT NOT NULL, id TEXT NOT NULL, date TEXT NOT NULL,
  start_local TEXT NOT NULL, end_local TEXT NOT NULL,
  minutes INTEGER NOT NULL CHECK(minutes BETWEEN 5 AND 180),
  status TEXT NOT NULL DEFAULT 'planned' CHECK(status IN ('planned','done','cancelled')),
  created_at TEXT NOT NULL, updated_at TEXT NOT NULL, created_by TEXT NOT NULL,
  PRIMARY KEY(space_id,id)
);
CREATE INDEX study_blocks_date ON study_blocks(space_id,date);
PRAGMA user_version=6;
COMMIT;
