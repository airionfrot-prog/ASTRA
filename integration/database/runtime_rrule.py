"""Bounded RFC 5545 wall-time task series, with explicit DST and RDATE/EXDATE.
No task writes happen until an owner materializes previewed occurrence keys.
"""
from datetime import datetime,date,time,timedelta,timezone
from zoneinfo import ZoneInfo
from core.application.runtime_entities import stop,txt,native,get,save,enc
import json,re
UTC=timezone.utc
KEYS={'FREQ','COUNT','UNTIL','INTERVAL','BYSECOND','BYMINUTE','BYHOUR','BYDAY','BYMONTHDAY','BYYEARDAY','BYWEEKNO','BYMONTH','BYSETPOS','WKST'}
FREQS={'YEARLY','MONTHLY','WEEKLY','DAILY','HOURLY','MINUTELY','SECONDLY'}
LIMIT=1000

def day(s):
    try:
        if not isinstance(s,str) or not re.fullmatch(r'\d{4}-\d{2}-\d{2}',s):stop('invalid_date')
        d=date.fromisoformat(s)
        if not 1901<=d.year<=9890:stop('invalid_date')
        return d
    except (ValueError,TypeError):stop('invalid_date')

def stamp(s,allow_date=True):
    try:
        if not isinstance(s,str) or len(s)>40:stop('invalid_date')
        if len(s)==10 and allow_date:return datetime.combine(day(s),time.min)
        d=datetime.fromisoformat(s)
        if not 1901<=d.year<=9890 or d.microsecond:stop('invalid_date')
        return d
    except (ValueError,TypeError):stop('invalid_date')

def local_valid(w,z,fold):
    valid=[]
    for f in (0,1):
        a=w.replace(tzinfo=z,fold=f);u=a.astimezone(UTC)
        if u.astimezone(z).replace(tzinfo=None)==w and u not in valid:valid.append(u)
    if not valid:return None
    return max(valid) if fold=='later' else min(valid)

def rule_template(db,i):
    t=get(db,i,True);r=t['meta'].get('seriesRule')
    if t['kind']!='Task' or t['meta'].get('status')!='template' or not isinstance(r,dict):stop('invalid_series')
    return t,r

def parse(r):
    raw=txt(r.get('rrule'),1200,True).upper()
    if raw.startswith('RRULE:'):raw=raw[6:]
    if not re.fullmatch(r'[A-Z0-9;=,+-]+',raw):stop('invalid_recurrence')
    fields=raw.split(';');parts={}
    for f in fields:
        k,sep,v=f.partition('=')
        if not sep or k not in KEYS or not v or k in parts:stop('invalid_recurrence')
        parts[k]=v
    freq=parts.get('FREQ')
    if freq not in FREQS:stop('invalid_recurrence')
    try:
        from dateutil.rrule import rrulestr
    except ImportError:stop('recurrence_adapter_required')
    try:
        zone=ZoneInfo(txt(r.get('timezone','Europe/Moscow'),128,True))
        fold=r.get('fold','earlier')
        if fold not in ('earlier','later'):stop('invalid_fold')
        anchor=stamp(r.get('dtstart'));all_day=len(r['dtstart'])==10
        if anchor.tzinfo:stop('local_dtstart_required')
        count=int(parts.pop('COUNT')) if 'COUNT' in parts else None
        if count is not None and not 1<=count<=5000:stop('recurrence_count_limit')
        until=parts.pop('UNTIL',None)
        if until:
            if count is not None:stop('count_and_until')
            if re.fullmatch(r'\d{8}',until):until=datetime.strptime(until,'%Y%m%d').replace(hour=23,minute=59,second=59)
            elif re.fullmatch(r'\d{8}T\d{6}Z?',until):
                zulu=until.endswith('Z');until=datetime.strptime(until.removesuffix('Z'),'%Y%m%dT%H%M%S').replace(tzinfo=UTC if zulu else None)
            else:stop('invalid_until')
            if until.replace(tzinfo=None)<anchor:stop('invalid_until')
        if not 1<=int(parts.get('INTERVAL','1'))<=3660:stop('invalid_interval')
        # Prevent huge generated sets; dateutil still validates all RFC fields.
        n=1
        for key in ('BYHOUR','BYMINUTE','BYSECOND'):
            if key in parts:n*=len(parts[key].split(','))
        if n>64 or any(len(v.split(','))>366 for v in parts.values()):stop('recurrence_density_limit')
        if all_day and (freq in ('HOURLY','MINUTELY','SECONDLY') or any(k in parts for k in ('BYHOUR','BYMINUTE','BYSECOND'))):stop('invalid_all_day_rule')
        lists={}
        for k in ('exdates','rdates'):
            vals=r.get(k,[])
            if not isinstance(vals,list) or len(vals)>366:stop('recurrence_exception_limit')
            lists[k]=[(s,stamp(s)) for s in vals]
        return dict(zone=zone,fold=fold,anchor=anchor,all_day=all_day,count=count,until=until,freq=freq,parts=parts,rrulestr=rrulestr,**lists)
    except (ValueError,TypeError,KeyError,OverflowError):stop('invalid_recurrence')

def occurrences(r,start,end):
    p=parse(r);z=p['zone'];anchor=p['anchor'];fold=p['fold'];all_day=p['all_day']
    if not 0<(end-start).days<=366 or abs((end-anchor.date()).days)>3661:stop('recurrence_window_limit')
    low=datetime.combine(start,time.min);high=datetime.combine(end,time.min);freq=p['freq'];count=p['count'];until=p['until']
    # dateutil iterates from DTSTART; subday frequency therefore receives a
    # finite, separately bounded horizon even if COUNT is small.
    horizon={'SECONDLY':1,'MINUTELY':14,'HOURLY':180}.get(freq,3661)
    if (end-anchor.date()).days>horizon:stop('recurrence_density_limit')
    if all_day:
        def identity(w,u):return w.date().isoformat()
    else:
        def identity(w,u):return u.isoformat()
    def before_until(w,u):
        return until is None or (u<=until if until.tzinfo else w<=until)
    def excluded(w,u):
        return any((d.date()==w.date() if len(s)==10 else d.astimezone(UTC)==u if d.tzinfo else d==w) for s,d in p['exdates'])
    result={};truncated=False
    def add(w,u):
        nonlocal truncated
        if not low<=w<high or excluded(w,u):return
        k=identity(w,u)
        if len(result)>=LIMIT and k not in result:truncated=True;return
        result[k]=dict(occurrenceKey=k,date=w.date().isoformat(),localStart=w.date().isoformat() if all_day else w.isoformat(),startUtc=None if all_day else u.isoformat(),timezone=z.key,allDay=all_day)
    # COUNT applies before EXDATE, but ignores nonexistent local times.
    bound=high-timedelta(seconds=1)
    if until:
        wall=until.astimezone(z).replace(tzinfo=None) if until.tzinfo else until
        bound=min(bound,wall+timedelta(days=1) if until.tzinfo else wall)
    if anchor<=bound:
        try:
            parts=';'.join(k+'='+v for k,v in p['parts'].items())
            rr=p['rrulestr']('RRULE:'+parts,dtstart=anchor,compatible=False)
            # Build the bounded version instead of relying on iterator break:
            # impossible rules then stop at our local window, not year 9999.
            rr=rr.replace(until=bound)
            seen=0;scanned=0
            for w in rr:
                scanned+=1
                if scanned>250000:stop('recurrence_density_limit')
                u=local_valid(w,z,fold)
                if u is None or not before_until(w,u):continue
                seen+=1
                if count is not None and seen>count:break
                add(w,u)
                if truncated:break
        except (ValueError,OverflowError,TypeError):stop('invalid_recurrence')
    # Explicit RDATE is unioned independent of COUNT/UNTIL, as in RFC 5545.
    for s,d in p['rdates']:
        if len(s)==10 and not all_day:d=datetime.combine(d.date(),anchor.time())
        if all_day and len(s)!=10:stop('invalid_all_day_rdate')
        w=d.astimezone(z).replace(tzinfo=None) if d.tzinfo else d
        u=d.astimezone(UTC) if d.tzinfo else local_valid(w,z,fold)
        if u:add(w,u)
    return sorted(result.values(),key=lambda x:x['occurrenceKey']),truncated

def preview(db,q):
    t,r=rule_template(db,q.get('seriesId'));start=day(q.get('start'));end=day(q.get('end'))
    if 'rrule' not in r:
        # Legacy date-only engine remains supported for migrated profiles.
        from core.application.runtime_entities import integer
        anchor=day(r.get('anchor'));freq=r.get('freq')
        if freq not in ('daily','weekly'):stop('invalid_recurrence')
        span=integer(r.get('interval',1),1,8)*(7 if freq=='weekly' else 1)
        if not 0<(end-start).days<=366:stop('recurrence_window_limit')
        until=r.get('until') or t['meta'].get('until')
        items=[]
        for i in range((end-start).days):
            d=start+timedelta(days=i);delta=(d-anchor).days
            if 0<=delta<=3660 and delta%span==0 and (not until or d<=day(until)):items.append(dict(occurrenceKey=d.isoformat(),date=d.isoformat(),localStart=d.isoformat(),startUtc=None,allDay=True))
        trunc=False
    else:
        items,trunc=occurrences(r,start,end)
        if t['meta'].get('until'):items=[i for i in items if day(i['date'])<=day(t['meta']['until'])]
    for x in items:
        old=db.execute('SELECT v FROM rt_state WHERE k=?',('task-series:'+t['id']+':'+x['occurrenceKey'],)).fetchone()
        x['existing']=json.loads(old[0]) if old else None
        x['suppressed']=bool(old and not native(db,x['existing'],True))
    return {'items':items,'truncated':trunc}

def materialize(db,q):
    t,r=rule_template(db,q.get('seriesId'));keys=q.get('occurrences')
    if 'rrule' not in r:
        from core.application.runtime_flows import materialize as legacy
        return legacy(db,{**q,'dates':keys})
    if not isinstance(keys,list) or not 1<=len(keys)<=31 or any(not isinstance(k,str) or not 1<=len(k)<=40 for k in keys) or len(set(keys))!=len(keys):stop('invalid_dates')
    zone=parse(r)['zone'];expected={}
    for k in keys:
        d=stamp(k)
        if d.tzinfo:d=d.astimezone(zone).replace(tzinfo=None)
        lo=d.date();res=preview(db,{'seriesId':t['id'],'start':lo.isoformat(),'end':(lo+timedelta(days=1)).isoformat()})
        matches=[x for x in res['items'] if x['occurrenceKey']==k]
        if len(matches)!=1:stop('outside_recurrence')
        expected[k]=matches[0]
    items=[];created=reused=suppressed=0
    for k,x in sorted(expected.items()):
        key='task-series:'+t['id']+':'+k;old=db.execute('SELECT v FROM rt_state WHERE k=?',(key,)).fetchone()
        if old:
            item=native(db,json.loads(old[0]),True)
            if item:items.append(item);reused+=1
            else:suppressed+=1
            continue
        meta={k:v for k,v in t['meta'].items() if k not in ('seriesRule','due','date','completedAt','done','status','pinned','until')}
        meta.update(date=x['date'],localStart=x['localStart'],due=x['startUtc'] or x['date'],timezone=x['timezone'],status='open',seriesId=t['id'],seriesOccurrence=k,done=False)
        item=save(db,dict(kind='Task',title=t['title'],body=t['body'],meta=meta,private=t['private']))
        db.execute('INSERT INTO rt_state VALUES(?,?)',(key,enc(item['id'])))
        items.append(item);created+=1
    return {'items':items,'created':created,'reused':reused,'suppressed':suppressed}
