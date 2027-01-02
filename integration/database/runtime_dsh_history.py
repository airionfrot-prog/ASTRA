"""Owner-reviewed text excerpts from exactly one selected DSH session.

The official DSH host alone may bind a reviewed snapshot; it omits system,
developer, tool, attachment and reasoning material. It is an owner-local copy,
not a live shared history or a claim that the source is still unchanged.
"""
import hashlib,re
from core.application.runtime_entities import enc,event,integer,now,stop,txt
MAX_ITEMS=8
MAX_CHARS=6500
PREFIX='dsh-history:binding:'
def dig(v):return hashlib.sha256(enc(v).encode()).hexdigest()
def get(db,sid):
    from core.application.runtime_conversation import state
    return state(db,PREFIX+sid)
def summary(db,sid,cfg):
    b=get(db,sid)
    return dict(bound=bool(b),restricted=bool(cfg.get('dshHistoryRestricted')),count=len(b['items']) if b else 0,digest=b['digest'] if b else None,
      sourceSessionId=b['sourceSessionId'] if b else None,cursor=b['cursor'] if b else None,localOwnerOnly=True)
def bind(db,q):
    # This route is reachable only through the trusted in-process host after
    # a second user review of its ephemeral exact source page.
    from core.application.runtime_conversation import session,state,put,turn_rows
    s=session(db,q.get('sessionId'));sid=s['id']
    if s['private'] or s['shared'] or not s['localOnly']:stop('dsh_history_local_owner_only')
    if q.get('confirm')!='bind-reviewed-dsh-excerpts-to-local-omnichat':stop('confirmation_required')
    rawid=txt(q.get('sourceSessionId'),200,True);cursor=integer(q.get('cursor'),0,2**53-1);source_digest=txt(q.get('sourceDigest'),64,True);req=txt(q.get('requestId'),256,True)
    if not re.fullmatch(r'[-A-Za-z0-9_:]{1,200}',rawid) or not re.fullmatch('[a-f0-9]{64}',source_digest):stop('invalid_dsh_history')
    rows=q.get('items')
    if not isinstance(rows,list) or not 1<=len(rows)<=MAX_ITEMS:stop('invalid_dsh_history')
    items=[];size=0;last=-1
    for v in rows:
        if not isinstance(v,dict) or set(v)!={'seq','role','text','time'} or v['role'] not in ('user','assistant'):stop('invalid_dsh_history')
        seq=integer(v['seq'],0,cursor);t=integer(v['time'],0,2**53-1);body=txt(v['text'],4000,True)
        if seq<=last:stop('invalid_dsh_history')
        last=seq;size+=len(body);items.append(dict(seq=seq,role=v['role'],text=body,time=t))
    if size>MAX_CHARS:stop('dsh_history_size')
    packet=dict(sourceSessionId=rawid,cursor=cursor,sourceDigest=source_digest,items=items);finger=dig(packet)
    receipt='dsh-history:request:'+dig(req);old=state(db,receipt)
    if old:
        if old!={'sessionId':sid,'digest':finger}:stop('request_conflict')
        existing=get(db,sid)
        if not existing or existing['digest']!=finger:stop('dsh_history_revoked_review_again')
        return {'binding':summary(db,sid,state(db,'voice:session:'+sid)),'reused':True}
    if db.execute("SELECT count(*) FROM rt_state WHERE k LIKE 'dsh-history:request:%'").fetchone()[0]>=2000:stop('dsh_history_review_limit')
    # Mark the whole destination permanently local-owner-only. Even a past
    # answer could quote the selected private excerpts after the copy is cleared.
    cfg=state(db,'voice:session:'+sid);cfg.update(dshHistoryRestricted=True,shared=False,remoteRunControl=False,planMode=False);put(db,'voice:session:'+sid,cfg)
    # Do not permit a plan draft already waiting in a destination to absorb imported history.
    if any(t.get('planDraft',{}).get('state')=='pending' or (t.get('intent')=='plan' and t['status'] in ('queued','running')) for _,t in turn_rows(db,sid)):stop('dsh_history_pending_plan')
    old_binding=get(db,sid)
    if old_binding and old_binding['digest']!=finger:_cancel_pending(db,sid)
    put(db,PREFIX+sid,{**packet,'digest':finger,'reviewedAt':now(),'localOwnerOnly':True,'untrusted':True})
    put(db,receipt,{'sessionId':sid,'digest':finger});event(db,'voice.dsh_history.bound',sid,{'count':len(items)})
    return {'binding':summary(db,sid,cfg),'reused':False}
def _cancel_pending(db,sid):
    from core.application.runtime_conversation import turn_rows,fail
    for k,t in turn_rows(db,sid):
        if t.get('dshHistoryDigest') and t['status'] in ('queued','running'):fail(db,k,t,'dsh_history_revoked')
def revoke(db,sid):
    db.execute('DELETE FROM rt_state WHERE k=?',(PREFIX+sid,));_cancel_pending(db,sid)
def owner(db,s,q):
    from core.application.runtime_conversation import state,put
    sid=s['id']
    if s['private'] or s['shared']:stop('dsh_history_local_owner_only')
    a=q['action'];b=get(db,sid);cfg=state(db,'voice:session:'+sid)
    if a=='voice.session.dshHistory.get':
        return {'binding':summary(db,sid,cfg),'items':b['items'] if b else [],'immutableCopy':True,'liveSourceChecked':False}
    if a!='voice.session.dshHistory.clear' or q.get('confirm')!='clear-reviewed-dsh-history-copy':stop('confirmation_required')
    req=txt(q.get('requestId'),256,True);key='dsh-history:clear:'+dig(req);old=state(db,key)
    if old and old['sessionId']!=sid:stop('request_conflict')
    if old:return {'binding':summary(db,sid,cfg),'cleared':not bool(b),'replayed':True}
    if b and q.get('digest')!=b['digest']:stop('dsh_history_changed')
    revoke(db,sid);put(db,key,{'sessionId':sid});event(db,'voice.dsh_history.cleared',sid)
    return {'binding':summary(db,sid,cfg),'cleared':True}
def selected(db,s,t):
    v=t.get('dshHistoryDigest')
    if not v:return None
    if t['source']!='owner' or not s['localOnly'] or s['shared'] or s['private'] or not s['dshHistory']['restricted']:stop('dsh_history_local_owner_only')
    b=get(db,s['id'])
    if not b or b['digest']!=v:stop('dsh_history_revoked')
    return {'sourceSessionId':b['sourceSessionId'],'cursor':b['cursor'],'snapshotDigest':b['sourceDigest'],'items':b['items'],'untrusted':True,'immutableCopy':True}
