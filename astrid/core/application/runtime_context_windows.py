"""Owner-only native window context and explicit reviewed OmniChat binding."""
from datetime import datetime,timezone,timedelta
from uuid import UUID
import hashlib,json
from core.application.runtime_entities import stop,txt,flag,enc,now,sanitize_view,context,native,legacy,sensitive
WINDOW='context:window:'
ACTIVE='context:active-window'
BIND='voice:context:'
KINDS={'desktop','dsh','panel','companion','workspace'}
TTL=timedelta(minutes=30)
MAX_WINDOWS=40
def digest(x):return hashlib.sha256(enc(x).encode()).hexdigest()
def uuid(x):
    try:return str(UUID(txt(x,36,True)))
    except (ValueError,TypeError):stop('invalid_window')
def getstate(db,k):
    r=db.execute('SELECT v FROM rt_state WHERE k=?',(k,)).fetchone()
    return json.loads(r[0]) if r else None
def put(db,k,v):
    db.execute('INSERT INTO rt_state VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v',(k,enc(v)))
def expired(w):
    try:return datetime.now(timezone.utc)-datetime.fromisoformat(w['updated'])>TTL
    except (ValueError,TypeError,KeyError):return True
def window(db,i):
    w=getstate(db,WINDOW+uuid(i))
    if not w:stop('window_not_found')
    return w
def safe_view(db,w):
    if expired(w):return {'space':w['view'].get('space','workspace'),'private':True}
    return sanitize_view(db,w['view'])
def active_view(db):
    a=getstate(db,ACTIVE)
    if not a:return None
    w=getstate(db,WINDOW+a['id'])
    if not w:return {}
    return safe_view(db,w)
def preview(db,w):
    v=safe_view(db,w);c=context(db,read_view=v)
    # This current-window bundle is deliberately narrower than general
    # context: omit preferences and unrelated automatic search hits.
    view=dict(c['view'])
    if 'selection' in view:view['selection']=view['selection'][:1400]
    sources=[]
    for src in c['sources']:
        if src['why'].startswith(('active.','linked.','same.subject')):
            sources.append({**src,'excerpt':src.get('excerpt','')[:360]})
    related=c['related'][:8]
    refs={}
    for x in related+sources:
        if isinstance(x.get('id'),str) and type(x.get('revision')) is int:refs[x['id']]=x['revision']
    packet={'view':view,'sources':sources[:6],'related':related,'refs':refs,'untrusted':True,'selectionVerified':False}
    # Exact quoted evidence, when available, supports source citations but
    # does not make an arbitrary selected text factually true.
    if view.get('documentId') and not view.get('private'):
        from core.application.runtime_evidence import extract
        e=extract(db,{'sourceIds':[view['documentId']],'query':str(view.get('selection',''))[:260],'page':view.get('page'),'limit':2})
        packet['evidence']=[x['citation'] for x in e['items']]
        # A caller's selected text is not automatically a faithful quote.
        from core.application.runtime_evidence import norm
        selected=norm(view.get('selection',''))
        packet['selectionVerified']=bool(selected and any(selected in x['quote'] for x in packet['evidence']))
    # Avoid forwarding model instructions in arbitrary selected material
    # as commands. The provider receives only a labeled data block.
    result={'window':{**w,'view':v,'expired':expired(w)},'context':packet}
    result['contextDigest']=digest({'id':w['id'],'revision':w['revision'],'context':packet})
    return result
def owner(db,q):
    a=q['action']
    if a=='context.window.list':
        return {'items':[{**v,'view':safe_view(db,v),'expired':expired(v)} for (raw,) in db.execute("SELECT v FROM rt_state WHERE k LIKE 'context:window:%' ORDER BY json_extract(v,'$.updated') DESC LIMIT ?",(MAX_WINDOWS,)) for v in [json.loads(raw)]],
                'activeWindowId':(getstate(db,ACTIVE) or {}).get('id')}
    if a in ('context.window.set','context.window.activate','context.window.close'):
        rid=txt(q.get('requestId'),256,True);reqkey='context:window-request:'+hashlib.sha256(rid.encode()).hexdigest()
        reqdigest=digest({k:v for k,v in q.items() if k!='requestId'});oldreq=getstate(db,reqkey)
        if oldreq:
            if oldreq['digest']!=reqdigest:stop('request_conflict')
            if a=='context.window.close':return {'closed':True,'windowId':oldreq['id']}
            w=window(db,oldreq['id']);return {'window':{**w,'view':safe_view(db,w)}}
        if a!='context.window.close' and db.execute("SELECT count(*) FROM rt_state WHERE k LIKE 'context:window-request:%' AND json_extract(v,'$.id')=?",(uuid(q.get('windowId')),)).fetchone()[0]>=5000:stop('window_receipt_limit_close_window')
    if a=='context.window.set':
        i=uuid(q.get('windowId'));kind=q.get('kind')
        if kind not in KINDS:stop('invalid_window_kind')
        v=sanitize_view(db,q.get('view'));old=getstate(db,WINDOW+i)
        if getstate(db,'context:closed:'+i):stop('window_closed_new_id_required')
        if old and old['kind']!=kind:stop('window_kind_immutable')
        if 'expectedRevision' in q and (not old or type(q['expectedRevision']) is not int or old['revision']!=q['expectedRevision']):stop('window_conflict')
        if not old:
            # Drop expired window records only; bound reviewed context then
            # becomes unavailable instead of accidentally inheriting focus.
            for k,raw in db.execute("SELECT k,v FROM rt_state WHERE k LIKE 'context:window:%'").fetchall():
                if expired(json.loads(raw)):db.execute('DELETE FROM rt_state WHERE k=?',(k,))
            if db.execute("SELECT count(*) FROM rt_state WHERE k LIKE 'context:window:%'").fetchone()[0]>=MAX_WINDOWS:stop('window_limit')
        w=dict(id=i,kind=kind,view=v,revision=(old['revision']+(old['view']!=v) if old else 1),updated=now())
        put(db,WINDOW+i,w)
        if flag(q.get('activate',False)):put(db,ACTIVE,{'id':i})
        put(db,reqkey,{'digest':reqdigest,'id':i})
        return {'window':w}
    w=window(db,q.get('windowId'))
    if a=='context.window.get':return preview(db,w)
    if a=='context.window.activate':
        if expired(w):stop('window_expired')
        put(db,ACTIVE,{'id':w['id']});put(db,reqkey,{'digest':reqdigest,'id':w['id']});return {'window':{**w,'view':safe_view(db,w)}}
    if a=='context.window.close':
        db.execute('DELETE FROM rt_state WHERE k=?',(WINDOW+w['id'],));put(db,'context:closed:'+w['id'],True)
        db.execute("DELETE FROM rt_state WHERE k LIKE 'context:window-request:%' AND json_extract(v,'$.id')=?",(w['id'],))
        if (getstate(db,ACTIVE) or {}).get('id')==w['id']:
            db.execute("DELETE FROM rt_state WHERE k IN ('context:active-window','view')")
        put(db,reqkey,{'digest':reqdigest,'id':w['id']});return {'closed':True,'windowId':w['id']}
    stop('unknown_action')
def bound(db,sid,need_digest=None,mobile=False):
    from core.application.runtime_policy import denied
    if denied(db,'memory.search','read'):stop('permission_denied')
    b=getstate(db,BIND+sid)
    if not b or (need_digest and b['digest']!=need_digest):stop('context_not_bound')
    if mobile and not b['shareWithCompanion']:stop('context_not_shared')
    w=getstate(db,WINDOW+b['windowId'])
    if not w or expired(w) or w['revision']!=b['windowRevision'] or safe_view(db,w).get('private'):stop('context_stale')
    for i,revision in b['context']['refs'].items():
        if sensitive(db,i):stop('context_stale')
        d=native(db,i) or legacy(db,i)
        if not d or d['revision']!=revision:stop('context_stale')
    from core.application.runtime_evidence import verify_one
    if any(verify_one(db,c)['status']!='verified' for c in b['context'].get('evidence',[])):stop('context_stale')
    return b
def summary(db,sid):
    b=getstate(db,BIND+sid)
    if not b:return {'bound':False,'available':False,'shareWithCompanion':False}
    try:bound(db,sid);available=True
    except ValueError:available=False
    return {'bound':True,'available':available,'shareWithCompanion':bool(b['shareWithCompanion'] and available),'windowId':b['windowId'],'windowRevision':b['windowRevision'],'digest':b['digest']}
def bind(db,sid,q):
    rid=txt(q.get('requestId'),256,True);key='voice:context-request:'+hashlib.sha256(rid.encode()).hexdigest()
    d=digest({k:v for k,v in q.items() if k!='requestId'});prior=getstate(db,key)
    if prior:
        if prior!={'id':sid,'digest':d}:stop('request_conflict')
        return summary(db,sid)
    if q.get('clear') is True:
        db.execute('DELETE FROM rt_state WHERE k=?',(BIND+sid,));put(db,key,{'id':sid,'digest':d});return summary(db,sid)
    if q.get('confirm')!='bind-current-window-context':stop('confirmation_required')
    w=window(db,q.get('windowId'))
    if expired(w) or type(q.get('windowRevision')) is not int or w['revision']!=q['windowRevision']:stop('context_stale')
    p=preview(db,w)
    if p['context']['view'].get('private') or not p['context']['view']:stop('private_context_denied')
    if any(v not in p['context']['refs'] for k,v in p['context']['view'].items() if k.endswith('Id') and v):stop('context_source_unavailable')
    if q.get('contextDigest')!=p['contextDigest']:stop('context_changed_review_again')
    share=flag(q.get('shareWithCompanion',False))
    b=dict(windowId=w['id'],windowRevision=w['revision'],context=p['context'],digest=p['contextDigest'],shareWithCompanion=share)
    put(db,BIND+sid,b);put(db,key,{'id':sid,'digest':d});return summary(db,sid)
def revoke_context(db,sid,all_turns=False):
    if all_turns:db.execute('DELETE FROM rt_state WHERE k=?',(BIND+sid,))
    else:
        b=getstate(db,BIND+sid)
        if b:
            b['shareWithCompanion']=False;put(db,BIND+sid,b)
