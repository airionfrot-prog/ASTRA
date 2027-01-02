import sqlite3
from pathlib import Path
from contextlib import contextmanager, closing
from uuid import uuid4


@contextmanager
def profile(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(folder / 'dispatcher.sqlite', timeout=4)) as gate:
        try:
            gate.execute('BEGIN EXCLUSIVE')
        except sqlite3.OperationalError as exc:
            raise RuntimeError("Демопрофиль занят или недоступен") from exc
        with closing(sqlite3.connect(folder / 'calendar.sqlite')) as db:
            db.execute('PRAGMA foreign_keys=ON')
            db.execute('PRAGMA journal_mode=DELETE')
            version = db.execute('PRAGMA user_version').fetchone()[0]
            if not 0 <= version <= 12:
                raise RuntimeError('Неизвестная версия базы')
            if 0 < version < 12:
                backup(db,folder)
            for number in range(version+1,13):
                migration = Path(__file__).parents[1] / 'migrations' / f'{number:03d}.sql'
                db.executescript(migration.read_text(encoding='utf8'))
            if version<12 or not getattr(profile,'checked',None)==folder:
                check(db)
                profile.checked=folder
            from core.application.runtime_entities import update_privacy_index
            update_privacy_index(db)
            ensure_text_index(db)
            ensure_object_index(db)
            from core.application.library import catch_up
            catch_up(db)
            db.execute("""CREATE TABLE IF NOT EXISTS astrid_library_state(
                id INTEGER PRIMARY KEY CHECK(id=1), revision INTEGER NOT NULL DEFAULT 0,
                payload TEXT NOT NULL DEFAULT '[]', reset_epoch TEXT NOT NULL DEFAULT '')""")
            if not db.execute("SELECT id FROM astrid_library_state").fetchone():
                with db:
                    db.execute("INSERT OR IGNORE INTO astrid_library_state(id) VALUES(1)")
            yield db


def check(db):
    if db.execute('PRAGMA integrity_check').fetchall() != [('ok',)] or db.execute('PRAGMA foreign_key_check').fetchall():
        raise RuntimeError('База не прошла проверку целостности')


def backup(db, folder):
    path = Path(folder) / f'backup-{uuid4()}.sqlite'
    with closing(sqlite3.connect(path)) as copy:
        db.backup(copy)
        check(copy)
    return path

def ensure_text_index(db):
    """Optional rebuildable index. Only immutable text_blobs enter this demo."""
    if not db.execute("SELECT 1 FROM pragma_module_list WHERE name='fts5'").fetchone():
        return
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='material_fts'").fetchone():
        return
    db.executescript("""
        BEGIN IMMEDIATE;
        CREATE VIRTUAL TABLE material_fts USING fts5(body, tokenize='trigram');
        INSERT INTO material_fts(rowid,body) SELECT rowid,CAST(content AS TEXT) FROM text_blobs;
        CREATE TRIGGER IF NOT EXISTS index_material AFTER INSERT ON text_blobs
        BEGIN
            INSERT INTO material_fts(rowid,body) VALUES(new.rowid,CAST(new.content AS TEXT));
        END;
        COMMIT;
    """)


def ensure_object_index(db):
    if not db.execute("SELECT 1 FROM pragma_module_list WHERE name='fts5'").fetchone():
        return
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='astrid_fts'").fetchone():
        return
    db.executescript('''
        BEGIN IMMEDIATE;
        CREATE VIRTUAL TABLE astrid_fts USING fts5(title, body, tokenize='unicode61');
        INSERT INTO astrid_fts(rowid,title,body) SELECT oid,title,body FROM astrid_objects
          WHERE status IN ('active','done') AND stream NOT IN ('widgets','navigation');
        CREATE TRIGGER astrid_fts_insert AFTER INSERT ON astrid_objects
        WHEN new.status IN ('active','done') AND new.stream NOT IN ('widgets','navigation') BEGIN
          INSERT INTO astrid_fts(rowid,title,body) VALUES(new.oid,new.title,new.body);
        END;
        CREATE TRIGGER astrid_fts_update AFTER UPDATE OF revision ON astrid_objects BEGIN
          DELETE FROM astrid_fts WHERE rowid=new.oid;
          INSERT INTO astrid_fts(rowid,title,body) SELECT new.oid,new.title,new.body
          WHERE new.status IN ('active','done') AND new.stream NOT IN ('widgets','navigation');
        END;
        CREATE TRIGGER astrid_fts_delete AFTER DELETE ON astrid_objects BEGIN
          DELETE FROM astrid_fts WHERE rowid=old.oid;
        END;
        COMMIT;
    ''')
