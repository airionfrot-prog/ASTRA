"""Small local, opt-in automations and read-only recording/agenda summaries.
No timer can grant permission to communicate or run a physical device.
"""
from datetime import datetime,timedelta,timezone
from zoneinfo import ZoneInfo
import json
from core.application.runtime_entities import stop,txt,obj,integer,flag,get,save,event,enc,now,native
def automation(db,q):
    name=txt(q.get('title'),200,True);mode=q.get('trigger')
    if mode not in ('daily_agenda','daily_review','new_recording'):stop('unsupported_trigger')
    m={'trigger':mode,'enabled':flag(q.get('enabled',True))}
    if mode in ('daily_agenda','daily_review'):
        try:ZoneInfo(txt(q.get('timezone','Europe/Moscow'),128,True))
        except Exception:stop('invalid_timezone')
        m.update(hour=integer(q.get('hour',19),0,23),timezone=q.get('timezone','Europe/Moscow'))
    i=save(db,dict(kind='Automation',title=name,meta=m))['id']
    cursor=db.execute('SELECT coalesce(max(seq),0) FROM rt_event').fetchone()[0]
    db.execute('INSERT INTO rt_state VALUES(?,?)',('rule:'+i,enc({'seq':cursor})))
    return {'id':i,'enabled':m['enabled'],'trigger':mode}
def evaluate(db,enqueue,instant=None):
    instant=instant or datetime.now(timezone.utc)
    rows=db.execute("SELECT id,meta FROM rt_entity WHERE kind='Automation' AND deleted=0 AND private=0 AND json_extract(meta,'$.enabled')=1 ORDER BY updated ASC LIMIT 100").fetchall()
    for i,raw in rows:
        meta=json.loads(raw);mode=meta.get('trigger');key='rule:'+i
        stored=db.execute('SELECT v FROM rt_state WHERE k=?',(key,)).fetchone();state=json.loads(stored[0]) if stored else {}
        next_state=dict(state);job=None
        if mode in ('daily_agenda','daily_review'):
            local=instant.astimezone(ZoneInfo(meta['timezone']));today=local.date().isoformat()
            if local.hour<meta['hour'] or state.get('done')==today:continue
            tomorrow=local.date()+timedelta(days=1)
            if mode=='daily_review':
                job=enqueue(db,'attention.review',{'date':today,'timezone':meta['timezone']},{},parent=i)
            else:job=enqueue(db,'organizer.tomorrow',{'start':tomorrow.isoformat(),'end':(tomorrow+timedelta(days=1)).isoformat(),'timezone':meta['timezone']},{},parent=i)
            next_state['done']=today
        elif mode=='new_recording':
            row=db.execute("SELECT seq,entity FROM rt_event WHERE topic='recording.completed' AND seq>? ORDER BY seq LIMIT 1",(state.get('seq',0),)).fetchone()
            if not row:continue
            next_state['seq']=row[0]
            if native(db,row[1]):job=enqueue(db,'recording.get_transcript',{'recordingId':row[1]}, {},parent=i)
        else:continue
        db.execute('INSERT INTO rt_state VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v',(key,enc(next_state)))
        if job:event(db,'automation.queued',i,{'runId':job['id']});return job['id']
    return None
def device(db,q):
    d=get(db,q.get('id'),True)
    if d['kind']!='Device' or d.get('origin'):stop('invalid_kind')
    state=q.get('state')
    if state not in ('connected','disconnected','unknown'):stop('invalid')
    src=q.get('source')
    if src not in ('system','browser','manual','wear','pin'):stop('invalid_source')
    d['meta'].update(connection=state,observed=now(),source=src)
    if 'battery' in q:d['meta']['battery']=integer(q['battery'],0,100)
    caps=q.get('capabilities',[])
    if not isinstance(caps,list) or len(caps)>30:stop('invalid')
    d['meta']['capabilities']=[txt(s,80,True) for s in caps];d=save(db,d)
    event(db,'device.'+state,d['id'],{'source':src})
    return {'entity':d,'requiresFallbackNotice':state=='disconnected'}
def privacy(db,q):
    # Only the first-party UI can perform this permanent operation (runtime_agent is denied).
    i=txt(q.get('id'),180,True)
    if q.get('confirmId')!=i:stop('confirmation_required')
    row=db.execute('SELECT revision,meta FROM rt_entity WHERE id=?',(i,)).fetchone()
    if not row:stop('not_found')
    if row[0]!=q.get('revision'):stop('conflict')
    from core.application.runtime_entities import seal_descendants
    seal_descendants(db,i)
    from core.application.runtime_record_sync import forget as revoke_record_sync
    revoke_record_sync(db,i)
    # Opaque deny marker has no material, contacts, titles or original contents.
    db.execute('INSERT OR IGNORE INTO rt_state VALUES(?,?)',('forgotten-source:'+i,'true'))
    # Preserve only an opaque asset identity deny marker, not the filename or
    # bytes. Otherwise deleting the final private row could expose its PDF
    # passages through another still-visible alias.
    meta=json.loads(row[1])
    for ref in (meta.get('assetRef'),meta.get('photoRef'),meta.get('audioRef')):
        if isinstance(ref,str):
            import hashlib
            db.execute('INSERT OR IGNORE INTO rt_state VALUES(?,?)',('forgotten-asset:'+hashlib.sha256(ref.encode()).hexdigest(),'true'))

    db.execute('DELETE FROM rt_fts WHERE id=?',(i,));db.execute('DELETE FROM rt_vec WHERE id=?',(i,))
    db.execute('DELETE FROM rt_link WHERE a=? OR b=?',(i,i));db.execute('DELETE FROM rt_version WHERE id=?',(i,))
    db.execute('DELETE FROM rt_event WHERE entity=?',(i,))
    # Removed data must not be discoverable via mutation replay, queued arguments,
    # completed results, retained proposal data or an active context snapshot.
    # A forgotten selected capture/mark must be non-resurrectable through
    # either the incremental or old replay route. Retain only capture ID deny
    # keys, not original digests, names, payloads, or source content.
    captures=set()
    for key, in db.execute("SELECT k FROM rt_state WHERE k LIKE 'orbit:sync:%' AND instr(v,?)>0",(i,)):captures.add(key.removeprefix('orbit:sync:'))
    for req, in db.execute("SELECT id FROM rt_receipt WHERE id LIKE 'orbit-upload:%' AND instr(response,?)>0",(i,)):
        if len(req.split(':'))>=3:captures.add(req.split(':')[1])
    for cap in captures:
        db.execute('INSERT OR REPLACE INTO rt_state VALUES(?,?)',('orbit:sync:'+cap,enc({'forgotten':True})))
        db.execute('DELETE FROM rt_state WHERE k=?',('orbit:manifest:'+cap,))
    db.execute('DELETE FROM rt_receipt WHERE instr(response,?)>0',(i,))
    db.execute("UPDATE rt_run SET result=NULL,args='{}',state='cancelled',error='source_forgotten' WHERE instr(args,?)>0 OR instr(coalesce(result,''),?)>0",(i,i))
    db.execute("UPDATE rt_proposal SET args='{}',reason='Источник удалён',status='cancelled' WHERE instr(args,?)>0",(i,))
    db.execute("DELETE FROM rt_state WHERE k=? OR k='view' AND instr(v,?)>0",('rule:'+i,i))
    db.execute("DELETE FROM rt_state WHERE k LIKE 'semantic:%' AND instr(v,?)>0",(i,))
    # A deletion must never be undone by a queued plan referring to the source.
    for key,raw in db.execute("SELECT k,v FROM rt_state WHERE k LIKE 'plan:%' AND instr(v,?)>0",(i,)).fetchall():
        plan=json.loads(raw);plan.update(state='cancelled',error='source_forgotten',sourceView={},contextRefs={},title='Источник удалён')
        for step in plan.get('steps',[]):step['args']={};step['state']='cancelled'
        db.execute('UPDATE rt_state SET v=? WHERE k=?',(enc(plan),key))
    db.execute("DELETE FROM rt_state WHERE k=? OR k LIKE ? OR k LIKE 'voice:share:%' AND json_extract(v,'$.id')=?",('voice:session:'+i,'voice:turn:'+i+':%',i))
    db.execute("DELETE FROM rt_state WHERE k=? OR (k LIKE 'dsh-history:request:%' OR k LIKE 'dsh-history:clear:%') AND json_extract(v,'$.sessionId')=?",('dsh-history:binding:'+i,i))
    db.execute("UPDATE rt_state SET v=? WHERE k LIKE 'voice:begin:%' AND json_extract(v,'$.id')=?",(enc({'id':i,'forgotten':True}),i))
    for key,raw in db.execute("SELECT k,v FROM rt_state WHERE k LIKE 'voice:turn:%' AND instr(v,?)>0",(i,)).fetchall():
        turn=json.loads(raw)
        if i not in turn.get('contextRefs',{}) and i not in enc(turn.get('planDraft',{})) and i not in turn.get('text',''):continue
        for field in ('answer','planDraft','lease','leaseUntil','retryAt','contextRefs','contextDigest'):turn.pop(field,None)
        turn.update(text='',status='error',error='source_forgotten',forgotten=True,updated=now())
        db.execute('UPDATE rt_state SET v=? WHERE k=?',(enc(turn),key))
    db.execute("DELETE FROM rt_state WHERE (k LIKE 'context:window:%' OR k LIKE 'voice:context:%' OR k LIKE 'voice:context-request:%' OR k LIKE 'voice:plan-mode:%' OR k LIKE 'voice:plan-decision:%') AND instr(v,?)>0",(i,))
    db.execute('DELETE FROM rt_entity WHERE id=?',(i,))
    event(db,'privacy.forgotten');return {'forgotten':True,'originalExternalFileRemoved':False}

def attention(db,q):
    """Bounded, local-only evidence. No dispatch, delivery, private files or mutation."""
    from datetime import date,time
    from core.application.calendar_api import calendar_range
    from core.application.runtime_entities import sensitive
    try:
        day=date.fromisoformat(txt(q.get('date'),10,True));zone=ZoneInfo(txt(q.get('timezone'),100,True))
    except (ValueError,TypeError,KeyError):stop('invalid_day_or_timezone')
    if not 1901<=day.year<=9900:stop('invalid_day_or_timezone')
    lower=(day-timedelta(days=30)).isoformat();upper=(day+timedelta(days=7)).isoformat();today=day.isoformat()
    endtime=datetime.combine(day+timedelta(days=1),time.min,zone).astimezone(timezone.utc)
    instant=min(endtime,datetime.now(timezone.utc));starttime=instant-timedelta(hours=24)
    cal=calendar_range(db,today,upper,zone.key)
    alerts=[];clipped=False
    def add(kind,**x):
        nonlocal clipped
        if len(alerts)>=50:clipped=True
        else:alerts.append(dict(kind=kind,**x))
    timed=sorted((e for e in cal['events'] if not e['allDay']),key=lambda e:(e['startUtc'],e['id']))
    if len(timed)>180:clipped=True
    for i,a in enumerate(timed[:180]):
        for b in timed[i+1:180]:
            if b['startUtc']>=a['endUtc']:break
            add('calendar_overlap',ids=[a['id'],b['id']],titles=[a['title'],b['title']],startUtc=b['startUtc'],endUtc=min(a['endUtc'],b['endUtc']))
    # Do not project private/explicitly excluded legacy Organizer data into a model response.
    rows=db.execute("""SELECT object_id,title,event_day FROM astrid_objects WHERE stream='organizer' AND kind='task'
        AND status='active' AND event_day>=? AND event_day<? AND coalesce(json_extract(payload,'$.private'),0)=0
        AND coalesce(json_extract(payload,'$.excluded'),0)=0 ORDER BY event_day,object_id LIMIT 151""",(lower,upper)).fetchall()
    rows+=db.execute("""SELECT id,title,substr(CASE WHEN json_extract(meta,'$.seriesOccurrence') IS NOT NULL THEN json_extract(meta,'$.date') ELSE coalesce(json_extract(meta,'$.due'),json_extract(meta,'$.date')) END,1,10) AS dt
        FROM rt_entity WHERE kind IN ('Task','Exam') AND deleted=0 AND private=0 AND coalesce(json_extract(meta,'$.excluded'),0)=0
        AND coalesce(json_extract(meta,'$.status'),'') NOT IN ('done','cancelled','completed','template') AND coalesce(json_extract(meta,'$.done'),0)=0
        AND dt>=? AND dt<? ORDER BY dt,id LIMIT 151""",(lower,upper)).fetchall()
    if len(rows)>150:clipped=True
    for i,t,d in sorted(rows,key=lambda a:(a[2],a[0]))[:150]:
        if sensitive(db,i):continue
        try:date.fromisoformat(d)
        except (ValueError,TypeError):continue
        add('past_due' if d<today else 'due_today' if d==today else 'upcoming',ids=[i],titles=[t],date=d)
    if day<=datetime.now(zone).date():
        src=db.execute("""SELECT id,title,created FROM rt_entity WHERE NOT private AND NOT deleted AND kind IN ('Source','Note','File')
            AND coalesce(json_extract(meta,'$.excluded'),0)=0 AND created>=? AND created<? ORDER BY created DESC,id LIMIT 51""",
            (starttime.isoformat(timespec='milliseconds'),instant.isoformat(timespec='milliseconds'))).fetchall()
        if len(src)>50:clipped=True
        for i,t,at in src[:50]:
            if not sensitive(db,i):add('material_added',ids=[i],titles=[t],at=at)
    if day==datetime.now(zone).date():
        # Never include arguments, results, recipient names, old logs or file contents.
        runs=db.execute("SELECT id,tool,state FROM rt_run WHERE state IN ('error','waiting_approval') ORDER BY updated DESC,id LIMIT 51").fetchall()
        if len(runs)>50:clipped=True
        for i,t,s in runs[:50]:add('run_attention',ids=[i],tool=t,state=s)
    return dict(items=alerts,date=today,timezone=zone.key,truncated=clipped,lookAheadDays=7,lookBackDays=30,
                recentMaterialHours=24,sent=False,requiresUserChoice=True)

def materialize(db,q):
    from datetime import date
    template=get(db,q.get('seriesId'),True)
    rule=template['meta'].get('seriesRule')
    if template['kind']!='Task' or template['meta'].get('status')!='template' or not isinstance(rule,dict):stop('invalid_series')
    freq=rule.get('freq');interval=integer(rule.get('interval',1),1,8)
    if freq not in ('daily','weekly'):stop('unsupported_recurrence')
    def day(v):
        try:return date.fromisoformat(txt(v,10,True)) if len(v)==10 else stop('invalid_date')
        except (ValueError,TypeError):stop('invalid_date')
    anchor=day(rule.get('anchor'));until_value=rule.get('until') or template['meta'].get('until');until=day(until_value) if until_value else None;dates=q.get('dates')
    if not isinstance(dates,list) or not 1<=len(dates)<=31 or len(set(str(x) for x in dates))!=len(dates):stop('invalid_dates')
    items=[];created=reused=suppressed=0
    for d in sorted(day(v) for v in dates):
        delta=(d-anchor).days
        if (until and d>until) or not 0<=delta<=3660 or delta%(interval*(7 if freq=='weekly' else 1)):stop('outside_recurrence')
        key='task-series:'+template['id']+':'+d.isoformat()
        old=db.execute('SELECT v FROM rt_state WHERE k=?',(key,)).fetchone()
        if old:
            item=native(db,json.loads(old[0]),True)
            if item:items.append(item);reused+=1
            else:suppressed+=1
            continue
        meta={k:v for k,v in template['meta'].items() if k not in ('seriesRule','due','date','completedAt','done','status','pinned')}
        meta.update(date=d.isoformat(),status='open',seriesId=template['id'],seriesOccurrence=d.isoformat(),done=False)
        item=save(db,dict(kind='Task',title=template['title'],body=template['body'],meta=meta,private=template['private']))
        db.execute('INSERT INTO rt_state VALUES(?,?)',(key,enc(item['id'])))
        items.append(item);created+=1
    return {'items':items,'created':created,'reused':reused,'suppressed':suppressed}
