"""Incremental owner-paired recording transfer. No arbitrary asset presence probe.
Existing originals/marks are immutable source receipts, not overwrite targets.
Only append-only new marks on the same recorded original are admitted. A change
or disappearance of a prior source requires an explicit new capture/review.
"""
from __future__ import annotations
import base64,hashlib,hmac,json,re,secrets
from uuid import UUID
from core.adapters.storage import profile
from core.api.desktop import dispatch
from core.application.runtime_entities import native,sensitive,enc
CHUNK=768*1024;MAX_PLANS=16

def dg(v):return hashlib.sha256(enc(v).encode()).hexdigest()
def normalize(q):
    if not isinstance(q,dict) or set(q)!={'id','title','audio','durationMs','marks','recordedAt'}:raise ValueError('recording fields')
    i=str(UUID(q['id']));title=q['title'];a=q['audio'];d=q['durationMs'];stamp=q['recordedAt'];marks=q['marks']
    if not isinstance(title,str) or not 1<=len(title.strip())<=250 or not isinstance(a,str) or not re.fullmatch('[a-f0-9]{64}',a) or type(d)!=int or not 0<d<=604800000 or type(stamp)!=int or not 0<stamp<10**13 or not isinstance(marks,list) or len(marks)>500:raise ValueError('recording fields')
    normal=[];seen=set()
    for m in marks:
        if not isinstance(m,dict) or set(m)-{'id','timeMs','text','photo'} or not {'id','timeMs'}<=set(m):raise ValueError('mark fields')
        mid=str(UUID(m['id']));ms=m['timeMs'];text=m.get('text','');photo=m.get('photo')
        if mid in seen or type(ms)!=int or not 0<=ms<=d or not isinstance(text,str) or len(text)>2000 or photo is not None and (not isinstance(photo,str) or not re.fullmatch('[a-f0-9]{64}',photo)):raise ValueError('mark fields')
        seen.add(mid);normal.append(dict(id=mid,timeMs=ms,text=text,photo=photo))
    n=dict(id=i,title=title.strip(),audio=a,durationMs=d,recordedAt=stamp,marks=normal)
    # Match the original version's manifest digest for exact legacy retries.
    legacy=dg([n['title'],a,d,stamp,normal]);header=dg([n['title'],a,d,stamp])
    return n,legacy,header

def load(db,i):
    row=db.execute('SELECT v FROM rt_state WHERE k=?',('orbit:sync:'+i,)).fetchone()
    try:return json.loads(row[0]) if row else None
    except (ValueError,TypeError):raise ValueError('sync receipt invalid')
def put_state(db,i,state):
    with db:db.execute('INSERT OR REPLACE INTO rt_state VALUES(?,?)',('orbit:sync:'+i,enc(state)))
def receipt_entity(db,request_id):
    row=db.execute('SELECT response FROM rt_receipt WHERE id=?',(request_id,)).fetchone()
    if not row:return None
    try:return json.loads(row[0]).get('entity') or json.loads(row[0]).get('recording')
    except (ValueError,AttributeError):return None

def original_stat(db,ref,expect):
    row=db.execute('SELECT digest,size,mime,ready FROM astrid_assets WHERE ref=?',(ref,)).fetchone()
    if not row or not row[3] or row[0]!=expect:return None
    h=hashlib.sha256();size=0;idx=0
    for part,b in db.execute('SELECT part,bytes FROM astrid_asset_parts WHERE ref=? ORDER BY part',(ref,)):
        if part!=idx:return None
        h.update(b);size+=len(b);idx+=1
    if size!=row[1] or h.hexdigest()!=expect:return None
    return {'size':size,'mime':row[2]}

def valid_completed(db,s,n,header):
    if s.get('forgotten') or s.get('header')!=header or s.get('audio')!=n['audio']:raise ValueError('recording review required')
    record=s.get('recordingId');e=native(db,record) if isinstance(record,str) else None
    if not e or sensitive(db,record) or e['kind']!='Recording' or e['title']!=n['title'] or e['meta'].get('status')!='stopped' or e['meta'].get('audioRef')!='media:'+n['audio'] or e['meta'].get('durationMs')!=n['durationMs'] or e['meta'].get('capturedAtMs')!=n['recordedAt']:raise ValueError('recording review required')
    rows={m['id']:m for m in n['marks']};prior=s.get('marks',{})
    for mid,old in prior.items():
        if mid not in rows or old['digest']!=dg(rows[mid]):raise ValueError('recording review required')
        item=native(db,old['entityId'])
        m=rows[mid];want_photo='media:'+m['photo'] if m.get('photo') else None
        if not item or sensitive(db,old['entityId']) or item['meta'].get('recordingId')!=record or item['kind']!=('Photo' if want_photo else 'Bookmark') or item['body']!=m['text'] or item['meta'].get('timeMs')!=m['timeMs'] or item['meta'].get('photoRef')!=want_photo:raise ValueError('recording review required')
    return prior

def supplied_type(relay,h):return relay.staged[h][2] if h in relay.staged else None

def negotiate(relay,q):
    relay.check_time();n,digest,header=normalize(q);i=n['id'];needed={n['audio']:'audio/'};needed.update({m['photo']:'image/' for m in n['marks'] if m['photo']})
    with profile(relay.folder) as db:
        s=load(db,i);old=db.execute('SELECT v FROM rt_state WHERE k=?',('orbit:manifest:'+i,)).fetchone();old=old[0] if old else None
        prior={};known={};pending=s.get('pendingDigest') if s else None
        if pending and pending!=digest:raise ValueError('unfinished transfer requires exact retry')
        if s and s.get('recordingId'):
            prior=valid_completed(db,s,n,header)
            known={n['audio']:'audio/'};known.update({v['photo']:'image/' for v in prior.values() if v.get('photo')})
        elif s and s.get('forgotten'):raise ValueError('recording review required')
        elif old:
            # Legacy receipt: require original identity/digest and actual start record,
            # never reconstruct a deleted record merely because its old key exists.
            if old!=digest:raise ValueError('recording review required')
            le=receipt_entity(db,'orbit-upload:'+i+':start')
            if not le or not native(db,le['id']) or sensitive(db,le['id']):raise ValueError('recording review required')
        missing=[]
        for h,prefix in sorted(needed.items()):
            if h in relay.staged and supplied_type(relay,h).startswith(prefix):continue
            # Only original hashes from this already-authorized recording's
            # stored receipt can be reused across pairing sessions. Unknown
            # hashes always requested, even if they happen to exist elsewhere.
            if h in known:
                st=original_stat(db,'media:'+h,h)
                if st and st['mime'].startswith(prefix):continue
            missing.append(h)
        plan_id=secrets.token_urlsafe(24)
        if len(relay.incremental_plans)>=MAX_PLANS:raise ValueError('too many active plans')
        relay.incremental_plans[plan_id]=dict(manifest=n,digest=digest,header=header,base=dg(s) if s else None,legacy=old,prior=prior,needed=needed,missing=missing)
        return {'planId':plan_id,'manifestDigest':digest,'missing':missing,'alreadyCommitted':bool(s and s.get('manifestDigest')==digest and s.get('recordingId')),'appendOnly':True}

def install_asset(relay,db,h,prefix):
    if h not in relay.staged or not supplied_type(relay,h).startswith(prefix):raise ValueError('missing selected transfer bytes')
    path,size,mime=relay.staged[h];ref='media:'+h;known=original_stat(db,ref,h)
    if not known:
        with path.open('rb') as f:
            for part in range((size+CHUNK-1)//CHUNK):
                relay.check_time();b=f.read(CHUNK);dispatch(db,relay.folder,dict(op='asset',action='put',ref=ref,digest=h,size=size,mime=mime,part=part,data=base64.b64encode(b).decode()))
        dispatch(db,relay.folder,dict(op='asset',action='finish',ref=ref,digest=h))
    got=original_stat(db,ref,h)
    if not got or got['size']!=size or not got['mime'].startswith(prefix):raise ValueError('selected bytes not verified')
    return got

def apply(relay,q):
    relay.check_time()
    if not isinstance(q,dict) or set(q)!={'planId','manifestDigest'} or not isinstance(q['planId'],str):raise ValueError('plan fields')
    plan=relay.incremental_plans.get(q['planId'])
    if not plan or q['manifestDigest']!=plan['digest']:raise ValueError('stale transfer plan')
    n,digest,header=plan['manifest'],plan['digest'],plan['header'];i=n['id'];prefix='orbit-upload:'+i+':'
    with profile(relay.folder) as db:
        current=load(db,i);old=db.execute('SELECT v FROM rt_state WHERE k=?',('orbit:manifest:'+i,)).fetchone();old=old[0] if old else None
        if current and current.get('recordingId') and current.get('manifestDigest')==digest:
            valid_completed(db,current,n,header)
            # Return exact receipt only after verifying all scoped original bytes.
            for h,p in plan['needed'].items():
                if not original_stat(db,'media:'+h,h):raise ValueError('stored source requires review')
            relay.incremental_plans.pop(q['planId'],None);return {**current['receipt'],'reused':True,'newMarks':0}
        if (dg(current) if current else None)!=plan['base'] or old!=plan['legacy']:raise ValueError('stale transfer plan')
        for h in plan['missing']:
            if h not in relay.staged:raise ValueError('missing selected transfer bytes')
        # Reserve a single exact manifest before independent asset/receipt writes.
        # Interrupted retries may resume only with that same digest.
        state=dict(current or {'header':header,'audio':n['audio'],'recordingId':None,'marks':{}});state['pendingDigest']=digest
        if state.get('header')!=header:raise ValueError('recording review required')
        put_state(db,i,state)
        def call(op,action,**kw):return dispatch(db,relay.folder,dict(op=op,action=action,**kw))
        for h,p in plan['needed'].items():
            if h in relay.staged:install_asset(relay,db,h,p)
            else:
                got=original_stat(db,'media:'+h,h)
                if not got or not got['mime'].startswith(p):raise ValueError('stored source requires review')
        prior=state.get('marks',{});record=state.get('recordingId')
        if record:
            valid_completed(db,state,n,header)
        else:
            # Existing idempotency receipts make a crash between initial steps safe.
            # No record is created until the originally selected bytes are verified.
            record=call('runtime','recording.begin',requestId=prefix+'start',title=n['title'],audioRef='media:'+n['audio'],offline=True)['recording']['id']
        new_count=0;marks={}
        for m in n['marks']:
            k=m['id'];d=dg(m);oldmark=prior.get(k)
            if oldmark:marks[k]=oldmark;continue
            e=call('runtime','recording.mark',requestId=prefix+'mark:'+k,recordingId=record,timeMs=m['timeMs'],text=m['text'],**({'photoRef':'media:'+m['photo']} if m['photo'] else {}))['entity']
            marks[k]={'digest':d,'photo':m['photo'],'entityId':e['id']};new_count+=1
        snap=call('runtime','entity.get',id=record)['entity']
        if snap['meta'].get('status')=='capturing':call('runtime','recording.finish',requestId=prefix+'finish',recordingId=record,durationMs=n['durationMs'])
        snap=call('runtime','entity.get',id=record)['entity']
        if snap['meta'].get('capturedAtMs') is None:call('runtime','entity.save',requestId=prefix+'capture-date',entity={**snap,'meta':{**snap['meta'],'capturedAtMs':n['recordedAt'],'device':'Android ORBIT'}})
        size=original_stat(db,'media:'+n['audio'],n['audio'])['size']
        receipt={'id':record,'sha256':n['audio'],'size':size,'marks':len(marks)}
        # Do not publish a completed receipt until the actual identity/source is valid.
        state=dict(header=header,audio=n['audio'],recordingId=record,marks=marks,manifestDigest=digest,receipt=receipt)
        valid_completed(db,state,n,header)
        with db:
            db.execute('INSERT OR REPLACE INTO rt_state VALUES(?,?)',('orbit:sync:'+i,enc(state)))
            db.execute('INSERT OR REPLACE INTO rt_state VALUES(?,?)',('orbit:manifest:'+i,digest))
        relay.incremental_plans.pop(q['planId'],None)
        return {**receipt,'reused':False,'newMarks':new_count}
