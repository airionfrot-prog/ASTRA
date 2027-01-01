"""Reminders shown inside this desktop profile. Time always follows the occurrence."""
from datetime import datetime, UTC, timedelta
from uuid import uuid4

from core.application.imports import Problem

DEVICE = 'local-desktop'


def configure(db,request):
    minutes = int(request['minutes'])
    if minutes not in (0,5,10,15,20,30,60,1440):
        raise Problem('Выберите интервал напоминания.')
    key = request['lesson']
    now = datetime.now(UTC).isoformat()
    with db:
        db.execute('BEGIN IMMEDIATE')
        if not db.execute("""SELECT 1 FROM occurrences WHERE id=? AND space_id='demo'
            AND revision=? AND deleted_at IS NULL AND all_day=0""",(key,int(request['revision']))).fetchone():
            raise Problem('Обновите календарь и выберите занятие заново.')
        if minutes:
            db.execute("""INSERT INTO local_reminders
                (space_id,id,occurrence_id,minutes,created_at,updated_at,created_by)
                VALUES('demo',?,?,?,?,?,'demo')
                ON CONFLICT(space_id,occurrence_id) DO UPDATE SET minutes=excluded.minutes,
                    deleted_at=NULL,revision=revision+1,updated_at=excluded.updated_at
                WHERE minutes<>excluded.minutes OR deleted_at IS NOT NULL""",
                (str(uuid4()),key,minutes,now,now))
        else:
            db.execute("""UPDATE local_reminders SET deleted_at=?,updated_at=?,revision=revision+1
                WHERE space_id='demo' AND occurrence_id=? AND deleted_at IS NULL""",(now,now,key))


def due(db,now=None):
    now = now or datetime.now(UTC)
    rows = db.execute("""SELECT r.id,o.revision,o.subject,o.start_local,o.room,o.starts_at,r.minutes
        FROM local_reminders r JOIN occurrences o ON o.space_id=r.space_id AND o.id=r.occurrence_id
        WHERE r.space_id='demo' AND r.deleted_at IS NULL AND o.deleted_at IS NULL AND o.all_day=0
        AND o.starts_at>? AND o.starts_at<=?
        AND NOT EXISTS(SELECT 1 FROM reminder_receipts a WHERE a.space_id=r.space_id AND
            a.reminder_id=r.id AND a.occurrence_revision=o.revision AND a.device_id=?)
        ORDER BY o.starts_at""",(now.isoformat(),(now+timedelta(days=1)).isoformat(),DEVICE))
    return [dict(id=i,revision=rev,name=name,when=start,room=room) for i,rev,name,start,room,utc,mins in rows
            if datetime.fromisoformat(utc)-timedelta(minutes=mins)<=now]


def dismiss(db,request):
    key,rev = request['id'],int(request['revision'])
    with db:
        if any(r['id']==key and r['revision']==rev for r in due(db)):
            db.execute("""INSERT OR IGNORE INTO reminder_receipts VALUES('demo',?,?,?,?)""",
                       (key,rev,DEVICE,datetime.now(UTC).isoformat()))
    return dict(reminders=due(db))
