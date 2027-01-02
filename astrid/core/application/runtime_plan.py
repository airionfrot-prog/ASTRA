"""Ordered, independently resumable run plans. No dynamic code or arbitrary shell.
Each tool obtains its own permission; no plan-level 'approve all'. A failed or
ambiguous step blocks dependent ones. Output references are a tiny typed path,
never executable content. Uses existing versioned records and scheduler.
"""
import json,re
from core.application.runtime_entities import stop,txt,obj,integer,enc,uid,now,event
MAX_STEPS=20
def get(db,i):
 k='plan:'+txt(i,180,True)
 r=db.execute('SELECT v FROM rt_state WHERE k=?',(k,)).fetchone()
 if not r:stop('plan_not_found')
 return json.loads(r[0])
def save(db,p):
 p['revision']=p.get('revision',0)+1
 db.execute('INSERT INTO rt_state VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v',('plan:'+p['id'],enc(p)))
def refs(val,idx,result=None):
 if isinstance(val,list):return [refs(x,idx,result) for x in val]
 if isinstance(val,dict):
  if set(val)=={'$step','path'}:
   n=integer(val['$step'],1,idx-1);path=txt(val['path'],180,True)
   if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z][A-Za-z0-9_]*){0,6}',path):stop('invalid_step_reference')
   if result is None:return val
   out=result(n-1)
   for field in path.split('.'):
    if not isinstance(out,dict) or field not in out:stop('missing_step_result')
    out=out[field]
   return out
  return {k:refs(v,idx,result) for k,v in val.items()}
 return val
def create(db,q,source_view=None,source_refs=None):
 from core.application.runtime import params
 from core.application.runtime_entities import context
 steps=q.get('steps')
 if not isinstance(steps,list) or not 1<=len(steps)<=MAX_STEPS:stop('invalid_plan')
 c=context(db,model=True) if source_view is None else None
 view=dict(source_view) if source_view is not None else c['view']
 if source_refs is None:
  source_refs={x['id']:x['revision'] for x in c['related']+c['sources'] if c and isinstance(x.get('id'),str) and type(x.get('revision')) is int} if c else {}
 p={'id':uid(),'title':txt(q.get('title'),200,True),'steps':[],'state':'queued','created':now(),'sourceView':view,'contextRefs':dict(source_refs)}
 # No selected/private source text in plan history, store source IDs only.
 p['sourceView'].pop('selection',None)
 for ix,x in enumerate(steps,1):
  x=obj(x,100000);tool=txt(x.get('tool'),100,True);a=params(tool,x.get('args',{}),allow_refs=True);refs(a,ix)
  p['steps'].append({'tool':tool,'args':a,'runId':None,'state':'waiting'})
 save(db,p);event(db,'plan.created',p['id'],{'count':len(steps)})
 return describe(p,db)
def source_scope_valid(db,p):
 from core.application.runtime_entities import native,legacy,sensitive
 refs=p.get('contextRefs',{})
 for i,revision in refs.items():
  if sensitive(db,i):return False
  d=native(db,i) or legacy(db,i)
  if not d or d['revision']!=revision:return False
 return True
def parent_plan(db,parent):
 # Explicitly follow retry ancestry; an automation ID has no plan ancestor.
 seen=set()
 for _ in range(12):
  if not parent:return None
  if parent in seen:stop('invalid_plan_ancestry')
  seen.add(parent)
  r=db.execute('SELECT v FROM rt_state WHERE k=?',('plan:'+parent,)).fetchone()
  if r:return json.loads(r[0])
  row=db.execute('SELECT parent FROM rt_run WHERE id=?',(parent,)).fetchone()
  if not row:return None
  parent=row[0]
 stop('invalid_plan_ancestry')
def parent_gate(db,parent):
 p=parent_plan(db,parent)
 if not p:return 'ready'
 if p.get('error') in ('source_context_changed','source_forgotten') or not source_scope_valid(db,p):return 'source_context_changed'
 if p['state']=='paused':return 'plan_paused'
 if p['state']=='cancelled':return 'plan_cancelled'
 if p['state'] not in ('running','queued'):return 'plan_not_running'
 return 'ready'
def parent_scope_valid(db,parent):return parent_gate(db,parent)=='ready'
def describe(p,db=None):
 d={k:v for k,v in p.items() if k!='steps'}|{'steps':[{k:v for k,v in s.items() if k!='args'} for s in p['steps']]}
 d.setdefault('revision',0)
 if db is not None:
  from core.application.runtime import runget
  for s in d['steps']:
   if s['runId'] and p.get('error')!='source_forgotten':
    if db.execute('SELECT 1 FROM rt_run WHERE id=?',(s['runId'],)).fetchone():
     j=runget(db,s['runId']);s.update(state=j['state'],error=j['error'])
    else:s.update(state='unavailable',error='run_unavailable')
  d['inFlight']=[s['runId'] for s in d['steps'] if s['state'] in ('context','planning','running','checking')]
  d['settled']=not d['inFlight'] and d['state'] in ('paused','cancelled','completed','error')
  d['stopMeaning']='no_new_steps_current_effect_may_finish'
 return d

def preview(db,q):
 p=get(db,q.get('id'));d=describe(p,db)
 d['replaceFrom']=max((ix for ix,s in enumerate(p['steps'],1) if s['runId']),default=0)+1
 d['steps']=[{**v,'args':p['steps'][i]['args']} for i,v in enumerate(d['steps'])]
 d['ownerOnly']=True
 return d

def revise(db,q):
 from core.application.runtime import params
 p=get(db,q.get('id'));d=preview(db,q)
 if q.get('confirm')!='review-replace-future-plan-steps':stop('confirmation_required')
 if q.get('revision')!=d['revision']:stop('plan_changed_review_again')
 if p['state']!='paused' or d['inFlight']:stop('pause_plan_before_revise')
 if not source_scope_valid(db,p):stop('source_context_changed')
 ix=d['replaceFrom'];steps=q.get('steps')
 if not isinstance(steps,list) or not ix-1<=MAX_STEPS or not 1<=ix-1+len(steps)<=MAX_STEPS:stop('invalid_plan')
 tail=[]
 for n,x in enumerate(steps,ix):
  x=obj(x,100000);tool=txt(x.get('tool'),100,True);a=params(tool,x.get('args',{}),allow_refs=True);refs(a,n)
  tail.append(dict(tool=tool,args=a,runId=None,state='waiting'))
 p['steps']=p['steps'][:ix-1]+tail;save(db,p);event(db,'plan.revised',p['id'],{'replaceFrom':ix})
 return describe(p,db)

def retry(db,q):
 from core.application.runtime import runget,enqueue,TOOLS,model_result
 p=get(db,q.get('id'));d=describe(p,db)
 if q.get('confirm')!='retry-read-only-plan-step':stop('confirmation_required')
 if q.get('revision')!=d['revision']:stop('plan_changed_review_again')
 if p['state']!='error' or d['inFlight'] or not source_scope_valid(db,p):stop('plan_not_retryable')
 ix=next((ix for ix,s in enumerate(d['steps'],1) if s['state']!='completed'),None)
 if ix is None:stop('plan_not_retryable')
 s=p['steps'][ix-1]
 if not s['runId'] or TOOLS[s['tool']][0] not in ('read','prepare'):stop('plan_not_retryable')
 j=runget(db,s['runId'])
 if j['state']!='error' or j['error'] in ('mutation_status_unknown','source_context_changed','source_forgotten'):stop('plan_not_retryable')
 a=refs(s['args'],ix,lambda n:model_result(db,runget(db,p['steps'][n]['runId'])))
 old=s['runId'];attempts=s.get('attemptRunIds',[])
 if len(attempts)>=10:stop('plan_retry_limit')
 job=enqueue(db,s['tool'],a,{'source':'plan:'+p['id'],'reason':'Повтор проверенного шага'},parent=p['id'])
 s.update(runId=job['id'],state=job['state'],attemptRunIds=attempts+[old]);p.update(state='running');p.pop('error',None)
 save(db,p);event(db,'plan.retried',p['id'],{'step':ix})
 return describe(p,db)
def model_describe(db,p):
    d=describe(p)
    if p.get('error')=='source_forgotten' or not source_scope_valid(db,p):
        d['sourceView']={};d['contextRefs']={};d['title']='Поручение с недоступным источником';d['contentUnavailable']=True
    return d
def advance(db):
 from core.application.runtime import runget,enqueue,model_result
 r=db.execute("SELECT v FROM rt_state WHERE k LIKE 'plan:%' AND json_extract(v,'$.state') IN ('queued','running') ORDER BY json_extract(v,'$.created') LIMIT 100").fetchall()
 for (raw,) in r:
  p=json.loads(raw);changed=False
  for ix,s in enumerate(p['steps'],1):
   if s['state']=='completed':continue
   if s['runId']:
    job=runget(db,s['runId']);state=job['state']
    if s['state']!=state:s['state']=state;changed=True
    if state=='completed':continue
    if state in ('error','cancelled'):p['state']=state;p['error']=job['error'] or state;changed=True
    elif state in ('queued','waiting_approval','paused') and not source_scope_valid(db,p):
     from core.application.runtime import control
     s['state']=control(db,{'id':job['id'],'command':'cancel'})['state'];p.update(state='error',error='source_context_changed');changed=True
    break
   def result(i):return model_result(db,runget(db,p['steps'][i]['runId']))
   try:
    if not source_scope_valid(db,p):stop('source_context_changed')
    a=refs(s['args'],ix,result)
    job=enqueue(db,s['tool'],a,{'source':'plan:'+p['id'],'reason':p['title']+' ('+str(ix)+'/'+str(len(p['steps']))+')'},parent=p['id'])
    s.update(runId=job['id'],state=job['state']);p['state']='running'
   except ValueError as exc:p.update(state='error',error=str(exc));s['state']='error'
   changed=True;break
  else:p['state']='completed';changed=True
  if changed:save(db,p);event(db,'plan.'+p['state'],p['id']);return p['id']
 return None
def control(db,q):
 from core.application.runtime import runget,control as job_control
 p=get(db,q.get('id'));cmd=q.get('command')
 if cmd=='pause' and p['state'] in ('running','queued'):p['state']='paused'
 elif cmd=='resume' and p['state']=='paused':
  if not source_scope_valid(db,p):stop('source_context_changed')
  p['state']='running'
 elif cmd=='cancel' and p['state'] not in ('cancelled','completed'):p['state']='cancelled'
 else:stop('invalid_transition')
 for s in p['steps']:
  if not s['runId']:continue
  j=runget(db,s['runId']);state=j['state']
  if (cmd=='cancel' and state in ('waiting_approval','paused','queued') or cmd=='pause' and state=='queued' or cmd=='resume' and state=='paused'):s['state']=job_control(db,{'id':j['id'],'command':cmd})['state']
 save(db,p);event(db,'plan.'+p['state'],p['id']);return describe(p,db)
