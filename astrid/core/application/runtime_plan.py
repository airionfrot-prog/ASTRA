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
 return describe(p)
def source_scope_valid(db,p):
 from core.application.runtime_entities import native,legacy,sensitive
 refs=p.get('contextRefs',{})
 for i,revision in refs.items():
  if sensitive(db,i):return False
  d=native(db,i) or legacy(db,i)
  if not d or d['revision']!=revision:return False
 return True
def parent_scope_valid(db,parent):
 # Explicitly follow retry ancestry; an automation ID has no plan ancestor.
 seen=set()
 for _ in range(12):
  if not parent:return True
  if parent in seen:return False
  seen.add(parent)
  r=db.execute('SELECT v FROM rt_state WHERE k=?',('plan:'+parent,)).fetchone()
  if r:
   p=json.loads(r[0]);return p['state']!='cancelled' and p.get('error') not in ('source_context_changed','source_forgotten') and source_scope_valid(db,p)
  row=db.execute('SELECT parent FROM rt_run WHERE id=?',(parent,)).fetchone()
  if not row:return True
  parent=row[0]
 return False
def describe(p):return {k:v for k,v in p.items() if k!='steps'}|{'steps':[{k:v for k,v in s.items() if k!='args'} for s in p['steps']]}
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
 elif cmd=='resume' and p['state']=='paused':p['state']='running'
 elif cmd=='cancel' and p['state'] not in ('cancelled','completed'):p['state']='cancelled'
 else:stop('invalid_transition')
 for s in p['steps']:
  if not s['runId']:continue
  j=runget(db,s['runId']);state=j['state']
  if (cmd=='cancel' and state in ('waiting_approval','paused','queued') or cmd=='pause' and state=='queued' or cmd=='resume' and state=='paused'):s['state']=job_control(db,{'id':j['id'],'command':cmd})['state']
 save(db,p);event(db,'plan.'+p['state'],p['id']);return describe(p)
