"""Plan calendar changes before atomically updating stable occurrences."""
import hashlib
import json
from datetime import datetime, UTC
from uuid import uuid4
from pathlib import Path

from core.application.imports import Problem
from core.application.ical import clean, decode, encode, expand, LIMIT
from core.domain.lesson import ZONE
from core.application.calendar_time import DEFAULT_ZONE, tz, time_fields


def dump(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'))


def local_slot(form,all_day):
    if all_day:
        start,end = form['day'],form['until_day']
    else:
        start,end = (form['day']+'T'+form[k]+':00' for k in ('start','end'))
    return dict(start=start,end=end,room=clean(form['room']))


def inputs(db,form):
    mode = form['mode']
    if mode=='import':
        feed = clean(form['feed'],70)
        if not feed:
            raise Problem('Укажите постоянное название источника.')
        return 'ics:'+feed,decode(form['text'])
    if mode=='create':
        rule = {}
        if form['frequency']:
            bi = form['frequency']=='BIWEEKLY'
            rule = dict(freq='WEEKLY' if bi else form['frequency'],interval=2 if bi else 1,count=int(form['count']))
        spec = dict(**local_slot(form,'all_day' in form),name=clean(form['name']),group=clean(form['group']),
                    subgroup=clean(form['subgroup'],50),anchor=clean(form['anchor'],10),
                    uid='',seq=0,rule=rule,moves={},**{'except':[]})
        return 'manual',[spec]
    if mode not in ('move','skip'):
        raise Problem('Неизвестная операция.')
    row = db.execute("""SELECT s.definition,o.recurrence_key,o.revision,o.subject,o.description
        FROM occurrences o JOIN schedules s ON s.space_id=o.space_id AND s.uid=o.schedule_uid
        WHERE o.space_id='demo' AND o.id=? AND o.deleted_at IS NULL AND s.origin='manual'""",(form['id'],)).fetchone()
    if not row or str(row[2])!=form['revision']:
        raise Problem('Обновите расписание и выберите занятие заново.')
    raw,key,_,name,description = row
    spec = json.loads(raw)
    spec['seq']+=1
    if mode=='skip':
        if not spec['rule']:
            raise Problem('Выберите дату в серии.')
        spec['moves'].pop(key,None)
        spec['except'] = sorted(set(spec['except'])|{key})
    else:
        slot = local_slot(form,len(spec['start'])==10)
        if spec['rule']:
            spec['moves'][key] = dict(**slot,name=name,description=description)
        else:
            spec.update(slot)
            spec.pop('startFold',None);spec.pop('endFold',None)
    return 'manual',[spec]


def utc(s):
    # Kept for older callers, in the default zone.
    return datetime.fromisoformat(s).replace(tzinfo=ZONE).astimezone(UTC).isoformat()


def occurrence_values(spec,slot):
    timezone=spec.get('tz',DEFAULT_ZONE)
    all_day=int(len(slot['start'])==10)
    start,end,a,b=time_fields(slot['start'],slot['end'],tz(timezone),bool(all_day),
                              slot.get('startFold'),slot.get('endFold'))
    return (slot['name'],slot['room'],start,end,spec['group'],spec['subgroup'],spec['anchor'],all_day,
            slot.get('description',spec.get('description','')),timezone,a,b)


def store(db,origin,spec,slots,old):
    now = datetime.now(UTC).isoformat()
    if not spec['uid']:
        spec['uid'] = str(uuid4())+'@astrid.local'
    uid = spec['uid']
    db.execute("""INSERT INTO schedules(space_id,uid,origin,definition,sequence,created_at,updated_at,created_by)
        VALUES('demo',?,?,?,?,?,?,'demo')
        ON CONFLICT(space_id,uid) DO UPDATE SET definition=excluded.definition,sequence=excluded.sequence,
        revision=schedules.revision+1,updated_at=excluded.updated_at""",(uid,origin,dump(spec),spec['seq'],now,now))
    for key,prior in old.items():
        if key not in slots and not prior[-1]:
            db.execute("""UPDATE occurrences SET deleted_at=?,updated_at=?,revision=revision+1
                WHERE space_id='demo' AND id=?""",(now,now,prior[0]))
    for key,slot in slots.items():
        before = old.get(key)
        values = occurrence_values(spec,slot)
        if before and before[1:-1]==values and not before[-1]:
            continue
        if before:
            db.execute("""UPDATE occurrences SET subject=?,room=?,start_local=?,end_local=?,cohort=?,subgroup=?,
                anchor=?,all_day=?,description=?,tz=?,starts_at=?,ends_at=?,updated_at=?,revision=revision+1,deleted_at=NULL
                WHERE space_id='demo' AND id=?""",(*values,now,before[0]))
        else:
            ident = str(uuid4())
            db.execute("""INSERT INTO occurrences(space_id,id,origin,external_key,recurrence_key,schedule_uid,
                subject,room,start_local,end_local,cohort,subgroup,anchor,all_day,description,tz,starts_at,ends_at,
                created_at,updated_at,created_by) VALUES('demo',?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,'demo')""",
                (ident,origin,ident,key,uid,*values,now,now))


def display(start):
    return '.'.join(reversed(start[:10].split('-')))+(' · весь день' if len(start)==10 else ' '+start[11:16])


def plan(db,form,commit=None):
    origin,specs = inputs(db,form)
    state = db.execute("""SELECT id,revision,deleted_at FROM occurrences WHERE space_id='demo' ORDER BY id""").fetchall()
    versions = db.execute("SELECT uid,revision FROM schedules WHERE space_id='demo' ORDER BY uid").fetchall()
    token = hashlib.sha256(dump([form,state,versions]).encode()).hexdigest()
    if commit is not None and token!=commit:
        raise Problem('Календарь изменился. Вернитесь назад и повторите предпросмотр.')
    lines,warnings,changes = [],[],[]
    active = db.execute("""SELECT schedule_uid,subject,starts_at,ends_at FROM occurrences
        WHERE space_id='demo' AND deleted_at IS NULL AND all_day=0""").fetchall()
    updated = {s['uid'] for s in specs}
    busy = [(uid,name,a,b) for uid,name,a,b in active if uid not in updated]
    total = 0
    dates = []
    unchanged = 0
    for spec in specs:
        uid = spec['uid']
        existing = db.execute("SELECT origin,definition,sequence,deleted_at FROM schedules WHERE space_id='demo' AND uid=?",(uid,)).fetchone()
        if existing and existing[3]:
            raise Problem('Серия была удалена. Используйте новый UID для нового события.')
        if existing and json.loads(existing[1])==spec:
            busy.extend(item for item in active if item[0]==uid)
            unchanged+=1
            continue
        if uid.endswith('@astrid.local') and db.execute("""SELECT 1 FROM occurrences WHERE space_id='demo'
            AND id=? AND schedule_uid IS NULL""",(uid.split('@')[0],)).fetchone():
            unchanged+=1
            continue
        if spec['seq']<0 or spec['seq']>2147483647:
            raise Problem('Указан неверный номер редакции.')
        if existing and (existing[0]!=origin or spec['seq']<existing[2]):
            raise Problem('UID принадлежит другому календарю или редакция устарела. Проверьте источник.')
        slots = expand(spec)
        total+=len(slots)
        if total>LIMIT or len(specs)>LIMIT:
            raise Problem('За одну операцию допускается до 500 занятий.')
        prior = db.execute("""SELECT recurrence_key,id,subject,room,start_local,end_local,cohort,subgroup,anchor,
            all_day,description,tz,starts_at,ends_at,deleted_at FROM occurrences WHERE space_id='demo' AND schedule_uid=?""",(uid,)).fetchall()
        old = {r[0]:r[1:] for r in prior}
        if not spec['rule'] and slots and len(old)==1:
            slots = {next(iter(old)):next(iter(slots.values()))}
        for key,item in old.items():
            if key not in slots and not item[-1]:
                lines.append('Исключить · '+display(item[3])+' · '+item[1])
                dates.append(item[3][:10])
        for key,slot in slots.items():
            first,last = slot['start'],slot['end']
            values=occurrence_values(spec,slot)
            prior_slot = old.get(key)
            if len(first)>10:
                a,b = values[-2:]
                if any(a<y and b>x for _,_,x,y in busy):
                    warnings.append('Пересечение · '+display(first)+' · '+slot['name'])
                busy.append((uid,slot['name'],a,b))
            if prior_slot and not prior_slot[-1] and prior_slot[1:-1]==values:
                continue
            prefix = display(prior_slot[3])+' → ' if prior_slot else 'Добавить · '
            lines.append(prefix+display(first)+' — '+(last[11:16] if len(last)>10 else display(last)+' (не включая)')+
                         ' · '+slot['name']+' · '+slot['room'])
            dates.append(first[:10])
        if existing and json.loads(existing[1]).get('rule') and not spec['rule']:
            raise Problem('Замена повторяющейся серии одиночным событием требует отдельной сверки.')
        changes.append((spec,slots,old))
    if commit is None:
        return dict(token=token,lines=lines,warnings=warnings[:20],count=len(changes),
                    summary=f'Изменений в календаре · {len(lines)}. Без изменений · {unchanged} серий и событий.')
    for spec,slots,old in changes:
        store(db,origin,spec,slots,old)
    return dict(date=min(dates) if dates else specs[0]['start'][:10],message=f'Сохранено событий и серий · {len(changes)}')


def sources(db):
    origins = db.execute("""SELECT origin FROM occurrences WHERE space_id='demo' AND deleted_at IS NULL
        UNION SELECT origin FROM schedules WHERE space_id='demo' AND deleted_at IS NULL ORDER BY origin""")
    return [dict(key=k,label={'manual':'Личный календарь','fixture':'Учебные снимки'}.get(k,k)) for k, in origins]


def export(db,folder,source):
    specs = [json.loads(row[0]) for row in db.execute(
        "SELECT definition FROM schedules WHERE space_id='demo' AND origin=? AND deleted_at IS NULL ORDER BY uid",(source,))]
    rows = db.execute("""SELECT id,revision,subject,cohort,room,start_local,end_local,tz,description,starts_at,ends_at,all_day FROM occurrences
        WHERE space_id='demo' AND origin=? AND schedule_uid IS NULL AND deleted_at IS NULL""",(source,))
    for ident,revision,name,group,room,start,end,timezone,description,a,b,all_day in rows:
        spec=dict(uid=ident+'@astrid.local',seq=revision-1,name=name,group=group,room=room,start=start,
                  end=end,tz=timezone,description=description,subgroup='',anchor='',rule={},moves={},**{'except':[]})
        if not all_day:
            z=tz(timezone)
            spec.update(startFold=datetime.fromisoformat(a).astimezone(z).fold,endFold=datetime.fromisoformat(b).astimezone(z).fold)
        specs.append(spec)
    if not specs:
        raise Problem('Календарь пуст.')
    data = encode(specs)
    output = Path(folder) / 'exports'
    output.mkdir(exist_ok=True)
    path = output / f'calendar-{uuid4()}.ics'
    with path.open('xb') as stream:
        stream.write(data)
    return dict(path=str(path),count=len(specs))


def handle(db,folder,request):
    action = request['action']
    if action=='calendar_sources' and len(request)==1:
        return dict(sources=sources(db))
    if action=='ics_export' and set(request)=={'action','source'}:
        return export(db,folder,request['source'])
    expected = {'action','payload'}
    if action=='series_commit':
        expected.add('token')
    if set(request)!=expected:
        raise ValueError
    form = json.loads(request['payload'])
    if not isinstance(form,dict) or not all(isinstance(v,str) for v in form.values()):
        raise ValueError
    with db:
        db.execute('BEGIN IMMEDIATE')
        return plan(db,form,request.get('token'))
