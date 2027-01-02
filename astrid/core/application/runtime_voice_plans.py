"""Reviewed companion plans. A model's structured draft is not executable authorization."""
import hashlib
from core.application.runtime_entities import stop,txt,obj,flag,enc,now,event,sensitive
from core.application.runtime_policy import denied
# This deliberately excludes network communications, browser navigation,
# hardware, terminal, and arbitrary code. Main owner flows remain separate.
ALLOWED={'memory.search','study.get_subject','study.find_topic','recording.get_transcript',
         'calendar.find_events','calendar.create_event','organizer.tomorrow','attention.review',
         'note.extract','source.extract','source.verify','source.compose','workspace.open_file',
         'pdf.open_page','office.author','document.create','document.edit','slides.create','speech.synthesize','photo.ocr'}

def h(x):return hashlib.sha256(enc(x).encode()).hexdigest()
def catalog(db):
    from core.application.runtime import route_catalog
    return [{'tool':x['name'],'permission':x['permission'],'inputSchema':x['inputSchema']}
        for x in route_catalog(db)['items'] if x['name'] in ALLOWED and x['available']]
def validate(db,raw):
    from core.application.runtime import TOOLS,params
    from core.application.runtime_plan import refs
    q=obj(raw,60000)
    if set(q)!={'title','steps'}:stop('invalid_plan')
    title=txt(q['title'],200,True);steps=q['steps']
    if not isinstance(steps,list) or not 1<=len(steps)<=12:stop('invalid_plan')
    parsed=[];available={x['tool'] for x in catalog(db)}
    def private_refs(v,k=None):
        if isinstance(v,dict):
            if set(v)=={'$step','path'}:return
            for key,x in v.items():private_refs(x,key)
        elif isinstance(v,list):
            for x in v:private_refs(x,k)
        elif isinstance(v,str) and (k=='id' or k and (k.endswith('Id') or k=='sourceIds')):
            if sensitive(db,v):stop('private_context_denied')
    for ix,x in enumerate(steps,1):
        x=obj(x,16000)
        if set(x)!={'tool','args'}:stop('invalid_plan')
        tool=txt(x['tool'],100,True)
        if tool not in ALLOWED or tool not in TOOLS:stop('plan_tool_not_allowed')
        if denied(db,tool,TOOLS[tool][0]):stop('permission_denied')
        if tool not in available:stop('plan_tool_unavailable')
        args=params(tool,x['args'],allow_refs=True);refs(args,ix);private_refs(args)
        parsed.append(dict(tool=tool,args=args))
    return {'title':title,'steps':parsed}
def draft(db,turn,plan):
    body=validate(db,plan)
    return {**body,'digest':h([turn['sessionId'],turn['id'],body]),'state':'pending'}
def mode(db,q):
    from core.application.runtime_conversation import session,state,put,turn_rows,fail
    s=session(db,q.get('sessionId'))
    if s['private']:stop('private_model_session_denied')
    enabled=flag(q.get('enabled'));rid=txt(q.get('requestId'),256,True)
    if enabled and s['dshHistory']['restricted']:stop('dsh_history_chat_only')
    if enabled and q.get('confirm')!='allow-reviewed-plan-drafts':stop('confirmation_required')
    i=s['id'];key='voice:plan-mode:'+h(rid);req={'id':i,'enabled':enabled};old=state(db,key)
    if old:
        if old!=req:stop('request_conflict')
        return {'session':session(db,i)}
    cfg=state(db,'voice:session:'+i);cfg['planMode']=enabled;put(db,'voice:session:'+i,cfg);put(db,key,req)
    if not enabled:
        for k,t in turn_rows(db,i):
            if t.get('intent')=='plan' and t['status'] in ('queued','running'):fail(db,k,t,'plan_mode_disabled')
            elif t.get('planDraft',{}).get('state')=='pending':
                t['planDraft']['state']='rejected';t['planDraft']['reason']='plan_mode_disabled';put(db,k,t)
    return {'session':session(db,i)}
def decide(db,q):
    from core.application.runtime_conversation import session,state,put,uuid,visible_context,turn_context,public_turn
    from core.application.runtime_plan import create
    s=session(db,q.get('sessionId'));i=s['id'];tid=uuid(q.get('turnId'))
    k='voice:turn:'+i+':'+tid;t=state(db,k)
    if not t or t['status']!='completed' or not isinstance(t.get('planDraft'),dict):stop('plan_draft_not_found')
    p=t['planDraft'];dg=txt(q.get('digest'),64,True)
    if p['digest']!=dg or h([i,tid,{'title':p['title'],'steps':p['steps']}])!=dg:stop('plan_changed_review_again')
    accept=q['action']=='voice.plan.accept'
    if accept and q.get('confirm')!='accept-voice-plan:'+dg:stop('confirmation_required')
    rid=txt(q.get('requestId'),256,True);rk='voice:plan-decision:'+h(rid);req=dict(id=i,turnId=tid,digest=dg,accept=accept)
    old=state(db,rk)
    if old and old!=req:stop('request_conflict')
    if p['state']!='pending':
        if old==req or (accept and p['state']=='accepted') or (not accept and p['state']=='rejected'):return {'turn':public_turn(t,db),'planId':p.get('planId')}
        stop('plan_draft_resolved')
    if accept:
        if not s['planMode'] or s['private'] or not visible_context(db,t):stop('plan_scope_unavailable')
        # A reviewed plan cannot select a different active window at commit
        # time. No context was implicitly inherited from the desktop.
        b=turn_context(db,t);scope=b['context']['view'] if b else {}
        validated=validate(db,{'title':p['title'],'steps':p['steps']})
        plan=create(db,validated,source_view=scope,source_refs=b['context']['refs'] if b else {})
        p.update(state='accepted',planId=plan['id'])
    else:p.update(state='rejected')
    t['updated']=now();put(db,k,t);put(db,rk,req);event(db,'voice.plan.'+p['state'],i,{'turnId':tid})
    return {'turn':public_turn(t,db),'planId':p.get('planId')}
