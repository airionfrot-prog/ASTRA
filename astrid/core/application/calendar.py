import csv
from uuid import uuid4
from datetime import datetime, UTC
from core.domain.lesson import normalize

COLUMNS = 'cohort,subject,room,start_local,end_local,tz,starts_at,ends_at'


def snapshot(path):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != 'source_id group subject_id start_local end_local tz room'.split():
            raise ValueError('Неверные поля CSV')
        rows = {}
        for row in reader:
            key = row.pop('source_id')
            if not key or key in rows or None in row or None in row.values():
                raise ValueError('Повтор ключа или неполная строка')
            rows[key] = normalize(**row)
        return rows


def apply(db, rows, origin='fixture', preview=False, changes=None):
    counts = [0, 0, 0]
    with db:
        for key, values in rows.items():
            old = db.execute(f"SELECT {COLUMNS} FROM occurrences WHERE space_id='demo' AND origin=? AND external_key=?", (origin, key)).fetchone()
            counts[0 if old is None else 1 if old != values else 2] += 1
            if preview and changes is not None and old != values:
                changes.append(dict(before=old[:5] if old else None, after=values[:5]))
            if preview or old == values:
                continue
            now = datetime.now(UTC).isoformat()
            if old is None:
                db.execute(f"""INSERT INTO occurrences
                    (space_id,id,origin,external_key,recurrence_key,{COLUMNS},created_at,updated_at,created_by)
                    VALUES('demo',?,?,?,?,?,?,?,?,?,?,?,?,?,?,'demo')""",
                    (str(uuid4()), origin, key, values[3]+'@'+values[5], *values, now, now))
            else:
                db.execute(f"""UPDATE occurrences SET ({COLUMNS})=(?,?,?,?,?,?,?,?),
                    revision=revision+1,updated_at=?
                    WHERE space_id='demo' AND origin=? AND external_key=?""", (*values, now, origin, key))
    return counts


def agenda(db, selected):
    return db.execute("""SELECT o.origin,o.updated_at,o.revision,o.id,o.subject,o.room,o.cohort,o.subgroup,
        o.start_local,o.end_local,o.all_day,o.anchor,s.definition
        FROM occurrences o LEFT JOIN schedules s ON s.space_id=o.space_id AND s.uid=o.schedule_uid
        WHERE o.space_id='demo' AND o.deleted_at IS NULL AND (substr(o.start_local,1,10)=?
        OR (o.all_day=1 AND o.start_local<? AND o.end_local>?)) ORDER BY o.all_day DESC,o.starts_at,o.id""",
        (selected,selected,selected)).fetchall()


def compact(rows):
    return [('Весь день' if r[10] else r[8][11:16],r[9][11:16],r[4],r[5],r[6]) for r in rows]


def day(db, date):
    return compact(agenda(db,date))


def month_overview(db, selected):
    from datetime import date, timedelta
    first = date.fromisoformat(selected).replace(day=1)
    since = first - timedelta(days=min(6, first.toordinal()-1))
    until = first + timedelta(days=min(36, (date.max-first).days))
    rows = db.execute("""SELECT start_local,end_local,subject,room,all_day
        FROM occurrences WHERE space_id='demo' AND deleted_at IS NULL AND start_local < ?
        AND end_local > ? ORDER BY all_day DESC,starts_at,id""",
        (until.isoformat()+'T24',since.isoformat()))
    result = []
    for start,end,title,room,all_day in rows:
        if all_day:
            day_date = max(since,date.fromisoformat(start))
            while day_date<=until and day_date.isoformat()<end:
                result.append((day_date.isoformat(),'Весь день',title,room))
                day_date += timedelta(days=1)
        else:
            result.append((start[:10],start[11:16],title,room))
    return result
