"""Shared local calendar API for the desktop IPC, DSH HTTP bridge and agent.

Imported occurrences remain authoritative; personal event edits preserve occurrence
identities. Tasks are projections of the existing Organizer stream, not copies.
"""
import json
from contextlib import nullcontext
from datetime import datetime, date, time, timedelta, UTC
from uuid import uuid4, uuid5, NAMESPACE_URL

from core.application.calendar_time import (
    DEFAULT_ZONE, CalendarError, need, day, tz, bounds, time_fields, wall_string,
)
from core.application.universe import snapshot, sync

MAX_ROWS = 5000
EVENT_FIELDS = {'title','location','description','start','end','allDay','timezone'}
TASK_FIELDS = {'title','date','time','minutes','done'}
ACTIONS = {'range','event_create','event_update','event_delete','task_create','task_update','task_delete'}
OLD_ACTIONS = {'calendar_sources','ics_export','series_preview','series_commit'}


def text(value, maximum, label, required=False, multiline=False):
    need(isinstance(value,str) and len(value)<=maximum, label+': недопустимая длина.')
    value = value.strip()
    need((not required or bool(value)) and not any(ord(c)<32 and not (multiline and c in '\n\r\t') for c in value),
         label+': недопустимый текст.')
    return value


def req_fields(req, required, optional=()):
    need(required <= req.keys() <= required | set(optional) | {'op','action','request_id'},
         'Недопустимые или отсутствующие поля запроса.')


def request_revision(req):
    revision = req.get('revision')
    need(type(revision) is int and revision>0, 'Укажите актуальную редакцию.')
    text(req.get('id'), 200, 'Идентификатор', True)
    return revision


def checked_fields(req, allowed):
    fields = req.get('fields')
    need(isinstance(fields,dict) and bool(fields) and fields.keys()<=allowed, 'Некорректные поля.')
    return fields


def new_id(req, kind):
    rid = req.get('request_id')
    if rid is None:
        return str(uuid4())
    rid = text(rid,512,'Идентификатор операции',True)
    return str(uuid5(NAMESPACE_URL,'astrid-local/calendar/'+kind+'/'+rid))


EVENT_SQL = """SELECT o.id,o.revision,o.origin,o.subject,o.room,o.description,
    o.start_local,o.end_local,o.starts_at,o.ends_at,o.tz,o.all_day,o.cohort,
    o.subgroup,o.anchor,o.schedule_uid,o.recurrence_key,s.definition,o.deleted_at
    FROM occurrences o LEFT JOIN schedules s
      ON s.space_id=o.space_id AND s.uid=o.schedule_uid
    WHERE o.space_id='demo'"""


def event_record(row, zone):
    ident,revision,source,title,loc,description,start,end,a,b,event_zone,all_day,group,subgroup,anchor,uid,key,spec,deleted = row
    if all_day:
        orig_start,orig_end = start,end
        start_utc=end_utc=None
    else:
        start_utc,end_utc=a,b
        left,right = datetime.fromisoformat(a),datetime.fromisoformat(b)
        start,end = wall_string(left.astimezone(zone)),wall_string(right.astimezone(zone))
        original = tz(event_zone)
        orig_start,orig_end = left.astimezone(original).isoformat(),right.astimezone(original).isoformat()
    return dict(id=ident,revision=revision,title=title,location=loc,description=description,
                start=start,end=end,startUtc=start_utc,endUtc=end_utc,
                timezone=zone.key,eventTimezone=event_zone,originalStart=orig_start,originalEnd=orig_end,
                allDay=bool(all_day),source=source,editable=source=='manual' and not deleted,
                recurring=bool(spec and json.loads(spec).get('rule')),group=group,subgroup=subgroup,
                anchor=anchor,scheduleUid=uid)


def event_rows(db, start, end, zone, left, right):
    rows = db.execute(EVENT_SQL+""" AND o.deleted_at IS NULL AND
       ((o.all_day=1 AND o.start_local<? AND o.end_local>?) OR
        (o.all_day=0 AND ?<? AND o.starts_at<? AND o.ends_at>?))
       LIMIT ?""",(end,start,left,right,right,left,MAX_ROWS+1)).fetchall()
    need(len(rows)<=MAX_ROWS,'В диапазоне слишком много событий; сократите диапазон.')
    records = [event_record(r,zone) for r in rows]
    return sorted(records,key=lambda e:(e['start'][:10],not e['allDay'],e['start'],e['startUtc'] or '',e['id']))


def task_record(row):
    ident,revision,status,title,event_day,raw = row
    payload=json.loads(raw)
    clock=payload.get('time') or ''
    if not isinstance(clock,str):
        clock=''
    minutes=payload.get('minutes')
    if type(minutes) is not int or minutes<=0:
        minutes=None
    return dict(id=ident,revision=revision,title=title,date=event_day,time=clock,
                minutes=minutes,done=status=='done',source='organizer',editable=True,
                project=payload.get('project'),course=payload.get('course'),status=status)


TASK_SQL = """SELECT object_id,revision,status,title,event_day,payload FROM astrid_objects
    WHERE stream='organizer' AND kind='task'"""


def calendar_range(db, start, end, timezone=DEFAULT_ZONE):
    zone,left,right=bounds(start,end,timezone)
    events=event_rows(db,start,end,zone,left,right)
    rows=db.execute(TASK_SQL+""" AND status IN ('active','done') AND event_day>=? AND event_day<?
       ORDER BY event_day,json_extract(payload,'$.time'),object_id LIMIT ?""",(start,end,MAX_ROWS+1)).fetchall()
    need(len(rows)<=MAX_ROWS,'В диапазоне слишком много задач; сократите диапазон.')
    return dict(start=start,end=end,timezone=zone.key,events=events,tasks=[task_record(r) for r in rows])


def find_event(db, ident):
    return db.execute(EVENT_SQL+' AND o.id=?',(ident,)).fetchone()


def calendar_event_fields(fields, old=None):
    if old:
        original = event_record(old,tz(old[10]))
        base=dict(title=original['title'],location=original['location'],description=original['description'],
                  start=original['originalStart'],end=original['originalEnd'],
                  timezone=original['eventTimezone'],allDay=original['allDay'])
        if 'allDay' in fields and fields['allDay']!=base['allDay']:
            need({'start','end'}<=fields.keys(),'При смене вида события укажите обе даты.')
        values={**base,**fields}
    else:
        need({'title','start','end'}<=fields.keys(),'Укажите название, начало и конец события.')
        values={'timezone':DEFAULT_ZONE,'allDay':False,'location':'','description':'',**fields}
    title=text(values['title'],200,'Название',True)
    location=text(values['location'],200,'Место')
    description=text(values['description'],12000,'Описание',multiline=True)
    need(type(values['allDay']) is bool,'allDay должен быть логическим значением.')
    zone=tz(values['timezone'])
    start,end,a,b=time_fields(values['start'],values['end'],zone,values['allDay'])
    return title,location,description,start,end,a,b,zone.key,int(values['allDay'])


def update_definition(db,old,values=None):
    """Update an owner's series definition together with that occurrence.
    Imported sources are protected by the caller. A deletion of a one-off
    definition removes its export source while the occurrence remains a tombstone.
    """
    uid,key,raw=old[15:18]
    if not uid or not raw:
        return
    spec=json.loads(raw)
    recurring=bool(spec.get('rule'))
    if values is None:
        if not recurring:
            now=datetime.now(UTC).isoformat()
            db.execute("UPDATE schedules SET deleted_at=?,updated_at=?,revision=revision+1 WHERE space_id='demo' AND uid=?",(now,now,uid))
            return
        spec['moves'].pop(key,None)
        spec['except']=sorted(set(spec['except'])|{key})
    else:
        title,location,description,start,end,a,b,timezone,all_day=values
        if recurring:
            need(timezone==old[10] and all_day==old[11],
                 'У экземпляра серии нельзя менять часовой пояс или вид даты.')
        slot=dict(name=title,room=location,description=description,start=start,end=end)
        if not all_day:
            z=tz(timezone)
            slot.update(startFold=datetime.fromisoformat(a).astimezone(z).fold,
                        endFold=datetime.fromisoformat(b).astimezone(z).fold)
        if recurring:
            spec['moves'][key]=slot
        else:
            spec.update(slot,tz=timezone)
            if all_day:
                spec.pop('startFold',None);spec.pop('endFold',None)
    spec['seq']+=1
    db.execute("""UPDATE schedules SET definition=?,sequence=?,revision=revision+1,updated_at=?
        WHERE space_id='demo' AND uid=?""",(json.dumps(spec,ensure_ascii=False,sort_keys=True,separators=(',',':')),
         spec['seq'],datetime.now(UTC).isoformat(),uid))


def mutate_event(db,req,action,transaction=True):
    if action=='event_create':
        req_fields(req,{'fields'})
        fields=checked_fields(req,EVENT_FIELDS)
        values=calendar_event_fields(fields)
        ident=new_id(req,'event')
    elif action=='event_update':
        req_fields(req,{'id','revision','fields'})
        fields=checked_fields(req,EVENT_FIELDS)
        revision=request_revision(req);ident=req['id']
    else:
        req_fields(req,{'id','revision'})
        revision=request_revision(req);ident=req['id']
    with (db if transaction else nullcontext()):
        if transaction:db.execute('BEGIN IMMEDIATE')
        elif not db.in_transaction:raise RuntimeError('transaction_required')
        old=find_event(db,ident)
        stamp=datetime.now(UTC).isoformat()
        if action=='event_create':
            if old:
                need(not old[-1] and old[2]=='manual' and old[3:12]==values,
                     'Эта операция уже использована.', 'conflict')
            else:
                title,location,description,start,end,a,b,timezone,all_day=values
                db.execute("""INSERT INTO occurrences
                    (space_id,id,origin,external_key,recurrence_key,cohort,subject,room,description,
                     start_local,end_local,starts_at,ends_at,tz,all_day,created_at,updated_at,created_by)
                    VALUES('demo',?,'manual',?,?,?,?,?,?,?,?,?,?,?,?,?,?,'demo')""",
                    (ident,ident,start+'@'+timezone,'',title,location,description,start,end,a,b,timezone,all_day,stamp,stamp))
        else:
            need(bool(old) and not old[-1],'Событие не найдено.','not_found')
            need(old[2]=='manual','Импортированное событие изменяется только через его источник.','protected')
            need(revision==old[1],'Событие уже изменилось. Обновите календарь.','conflict')
            if action=='event_delete':
                update_definition(db,old)
                db.execute("""UPDATE occurrences SET deleted_at=?,updated_at=?,revision=revision+1
                    WHERE space_id='demo' AND id=?""",(stamp,stamp,ident))
                return dict(id=ident,revision=revision+1,deleted=True)
            values=calendar_event_fields(fields,old)
            if old[3:12]!=values:
                update_definition(db,old,values)
                db.execute("""UPDATE occurrences SET subject=?,room=?,description=?,start_local=?,end_local=?,
                    starts_at=?,ends_at=?,tz=?,all_day=?,updated_at=?,revision=revision+1
                    WHERE space_id='demo' AND id=?""",(*values,stamp,ident))
        new=find_event(db,ident)
        return dict(id=ident,revision=new[1],event=event_record(new,tz(new[10])))


def normalize_task(fields, old):
    row=dict(old)
    if 'title' in fields:
        title=text(fields['title'],2000,'Название задачи',True)
        row['text']=title
        if 'name' in row:
            row['name']=title
    elif not old:
        raise CalendarError('Укажите название задачи.')
    if 'date' in fields:
        row['date']=day(fields['date']).isoformat()
    elif not old:
        raise CalendarError('Укажите дату задачи.')
    if 'time' in fields:
        clock=fields['time']
        if clock is None or clock=='':
            row['time']=''
        else:
            need(isinstance(clock,str) and len(clock)==5,'Время задачи: HH:MM.')
            try:
                parsed=time.fromisoformat(clock)
            except ValueError as exc:
                raise CalendarError('Некорректное время задачи.') from exc
            need(parsed.strftime('%H:%M')==clock,'Время задачи: HH:MM.')
            row['time']=clock
    if 'minutes' in fields:
        val=fields['minutes']
        need(val is None or (type(val) is int and 0<=val<=1440),'Длительность задачи: 0–1440 минут.')
        if val:
            row['minutes']=val
        else:
            row.pop('minutes',None)
    if 'done' in fields:
        need(type(fields['done']) is bool,'done должен быть логическим значением.')
        row['done']=fields['done']
    row.setdefault('kind',2);row.setdefault('done',False);row.setdefault('time','')
    return row


def find_task(db,ident):
    return db.execute(TASK_SQL+' AND object_id=?',(ident,)).fetchone()


def mutate_task(db,req,action,transaction=True):
    if action=='task_create':
        req_fields(req,{'fields'})
        fields=checked_fields(req,TASK_FIELDS)
        ident=new_id(req,'task')
    elif action=='task_update':
        req_fields(req,{'id','revision','fields'})
        fields=checked_fields(req,TASK_FIELDS)
        revision=request_revision(req);ident=req['id']
    else:
        req_fields(req,{'id','revision'})
        revision=request_revision(req);ident=req['id']
    # Snapshot before row inspection lets sync's stream revision catch a
    # concurrent modification, even if an external writer bypasses profile().
    snap=snapshot(db,'organizer')
    records=snap.get('data',[])
    old=find_task(db,ident)
    if action=='task_create':
        row=normalize_task(fields,{})
        row['id']=ident
        if old:
            need(old[2] in ('active','done') and json.loads(old[5])==row,'Эта операция уже использована.','conflict')
            return dict(id=ident,revision=old[1],task=task_record(old))
        need(not any(r.get('id')==ident for r in records),'Идентификатор уже существует.','conflict')
        records=[row,*records]
    else:
        need(old is not None and old[2]!='deleted','Задача не найдена.','not_found')
        need(old[2] in ('active','done'),'Это не активная задача.','protected')
        need(revision==old[1],'Задача уже изменена. Обновите календарь.','conflict')
        if action=='task_delete':
            records=[r for r in records if r['id']!=ident]
        else:
            row=normalize_task(fields,json.loads(old[5]))
            records=[row if r['id']==ident else r for r in records]
    try:
        sync(db,{'organizer':dict(rev=snap['rev'],data=records)},transaction=transaction)
    except ValueError as exc:
        if str(exc)=='conflict':
            raise CalendarError('Задачи уже изменились. Обновите календарь.','conflict') from exc
        raise
    saved=find_task(db,ident)
    if action=='task_delete':
        return dict(id=ident,revision=saved[1],deleted=True)
    return dict(id=ident,revision=saved[1],task=task_record(saved))


def handle(db, folder, request):
    need(isinstance(request,dict),'Нужен JSON-объект.')
    action=request.get('action')
    need(isinstance(action,str),'Неизвестное действие календаря.')
    if action in OLD_ACTIONS:
        from core.application.schedules import handle as legacy
        from core.application.imports import Problem
        try:
            return legacy(db,folder,{k:v for k,v in request.items() if k!='op'})
        except CalendarError:
            raise
        except Problem as exc:
            raise CalendarError(str(exc)) from exc
        except (ValueError,TypeError,KeyError,AttributeError,IndexError,OverflowError,RuntimeError) as exc:
            raise CalendarError('Проверьте даты, время и формат файла iCalendar.') from exc
        except ImportError as exc:
            raise CalendarError('Установите зависимости календаря из requirements.lock.') from exc
    need(action in ACTIONS,'Неизвестное действие календаря.')
    if action=='range':
        req_fields(request,{'start','end'},{'timezone'})
        return calendar_range(db,request['start'],request['end'],request.get('timezone',DEFAULT_ZONE))
    if action.startswith('event_'):
        return mutate_event(db,request,action)
    return mutate_task(db,request,action)

