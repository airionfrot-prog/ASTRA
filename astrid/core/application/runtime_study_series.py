"""Owner-armed, bounded recurring study tasks.
The immutable RRULE occurrence identity survives a moved due date. No existing
materialized/deleted/completed task is overwritten or recreated by the worker.
"""
from datetime import datetime,timedelta,timezone,date,time
from zoneinfo import ZoneInfo
import json
from core.application.runtime_entities import stop,txt,integer,flag,native,get,save,enc,now,event,sensitive,RuntimeProblem
from core.application.runtime_rrule import day,stamp,parse,local_valid,rule_template,preview
PREFIX='study-series:'
MAX_SERIES=100

def current(db,i):
    row=db.execute('SELECT v FROM rt_state WHERE k=?',(PREFIX+i,)).fetchone()
    return json.loads(row[0]) if row else None

def describe(db,c):
    t=native(db,c['seriesId'],True)
    return {**c,'title':t['title'] if t else 'Серия недоступна','templateRevision':t['revision'] if t else None,'needsReview':not t or t['revision']!=c['revision'] or sensitive(db,c['seriesId'])}

def list_configs(db):
    return {'items':[describe(db,json.loads(v)) for (v,) in db.execute("SELECT v FROM rt_state WHERE k LIKE 'study-series:%' ORDER BY k LIMIT ?",(MAX_SERIES,))]}

def occurrence(db,t,r,key):
    d=stamp(key);p=parse(r);z=p['zone']
    local=d.astimezone(z).date() if d.tzinfo else d.date()
    x=preview(db,{'seriesId':t['id'],'start':local.isoformat(),'end':(local+timedelta(days=1)).isoformat()})
    found=next((x for x in x['items'] if x['occurrenceKey']==key),None)
    if not found:stop('outside_recurrence')
    return found

def override(db,t,r,x):
    if not isinstance(x,dict) or set(x)-{'occurrenceKey','action','date','localStart'}:stop('invalid_override')
    key=txt(x.get('occurrenceKey'),40,True);base=occurrence(db,t,r,key)
    action=x.get('action')
    if action=='skip':
        if set(x)!={'occurrenceKey','action'}:stop('invalid_override')
        return {'occurrenceKey':key,'action':action}
    if action!='move':stop('invalid_override')
    p=parse(r);newday=day(x.get('date'));old=day(base['date'])
    if abs((newday-old).days)>31:stop('override_window_limit')
    if base['allDay']:
        if x.get('localStart') not in (None,newday.isoformat()):stop('invalid_override')
        start=newday.isoformat();due=start
    else:
        w=stamp(x.get('localStart') or newday.isoformat()+'T'+base['localStart'].split('T')[1]);
        if w.tzinfo or w.date()!=newday:stop('invalid_override')
        u=local_valid(w,p['zone'],p['fold'])
        if not u:stop('override_nonexistent_wall_time')
        start=w.isoformat();due=u.isoformat()
    return dict(occurrenceKey=key,action=action,date=newday.isoformat(),localStart=start,due=due)

def configure(db,q):
    i=txt(q.get('seriesId'),180,True);t,r=rule_template(db,i)
    if 'rrule' not in r:stop('canonical_rrule_required')
    if sensitive(db,i):stop('private_series_denied')
    if t['revision']!=q.get('revision'):stop('conflict')
    if q.get('confirm')!='enable-local-materializer':stop('confirmation_required')
    enabled=flag(q.get('enabled'));horizon=integer(q.get('horizonDays'),1,60);values=q.get('overrides',[])
    if not isinstance(values,list) or len(values)>100:stop('override_limit')
    p=parse(r)
    # Subhour series could create hundreds of student tasks; require manual preview.
    if p['freq'] in ('SECONDLY','MINUTELY','HOURLY'):stop('auto_series_density_limit')
    overrides=[override(db,t,r,x) for x in values]
    if len({x['occurrenceKey'] for x in overrides})!=len(overrides):stop('duplicate_override')
    prev=current(db,i)
    if not prev and db.execute("SELECT count(*) FROM rt_state WHERE k LIKE 'study-series:%'").fetchone()[0]>=MAX_SERIES:stop('series_limit')
    c=dict(seriesId=i,revision=t['revision'],enabled=enabled,horizonDays=horizon,timezone=p['zone'].key,overrides=overrides,updated=now(),lastScan=None,lastResult=None)
    db.execute('INSERT OR REPLACE INTO rt_state VALUES(?,?)',(PREFIX+i,enc(c)));event(db,'study.series.configured',i,{'enabled':enabled})
    return {'config':describe(db,c)}

def materialize_one(db,t,x):
    key='task-series:'+t['id']+':'+x['occurrenceKey']
    if db.execute('SELECT 1 FROM rt_state WHERE k=?',(key,)).fetchone():return False
    meta={k:v for k,v in t['meta'].items() if k not in ('seriesRule','due','date','completedAt','done','status','pinned','until')}
    meta.update(date=x['date'],localStart=x['localStart'],due=x['due'],timezone=x['timezone'],status='open',seriesId=t['id'],seriesOccurrence=x['occurrenceKey'],done=False,generatedBy='study-series')
    item=save(db,dict(kind='Task',title=t['title'],body=t['body'],meta=meta,private=False))
    db.execute('INSERT INTO rt_state VALUES(?,?)',(key,enc(item['id'])))
    return True

def evaluate(db,instant=None):
    instant=instant or datetime.now(timezone.utc)
    # Serialize occurrence identity against explicit owner materialization.
    if not db.in_transaction:db.execute('BEGIN IMMEDIATE')
    rows=db.execute("SELECT v FROM rt_state WHERE k LIKE 'study-series:%' AND json_extract(v,'$.enabled')=1 ORDER BY coalesce(json_extract(v,'$.lastScan'),'') LIMIT ?",(MAX_SERIES,)).fetchall()
    for (raw,) in rows:
        c=json.loads(raw);i=c['seriesId'];t=native(db,i,True)
        if not t or t['revision']!=c['revision'] or sensitive(db,i):
            c.update(enabled=False,lastResult={'error':'template_changed_review_again'},updated=now());db.execute('UPDATE rt_state SET v=? WHERE k=?',(enc(c),PREFIX+i));event(db,'study.series.review',i);return {'seriesId':i,'created':0,'review':True}
        local=instant.astimezone(ZoneInfo(c['timezone']));today=local.date();daykey=today.isoformat()
        if c.get('lastScan')==daykey:continue
        db.execute('SAVEPOINT study_materialize')
        try:
            # Include nearby base dates for approved moves across a sliding boundary.
            end=today+timedelta(days=c['horizonDays']+1);r=t['meta']['seriesRule']
            lo=today-timedelta(days=31);hi=end+timedelta(days=31)
            result=preview(db,{'seriesId':i,'start':lo.isoformat(),'end':hi.isoformat()})
            if result['truncated']:stop('auto_series_density_limit')
            overrides={x['occurrenceKey']:x for x in c['overrides']};created=remaining=skipped=0
            for x in result['items']:
                move=overrides.get(x['occurrenceKey'],{});a=move.get('action')
                if a=='skip':skipped+=1;continue
                if x['existing']:continue
                if a=='move':x={**x,**{k:move[k] for k in ('date','localStart','due')}}
                else:x={**x,'due':x['startUtc'] or x['date']}
                if not today<=day(x['date'])<end:continue
                if created>=20:remaining+=1;continue
                if materialize_one(db,t,x):created+=1
            c.update(lastScan=None if remaining else daykey,lastResult=dict(created=created,remaining=remaining,skipped=skipped),updated=now())
            db.execute('UPDATE rt_state SET v=? WHERE k=?',(enc(c),PREFIX+i));event(db,'study.series.materialized',i,{'created':created,'remaining':remaining});db.execute('RELEASE study_materialize');return {'seriesId':i,'created':created,'remaining':remaining}
        except RuntimeProblem as exc:
            db.execute('ROLLBACK TO study_materialize');db.execute('RELEASE study_materialize')
            c.update(enabled=False,lastResult={'error':str(exc)},updated=now());db.execute('UPDATE rt_state SET v=? WHERE k=?',(enc(c),PREFIX+i));event(db,'study.series.review',i);return {'seriesId':i,'created':0,'review':True}
    return None
