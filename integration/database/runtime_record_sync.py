"""Selected, expiring two-way record review. All writes remain local owner CAS.

A paired phone can fetch only explicitly selected visible records, then submit
bounded candidate changes; never read the profile or directly mutate it. The
owner reviews the exact base and proposed changes. Record bytes and links not
necessary for the editable projection are never exported.
"""
import hashlib,json,time
from uuid import UUID,uuid5,NAMESPACE_URL
from core.application.runtime_entities import enc,event,inherited_privacy,native,sensitive,save,stop,txt,integer,RuntimeProblem
from core.application import calendar_api as cal
G='record-sync:grant:';P='record-sync:proposal:';MAX_ITEMS=20;MAX_GRANTS=12;MAX_PROPOSALS=64;LIFETIME=1200
KINDS={'native','calendar-event','calendar-task'}
def gid(x):
    try:return str(UUID(txt(x,36,True)))
    except (ValueError,TypeError):stop('record_sync_invalid_id')
def sha(x):return hashlib.sha256(enc(x).encode()).hexdigest()
def get(db,key):
    row=db.execute('SELECT v FROM rt_state WHERE k=?',(key,)).fetchone();return json.loads(row[0]) if row else None
def put(db,key,value):db.execute('INSERT OR REPLACE INTO rt_state VALUES(?,?)',(key,enc(value)))
def selector(v,exact=False):
    keys={'kind','id','revision','digest'} if exact else {'kind','id'}
    if not isinstance(v,dict) or set(v)!=keys or v['kind'] not in KINDS:stop('record_sync_invalid_selection')
    r={'kind':v['kind'],'id':txt(v['id'],180,True)}
    if exact:r.update(revision=integer(v['revision'],1,10**12),digest=txt(v['digest'],64,True))
    return r
def selections(q,exact=False):
    v=q.get('items')
    if not isinstance(v,list) or not 1<=len(v)<=MAX_ITEMS:stop('record_sync_selection_limit')
    rows=[selector(x,exact) for x in v]
    if len({(x['kind'],x['id']) for x in rows})!=len(rows):stop('record_sync_duplicate_selection')
    return rows
def snap(db,kind,i):
    if sensitive(db,i):stop('record_sync_unavailable')
    if kind=='native':
        n=native(db,i)
        if not n or n['kind'] not in ('Note','Task') or inherited_privacy(db,n['meta']) or n['meta'].get('status')=='template':stop('record_sync_unavailable')
        # Do not export arbitrary metadata (paths, references, contacts, grades).
        f={'title':n['title'],'body':n['body']};k=n['kind']
        if k=='Task':
            v=n['meta'].get('status','todo');f['status']='done' if n['meta'].get('done') or v=='done' else 'doing' if v=='doing' else 'todo'
        r={'kind':kind,'entityKind':k,'id':i,'revision':n['revision'],'fields':f,'editable':True}
    elif kind=='calendar-event':
        row=cal.find_event(db,i)
        if not row or row[-1]:stop('record_sync_unavailable')
        e=cal.event_record(row,cal.tz(row[10]));r={'kind':kind,'entityKind':'Event','id':i,'revision':e['revision'],'fields':{'title':e['title'],'location':e['location'],'description':e['description'],'start':e['originalStart'],'end':e['originalEnd'],'allDay':e['allDay'],'timezone':e['eventTimezone']},'editable':e['editable'],'recurring':e['recurring']}
    elif kind=='calendar-task':
        row=cal.find_task(db,i)
        if not row or row[2] not in ('active','done'):stop('record_sync_unavailable')
        e=cal.task_record(row);r={'kind':kind,'entityKind':'Task','id':i,'revision':e['revision'],'fields':{k:e[k] for k in ('title','date','time','minutes','done')},'editable':True}
    else:stop('record_sync_invalid_selection')
    if len(enc(r).encode())>28000:stop('record_sync_record_limit')
    return {**r,'digest':sha(r)}
def matching(db,v):
    r=snap(db,v['kind'],v['id'])
    if r['revision']!=v['revision'] or r['digest']!=v['digest']:stop('record_sync_conflict')
    return r
def grant(db,i):
    i=gid(i);g=get(db,G+i)
    if not g or g.get('revoked') or g['expires']<=int(time.time()):stop('record_sync_grant_unavailable')
    return g
def granted(g,k,i):
    if not any(x['kind']==k and x['id']==i for x in g['items']):stop('record_sync_scope_denied')
def prune_grant(db,g):
    # No old candidate content retained after revocation or expiry.
    if g.get('revoked') or g['expires']<=int(time.time()):
        db.execute('DELETE FROM rt_state WHERE k LIKE ?',(P+g['grantId']+':%',))
        put(db,G+g['grantId'],{'grantId':g['grantId'],'expires':g['expires'],'revoked':True,'requestDigest':g.get('requestDigest'),'items':[]});return True
    return False
def forget(db,i):
    for (raw,) in db.execute('SELECT v FROM rt_state WHERE k LIKE ?',(G+'%',)).fetchall():
        g=json.loads(raw)
        if any(x['id']==i for x in g.get('items',[])):
            g['revoked']=True;prune_grant(db,g)
def cleanup(db):
    for (raw,) in db.execute("SELECT v FROM rt_state WHERE k LIKE ? AND NOT json_extract(v,'$.revoked') AND json_extract(v,'$.expires')<=?",(G+'%',int(time.time()))).fetchall():prune_grant(db,json.loads(raw))
def preview(db,q):return {'items':[snap(db,x['kind'],x['id']) for x in selections(q)]}
def share(db,q):
    if q.get('confirm')!='share-selected-records-for-review':stop('confirmation_required')
    items=selections(q,True);request=txt(q.get('requestId'),180,True);i=str(uuid5(NAMESPACE_URL,'astrid-selected-record-review/'+request));d=sha(items)
    old=get(db,G+i)
    if old:
        if old.get('requestDigest')!=d:stop('record_sync_request_conflict')
        return {'grantId':i,'expires':old['expires'],'active':not old.get('revoked') and old['expires']>int(time.time())}
    rows=[matching(db,x) for x in items]
    if len(enc(rows).encode())>180000:stop('record_sync_selection_bytes')
    if db.execute("SELECT count(*) FROM rt_state WHERE k LIKE ? AND json_extract(v,'$.expires')>? AND NOT json_extract(v,'$.revoked')",(G+'%',int(time.time()))).fetchone()[0]>=MAX_GRANTS:stop('record_sync_grant_limit')
    for k,raw in db.execute('SELECT k,v FROM rt_state WHERE k LIKE ? ORDER BY json_extract(v,\'$.expires\') DESC LIMIT -1 OFFSET 128',(G+'%',)).fetchall():
        if prune_grant(db,json.loads(raw)):db.execute('DELETE FROM rt_state WHERE k=?',(k,))
    g={'grantId':i,'expires':int(time.time())+LIFETIME,'revoked':False,'items':[{'kind':x['kind'],'id':x['id']} for x in items],'requestDigest':d};put(db,G+i,g);event(db,'record.sync.shared',data={'grantId':i,'count':len(items)})
    return {'grantId':i,'expires':g['expires'],'active':True}
def validate_fields(db,r,f):
    if not isinstance(f,dict) or not f or set(f)-set(r['fields']) or len(enc(f).encode())>28000:stop('record_sync_invalid_fields')
    if not r['editable']:stop('record_sync_read_only')
    if r['kind']=='native':
        if 'title' in f:txt(f['title'],300,True)
        if 'body' in f:txt(f['body'],12000)
        if 'status' in f and (r['entityKind']!='Task' or f['status'] not in ('todo','doing','done')):stop('record_sync_invalid_fields')
    elif r['kind']=='calendar-event':
        cal.calendar_event_fields(f,cal.find_event(db,r['id']))
        if r.get('recurring') and ('timezone' in f and f['timezone']!=r['fields']['timezone'] or 'allDay' in f and f['allDay']!=r['fields']['allDay']):stop('record_sync_series_scope')
    else:cal.normalize_task(f,json.loads(cal.find_task(db,r['id'])[5]))
    return dict(f)
def public_proposal(db,p):
    if p.get('status')=='pending':
        try:matching(db,p['base'])
        except RuntimeProblem:return {**{k:p[k] for k in ('proposalId','grantId','digest','base','status')},'status':'conflict'}
    return {k:p[k] for k in ('proposalId','grantId','digest','base','status','fields','result') if k in p}
def remote_state(db,i):
    g=grant(db,i);items=[];available=set();gone=[]
    for x in g['items']:
        try:r=snap(db,x['kind'],x['id']);items.append(r);available.add((x['kind'],x['id']))
        except RuntimeProblem:gone.append(x)
    if len(enc(items).encode())>180000:stop('record_sync_selection_bytes')
    # Remote sees only receipt IDs/status, never old content of hidden records.
    proposals=[]
    for (raw,) in db.execute('SELECT v FROM rt_state WHERE k LIKE ? ORDER BY k LIMIT ?',(P+i+':%',MAX_PROPOSALS)):
        p=json.loads(raw);b=p['base']
        if (b['kind'],b['id']) in available:
            z=public_proposal(db,p);proposals.append({k:z[k] for k in ('proposalId','status','base','result') if k in z})
    return {'grantId':i,'expires':g['expires'],'items':items,'unavailable':gone,'proposals':proposals,'reviewRequired':True}
def submit(db,i,q):
    if not isinstance(q,dict) or set(q)!={'requestId','kind','id','baseRevision','baseDigest','fields'}:stop('record_sync_invalid_proposal')
    g=grant(db,i);v=selector({'kind':q['kind'],'id':q['id'],'revision':q['baseRevision'],'digest':q['baseDigest']},True);granted(g,v['kind'],v['id'])
    r=snap(db,v['kind'],v['id']);rid=gid(q['requestId']);key=P+i+':'+rid;digest=sha({'base':v,'fields':q['fields']});old=get(db,key)
    if old:
        if old['digest']!=digest:stop('record_sync_request_conflict')
        return {'proposalId':old['proposalId'],'status':public_proposal(db,old)['status'],'digest':digest,'reviewRequired':True}
    matching(db,v);f=validate_fields(db,r,q['fields'])
    if db.execute('SELECT count(*) FROM rt_state WHERE k LIKE ?',(P+i+':%',)).fetchone()[0]>=MAX_PROPOSALS:stop('record_sync_proposal_limit')
    p={'proposalId':rid,'grantId':i,'digest':digest,'base':v,'status':'pending','fields':f,'baseFields':r['fields']};put(db,key,p);event(db,'record.sync.proposed',data={'grantId':i,'proposalId':rid});return {'proposalId':rid,'status':'pending','digest':digest,'reviewRequired':True}
def owner_list(db,q):
    grants=[];proposals=[];limit=integer(q.get('limit',8),1,8);offset=integer(q.get('offset',0),0,MAX_GRANTS*MAX_PROPOSALS);seen=0;more=False
    for (raw,) in db.execute('SELECT v FROM rt_state WHERE k LIKE ? ORDER BY json_extract(v,\'$.expires\') DESC LIMIT 128',(G+'%',)).fetchall():
        g=json.loads(raw);expired=prune_grant(db,g);grants.append({'grantId':g['grantId'],'expires':g['expires'],'active':not expired,'items':[] if expired else g['items']})
        if expired:continue
        for (praw,) in db.execute('SELECT v FROM rt_state WHERE k LIKE ? ORDER BY k LIMIT ?',(P+g['grantId']+':%',MAX_PROPOSALS)).fetchall():
            p=json.loads(praw);b=p['base']
            try:r=snap(db,b['kind'],b['id'])
            except RuntimeProblem:db.execute('DELETE FROM rt_state WHERE k=?',(P+g['grantId']+':'+p['proposalId'],));continue
            seen+=1
            if seen<=offset:continue
            if len(proposals)>=limit:more=True;continue
            z=public_proposal(db,p);z['current']=r
            if p.get('status')=='pending':z.update(fields=p['fields'],baseFields=p['baseFields'])
            proposals.append(z)
    return {'grants':grants,'proposals':proposals,'nextOffset':offset+len(proposals) if more else None}
def review(db,q):
    i=gid(q.get('grantId'));pid=gid(q.get('proposalId'));g=grant(db,i);key=P+i+':'+pid;p=get(db,key)
    if q.get('confirm')!='review-selected-record-change' or q.get('decision') not in ('accept','reject'):stop('confirmation_required')
    if not p or q.get('digest')!=p['digest']:stop('record_sync_conflict')
    decision=q['decision'];b=p['base'];granted(g,b['kind'],b['id']);snap(db,b['kind'],b['id'])
    if p['status']!='pending':
        if p['status']!=('accepted' if decision=='accept' else 'rejected'):stop('record_sync_conflict')
        return public_proposal(db,p)
    if decision=='accept':
        r=matching(db,b);f=validate_fields(db,r,p['fields'])
        if b['kind']=='native':
            n=native(db,b['id']);meta=dict(n['meta']);v={k:f[k] for k in ('title','body') if k in f}
            if 'status' in f:meta.update(status=f['status'],done=f['status']=='done')
            save(db,{**n,**v,'meta':meta})
        else:
            req={'id':b['id'],'revision':b['revision'],'fields':f}
            if b['kind']=='calendar-event':cal.mutate_event(db,req,'event_update',transaction=False)
            else:cal.mutate_task(db,req,'task_update',transaction=False)
        result=snap(db,b['kind'],b['id']);p['result']={'revision':result['revision'],'digest':result['digest']};p['status']='accepted'
    else:p['status']='rejected'
    p.pop('fields',None);p.pop('baseFields',None);put(db,key,p);event(db,'record.sync.reviewed',data={'grantId':i,'proposalId':pid,'decision':decision});return public_proposal(db,p)
def owner(db,q):
    a=q['action']
    if a=='record.sync.preview':return preview(db,q)
    if a=='record.sync.share':return share(db,q)
    if a=='record.sync.list':return owner_list(db,q)
    if a=='record.sync.review':return review(db,q)
    if a=='record.sync.revoke':
        i=gid(q.get('grantId'));g=get(db,G+i)
        if q.get('confirm')!='revoke-selected-records' or not g:stop('confirmation_required')
        g['revoked']=True;prune_grant(db,g);event(db,'record.sync.revoked',data={'grantId':i});return {'revoked':True}
    stop('unknown_action')
