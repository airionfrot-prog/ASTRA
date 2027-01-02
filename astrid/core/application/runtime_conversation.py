"""Owner-authorized, isolated text companion sessions.
Only an in-process trusted provider worker claims turns. No old chat retrieval,
tools, files, shell, external actions or arbitrary runtime RPC from the relay.
"""
from datetime import datetime,timedelta,timezone
from uuid import UUID
import hashlib,json,secrets
from core.application.runtime_entities import stop,txt,flag,enc,now,save,native,sensitive,integer,event
from core.application.runtime_models import routes
from core.application import runtime_context_windows as windows
from core.application import runtime_dsh_history as dsh
MAX_SESSIONS=200
MAX_TURNS=500
MAX_TEXT=12000
MAX_ANSWER=120000
LEASE_SECONDS=660

def uuid(value):
    try:return str(UUID(txt(value,36,True)))
    except (ValueError,TypeError,AttributeError):stop('invalid_id')
def state(db,k):
    row=db.execute('SELECT v FROM rt_state WHERE k=?',(k,)).fetchone()
    return json.loads(row[0]) if row else None
def put(db,k,v):
    db.execute('INSERT INTO rt_state VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v',(k,enc(v)))
def session(db,i,remote=False):
    i=uuid(i);e=native(db,i,True);s=state(db,'voice:session:'+i)
    if not e or e['kind']!='Conversation' or not s:stop('session_not_found')
    private=sensitive(db,i)
    if remote and (private or not s['shared'] or s.get('dshHistoryRestricted')):stop('session_not_shared')
    return dict(id=i,title=e['title'],provider=s['provider'],capability=s['capability'],localOnly=s['localOnly'],shared=bool(s['shared'] and not private and not s.get('dshHistoryRestricted')),private=private,created=e['created'],planMode=bool(s.get('planMode',False) and not private),remoteRunControl=bool(s.get('remoteRunControl',False) and s['shared'] and not private),context={k:v for k,v in windows.summary(db,i).items() if k in ('bound','available','shareWithCompanion')},dshHistory=dsh.summary(db,i,s) if not remote and not private else {'bound':False,'restricted':False})
def begin(db,q):
    rid=txt(q.get('requestId'),256,True);key='voice:begin:'+hashlib.sha256(rid.encode()).hexdigest()
    title=txt(q.get('title'),200,True);provider=txt(q.get('provider'),100,True);cap=q.get('capability','chat')
    local=flag(q.get('localOnly',True))
    if cap not in ('chat','reason'):stop('unsupported_capability')
    if not local and q.get('confirm')!='allow-remote-model-for-this-session':stop('confirmation_required')
    if q.get('private') is True:stop('private_model_session_denied')
    digest=hashlib.sha256(enc([title,provider,cap,local]).encode()).hexdigest();old=state(db,key)
    if old:
        if old.get('forgotten'):stop('session_not_found')
        if old['digest']!=digest:stop('request_conflict')
        return {'session':session(db,old['id'])}
    choices=next(x['order'] for x in routes(db)['routes'] if x['capability']==cap)
    if not any(x['provider']==provider and (not local or x['local']) for x in choices):stop('no_model')
    if db.execute("SELECT COUNT(*) FROM rt_state WHERE k LIKE 'voice:session:%'").fetchone()[0]>=MAX_SESSIONS:stop('session_limit')
    e=save(db,dict(kind='Conversation',title=title,meta={'voiceBridge':True},body=''))
    put(db,'voice:session:'+e['id'],dict(provider=provider,capability=cap,localOnly=local,shared=False))
    put(db,key,dict(id=e['id'],digest=digest))
    return {'session':session(db,e['id'])}
def turn_context(db,t):
    if not t.get('contextDigest'):return None
    return windows.bound(db,t['sessionId'],t['contextDigest'],mobile=t['source']=='mobile')
def visible_context(db,t,remote=False):
    if not t.get('contextDigest'):return not t.get('forgotten')
    try:
        b=windows.bound(db,t['sessionId'],t['contextDigest'],mobile=remote or t['source']=='mobile')
        return bool(b)
    except ValueError:return False
def dsh_visible(db,t):
    if not t.get('dshHistoryDigest'):return True
    try:return bool(dsh.selected(db,session(db,t['sessionId']),t))
    except ValueError:return False
def public_turn(t,db=None,remote=False):
    result={k:v for k,v in t.items() if k not in ('lease','leaseUntil','retryAt','sessionId','source','contextRefs','contextDigest')}
    if t.get('dshHistoryDigest'):
        result['dshHistoryAvailable']=bool(db is not None and dsh_visible(db,t))
    if t.get('contextDigest') or t.get('forgotten'):
        result['contextAvailable']=bool(db is not None and visible_context(db,t,remote))
        if remote and not result['contextAvailable']:
            result={k:v for k,v in result.items() if k not in ('answer','text','planDraft')}
            result.update(text='',status='error',error='context_unavailable')
    return result
def turn_rows(db,i):
    return [(k,json.loads(v)) for k,v in db.execute("SELECT k,v FROM rt_state WHERE k LIKE ? ORDER BY json_extract(v,'$.sequence'),k",('voice:turn:'+i+':%',))]
def submit(db,q,remote=False):
    s=session(db,q.get('sessionId'),remote);i=s['id']
    if s['private']:stop('private_model_session_denied')
    turn_id=uuid(q.get('clientTurnId'));text=txt(q.get('text'),MAX_TEXT,True);use=flag(q.get('useContext',False));intent=q.get('intent','chat')
    use_dsh=flag(q.get('useDshHistory',False));dsh_digest=q.get('dshHistoryDigest')
    if use_dsh:
        if remote or s['shared'] or not s['localOnly'] or not s['dshHistory']['bound'] or dsh_digest!=s['dshHistory']['digest']:stop('dsh_history_local_owner_only')
    elif dsh_digest is not None:stop('invalid_dsh_history')
    if intent not in ('chat','plan'):stop('invalid_intent')
    if intent=='plan' and s['dshHistory']['restricted']:stop('dsh_history_chat_only')
    if intent=='plan' and not s['planMode']:stop('plan_mode_disabled')
    key='voice:turn:'+i+':'+turn_id;old=state(db,key)
    if old:
        if old.get('forgotten'):stop('source_forgotten')
        if old['text']!=text or bool(old.get('contextDigest'))!=use or old.get('intent','chat')!=intent or old.get('dshHistoryDigest')!=dsh_digest:stop('request_conflict')
        return {'turn':public_turn(old,db,remote)}
    existing=turn_rows(db,i)
    if len(existing)>=MAX_TURNS:stop('turn_limit')
    if sum(t['status'] in ('queued','running') for _,t in existing)>=10:stop('queue_limit')
    b=windows.bound(db,i,mobile=remote) if use else None
    stamp=now();sequence=max((t.get('sequence',0) for _,t in existing),default=0)+1;t=dict(sequence=sequence,id=turn_id,clientTurnId=turn_id,sessionId=i,text=text,intent=intent,status='queued',created=stamp,updated=stamp,source='mobile' if remote else 'owner')
    if b:t.update(contextDigest=b['digest'],contextRefs=b['context']['refs'],usedContext=True)
    if use_dsh:t.update(dshHistoryDigest=dsh_digest,usedDshHistory=True)
    put(db,key,t);event(db,'voice.turn.queued',i);return {'turn':public_turn(t,db,remote)}
def list_turns(db,s,limit=20,remote=False):
    values=[];total=0
    for _,t in reversed(turn_rows(db,s['id'])):
        v=public_turn(t,db,remote);size=len(enc(v).encode())
        # Keep a whole message; a single large answer is retrievable by turn.get.
        if len(values)>=limit or total+size>524288 and values:break
        total+=size;values.append(v)
    return list(reversed(values))
def revoke(db,i,all_turns=False):
    cfg=state(db,'voice:session:'+i)
    if not cfg:return
    cfg['shared']=False;cfg['remoteRunControl']=False;put(db,'voice:session:'+i,cfg);windows.revoke_context(db,i,all_turns)
    if all_turns:dsh.revoke(db,i)
    for key,t in turn_rows(db,i):
        if (all_turns or t['source']=='mobile') and t['status'] in ('queued','running'):
            fail(db,key,t,'session_unavailable' if all_turns else 'sharing_revoked')

def share(db,q):
    s=session(db,q.get('sessionId'));want=flag(q.get('shared'));i=s['id']
    rid=txt(q.get('requestId'),256,True);key='voice:share:'+hashlib.sha256(rid.encode()).hexdigest()
    existing=state(db,key)
    if existing:
        if existing!={'id':i,'shared':want}:stop('request_conflict')
        # A lost response from an earlier share must not re-enable a revoked
        # session. Return its current state, not the historical grant.
        return {'session':session(db,i)}
    if want and s['private']:stop('private_model_session_denied')
    if want and s['dshHistory']['restricted']:stop('dsh_history_local_owner_only')
    put(db,key,{'id':i,'shared':want})
    cfg=state(db,'voice:session:'+i);cfg['shared']=want;put(db,'voice:session:'+i,cfg)
    # Revoke any previously scheduled mobile turn; no implicit reshare.
    if not want:revoke(db,i)
    event(db,'voice.session.shared' if want else 'voice.session.revoked',i)
    return {'session':session(db,i)}
def control_grant(db,q):
    s=session(db,q.get('sessionId'));want=flag(q.get('enabled'))
    if want and (not s['shared'] or s['private'] or q.get('confirm')!='allow-current-session-run-control'):stop('confirmation_required')
    rid=txt(q.get('requestId'),256,True);k='voice:run-grant:'+hashlib.sha256(rid.encode()).hexdigest();req={'id':s['id'],'enabled':want}
    old=state(db,k)
    if old:
        if old!=req:stop('request_conflict')
        return {'session':session(db,s['id'])}
    cfg=state(db,'voice:session:'+s['id']);cfg['remoteRunControl']=want;put(db,'voice:session:'+s['id'],cfg);put(db,k,req)
    event(db,'voice.run-control.changed',s['id'],{'enabled':want});return {'session':session(db,s['id'])}

def cancel_turn(db,s,q,remote=False):
    tid=uuid(q.get('turnId'));k='voice:turn:'+s['id']+':'+tid;t=state(db,k)
    if not t:stop('turn_not_found')
    if remote and t['source']!='mobile':stop('turn_scope_denied')
    if t['status']=='error' and t.get('error')=='cancelled':return {'turn':public_turn(t,db,remote)}
    if t['status'] not in ('running','queued'):stop('invalid_transition')
    fail(db,k,t,'cancelled');event(db,'voice.turn.cancelled',s['id']);return {'turn':public_turn(state(db,k),db,remote)}

def scoped_plans(db,s,remote=False):
    from core.application.runtime_plan import get,source_scope_valid
    out=[]
    for _,t in turn_rows(db,s['id']):
        p=t.get('planDraft',{})
        if p.get('state')!='accepted' or not p.get('planId') or not visible_context(db,t,remote):continue
        try:item=get(db,p['planId'])
        except ValueError:continue
        if not source_scope_valid(db,item):continue
        # No plan arguments, outputs, source references or arbitrary run IDs.
        out.append(dict(id=item['id'],turnId=t['id'],state=item['state'],title=item['title'],steps=[dict(tool=x['tool'],state=x['state']) for x in item['steps']],remoteControl=s['remoteRunControl']))
    return out[-50:]

def control_plan(db,s,q,remote=False):
    if remote and not s['remoteRunControl']:stop('run_control_not_authorized')
    pid=uuid(q.get('planId'));cmd=q.get('command')
    if cmd not in ('pause','resume','cancel'):stop('invalid_transition')
    if not any(x['id']==pid for x in scoped_plans(db,s,remote)):stop('plan_scope_denied')
    rid=txt(q.get('requestId'),256,True);k='voice:run-control:'+hashlib.sha256(rid.encode()).hexdigest();req=dict(sessionId=s['id'],planId=pid,command=cmd,remote=remote)
    old=state(db,k)
    if old:
        if old!=req:stop('request_conflict')
    else:
        from core.application.runtime_plan import control
        control(db,{'id':pid,'command':cmd});put(db,k,req)
    return {'plan':next(x for x in scoped_plans(db,s,remote) if x['id']==pid)}

def owner(db,q):
    a=q['action']
    if a=='voice.session.begin':return begin(db,q)
    if a=='voice.session.list':
        xs=[]
        for (k,) in db.execute("SELECT k FROM rt_state WHERE k LIKE 'voice:session:%' ORDER BY k LIMIT ?",(MAX_SESSIONS,)):
            i=k.removeprefix('voice:session:')
            if native(db,i,True):xs.append(session(db,i))
        return {'items':sorted(xs,key=lambda s:s['created'],reverse=True)}
    if a=='voice.session.share':return share(db,q)
    if a=='voice.session.runControl':return control_grant(db,q)
    if a=='voice.session.planMode':
        from core.application.runtime_voice_plans import mode
        return mode(db,q)
    if a in ('voice.plan.accept','voice.plan.reject'):
        from core.application.runtime_voice_plans import decide
        return decide(db,q)
    if a=='voice.turn.submit':return submit(db,q)
    if a=='voice.session.context':
        s=session(db,q.get('sessionId'))
        if s['private']:stop('private_model_session_denied')
        return {'context':windows.bind(db,s['id'],q),'session':session(db,s['id'])}
    s=session(db,q.get('sessionId'))
    if a in ('voice.session.dshHistory.get','voice.session.dshHistory.clear'):return dsh.owner(db,s,q)
    if a=='voice.turn.cancel':return cancel_turn(db,s,q)
    if a=='voice.run.list':return {'items':scoped_plans(db,s)}
    if a=='voice.run.control':return control_plan(db,s,q)
    if a=='voice.turn.list':return {'items':list_turns(db,s,integer(q.get('limit',20),1,50))}
    if a=='voice.turn.get':
        t=state(db,'voice:turn:'+s['id']+':'+uuid(q.get('turnId')))
        if not t:stop('turn_not_found')
        return {'turn':public_turn(t,db)}
    stop('unknown_action')
def remote(db,i,request=None):
    """Call only from scoped, authenticated HTTPS relay, never public dispatch."""
    with db:
        db.execute('BEGIN IMMEDIATE');s=session(db,i,True)
        if request is None:return {'session':s,'items':list_turns(db,s,remote=True)}
        if not isinstance(request,dict) or not {'clientTurnId','text'}<=set(request) or set(request)-{'clientTurnId','text','useContext','intent'}:stop('invalid')
        return submit(db,{**request,'sessionId':s['id']},True)
def remote_runs(db,i,request=None):
    with db:
        db.execute('BEGIN IMMEDIATE');s=session(db,i,True)
        if request is None:return {'items':scoped_plans(db,s,True) if s['remoteRunControl'] else [],'remoteControl':s['remoteRunControl']}
        if not isinstance(request,dict):stop('invalid')
        if set(request)=={'turnId','command'} and request['command']=='cancel':
            if not s['remoteRunControl']:stop('run_control_not_authorized')
            return cancel_turn(db,s,request,True)
        if set(request)!={'planId','command','requestId'}:stop('invalid')
        return control_plan(db,s,request,True)
def blocked(db,t):
    e=native(db,t['sessionId'],True);cfg=state(db,'voice:session:'+t['sessionId'])
    return not e or not cfg or sensitive(db,t['sessionId']) or (t['source']=='mobile' and not cfg['shared']) or (t.get('intent')=='plan' and not cfg.get('planMode'))
def fail(db,k,t,error):
    t={a:b for a,b in t.items() if a not in ('lease','leaseUntil','retryAt')}
    t.update(status='error',error=error,updated=now());put(db,k,t)
def worker(db,q):
    a=q['action']
    if a=='voice.worker.dshHistory.bind':return dsh.bind(db,q)
    if a=='voice.worker.claim':
        instant=datetime.now(timezone.utc);iso=instant.isoformat(timespec='milliseconds');rows=db.execute("SELECT k,v FROM rt_state WHERE k LIKE 'voice:turn:%' AND json_extract(v,'$.status') IN ('queued','running') ORDER BY json_extract(v,'$.created'),json_extract(v,'$.sequence'),k LIMIT 1000").fetchall()
        running=set();ready=[]
        for k,raw in rows:
            t=json.loads(raw);i=t['sessionId']
            if blocked(db,t):fail(db,k,t,'session_unavailable');continue
            if t.get('contextDigest') and not visible_context(db,t):fail(db,k,t,'context_stale');continue
            if not dsh_visible(db,t):fail(db,k,t,'dsh_history_revoked');continue
            if t['status']=='running':
                if t.get('leaseUntil','')<=iso:fail(db,k,t,'outcome_unknown')
                else:running.add(i)
            elif t.get('retryAt','')<=iso:ready.append((k,t))
        for k,t in ready:
            i=t['sessionId']
            if i in running:continue
            s=session(db,i);history=[];size=0
            # Only earlier completed turns in this explicit conversation.
            for _,p in reversed(turn_rows(db,i)):
                if p['status']!='completed' or p['sequence']>=t['sequence'] or not visible_context(db,p) or p.get('dshHistoryDigest'):continue
                pair=dict(user=p['text'],assistant=p['answer']);length=len(enc(pair))
                if size+length>9000 or len(history)>=8:break
                size+=length;history.append(pair)
            lease=secrets.token_urlsafe(24)
            t.update(status='running',lease=lease,leaseUntil=(instant+timedelta(seconds=LEASE_SECONDS)).isoformat(timespec='milliseconds'),updated=now())
            put(db,k,t);b=turn_context(db,t)
            from core.application.runtime_voice_plans import catalog
            return dict(claim={'session':s,'turn':public_turn(t,db),'history':list(reversed(history)),'lease':lease,'context':b['context'] if b else None,'dshHistory':dsh.selected(db,s,t),'planTools':catalog(db) if t.get('intent')=='plan' else []})
        return {'claim':None}
    i=uuid(q.get('sessionId'));tid=uuid(q.get('turnId'));k='voice:turn:'+i+':'+tid;t=state(db,k)
    if not t or t['status']!='running' or not secrets.compare_digest(t.get('lease',''),txt(q.get('lease'),80,True)):stop('stale_claim')
    if blocked(db,t):fail(db,k,t,'session_unavailable');return {'applied':False}
    if t.get('contextDigest') and not visible_context(db,t):fail(db,k,t,'context_stale');return {'applied':False}
    if not dsh_visible(db,t):fail(db,k,t,'dsh_history_revoked');return {'applied':False}
    if a=='voice.worker.allow':return {'applied':True}
    if a!='voice.worker.finish':stop('unknown_action')
    status=q.get('status')
    if status=='busy':
        t={a:b for a,b in t.items() if a not in ('lease','leaseUntil')}
        t.update(status='queued',retryAt=(datetime.now(timezone.utc)+timedelta(seconds=8)).isoformat(timespec='milliseconds'),updated=now())
    elif status=='completed':
        s=session(db,i)
        if q.get('provider')!=s['provider']:stop('provider_conflict')
        model=txt(q.get('model'),200,True)
        if t.get('intent')=='plan':
            from core.application.runtime_voice_plans import draft
            try:p=draft(db,t,q.get('plan'))
            except ValueError as exc:
                fail(db,k,t,str(exc) if str(exc) in ('plan_tool_not_allowed','plan_tool_unavailable','permission_denied','private_context_denied') else 'invalid_plan');return {'applied':True}
            t['planDraft']=p;answer='Подготовлен проект плана: '+p['title']+'. Исполнение требует проверки владельца.'
        else:
            if 'plan' in q:stop('plan_not_requested')
            answer=txt(q.get('answer'),MAX_ANSWER,True)
        t={a:b for a,b in t.items() if a not in ('lease','leaseUntil','retryAt','error')}
        t.update(status='completed',answer=answer,provider=s['provider'],model=model,updated=now())
    elif status=='error':
        err=q.get('error')
        if err not in ('no_model','invalid_answer','provider_incomplete','provider_failed','cancelled','outcome_unknown','invalid_plan','invalid_context_size'):err='provider_failed'
        fail(db,k,t,err);return {'applied':True}
    else:stop('invalid_status')
    put(db,k,t);event(db,'voice.turn.'+t['status'],i);return {'applied':True}
