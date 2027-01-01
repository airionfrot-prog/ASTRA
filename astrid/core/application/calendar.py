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
    from datetime import date, timedelta
    from core.application.calendar_time import bounds, wall_string
    end=(date.fromisoformat(selected)+timedelta(days=1)).isoformat()
    zone,left,right=bounds(selected,end)
    rows=db.execute("""SELECT o.origin,o.updated_at,o.revision,o.id,o.subject,o.room,o.cohort,o.subgroup,
        o.start_local,o.end_local,o.all_day,o.anchor,s.definition,o.starts_at,o.ends_at
        FROM occurrences o LEFT JOIN schedules s ON s.space_id=o.space_id AND s.uid=o.schedule_uid
        WHERE o.space_id='demo' AND o.deleted_at IS NULL AND
        ((o.all_day=1 AND o.start_local<? AND o.end_local>?) OR
         (o.all_day=0 AND ?<? AND o.starts_at<? AND o.ends_at>?))
        ORDER BY o.all_day DESC,o.starts_at,o.id""",(end,selected,left,right,right,left)).fetchall()
    result=[]
    for r in rows:
        if r[10]:
            result.append(r[:13])
        else:
            local_start=wall_string(datetime.fromisoformat(r[13]).astimezone(zone))
            local_end=wall_string(datetime.fromisoformat(r[14]).astimezone(zone))
            result.append((*r[:8],local_start,local_end,*r[10:13]))
    return result


def compact(rows):
    return [('Весь день' if r[10] else r[8][11:16],r[9][11:16],r[4],r[5],r[6]) for r in rows]


def day(db, date):
    return compact(agenda(db,date))


def month_overview(db, selected):
    from datetime import date, timedelta
    from core.application.calendar_api import calendar_range
    first=date.fromisoformat(selected).replace(day=1)
    since=first-timedelta(days=6)
    until=first+timedelta(days=37)
    result=[]
    for e in calendar_range(db,since.isoformat(),until.isoformat())['events']:
        start,end=e['start'],e['end']
        current=max(since,date.fromisoformat(start[:10]))
        last=date.fromisoformat(end[:10])
        if e['allDay'] or (len(end)>10 and end[11:]=='00:00:00'):
            last-=timedelta(days=1)
        while current<until and current<=last:
            label='Весь день' if e['allDay'] else (start[11:16] if current.isoformat()==start[:10] else '00:00')
            result.append((current.isoformat(),label,e['title'],e['location']))
            current+=timedelta(days=1)
    return result
