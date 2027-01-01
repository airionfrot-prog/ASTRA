"""Read-only context for the active lesson in the local ASTRID profile."""
from core.application.imports import Problem


def lesson_context(db, lesson_id):
    """Return references that remain valid when the lesson is rescheduled."""
    lesson = db.execute(
        """SELECT id, revision, subject, room, start_local, end_local
           FROM occurrences
           WHERE space_id='demo' AND id=? AND deleted_at IS NULL""",
        (lesson_id,),
    ).fetchone()
    if lesson is None:
        raise Problem('Занятие недоступно в текущем профиле.')

    keys = ('id', 'revision', 'subject', 'room', 'start', 'end')
    event = dict(zip(keys, lesson))
    items = db.execute(
        """SELECT id, kind, name, revision, source_id
           FROM lesson_texts
           WHERE space_id='demo' AND occurrence_id=? AND deleted_at IS NULL
           ORDER BY kind, name, revision DESC, id LIMIT 51""",
        (lesson_id,),
    ).fetchall()
    item_keys = ('id', 'kind', 'name', 'revision', 'source')
    return {
        'lesson': event,
        'references': [dict(zip(item_keys, row)) for row in items[:50]],
        'hasMore': len(items) > 50,
    }
