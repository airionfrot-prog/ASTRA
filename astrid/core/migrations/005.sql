BEGIN IMMEDIATE;
ALTER TABLE lesson_texts ADD COLUMN format TEXT NOT NULL DEFAULT 'text'
  CHECK(format IN ('text','rich','html'));
PRAGMA user_version=5;
COMMIT;
