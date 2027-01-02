import os,tempfile,unittest
from uuid import uuid4
from pathlib import Path
from core.adapters.storage import profile
from core.application.runtime import handle
from core.application.runtime_entities import RuntimeProblem
class Plan(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.ctx=profile(self.root);self.db=self.ctx.__enter__()
 def tearDown(self):
  self.ctx.__exit__(None,None,None);self.tmp.cleanup()
 def act(self,a,scope='owner',**q):
  return handle(self.db,self.root,dict(action=a,requestId=str(uuid4()),**q),agent=scope=='agent',internal=scope=='worker')
 def test_series_approval_pause_resume_and_scoped_source(self):
  e=self.act('entity.save',entity={'kind':'Source','title':'Lecture','body':'The conclusion.','meta':{'page':8}})['entity']
  ctx=self.act('context.set',view={'space':'workspace','documentId':e['id'],'page':8,'selection':'conclusion'})
  self.assertEqual(ctx['sources'][0]['revision'],1);self.assertEqual(ctx['sources'][0]['location']['page'],8)
  s=[{'tool':'note.extract','args':{'sourceId':e['id']}},{'tool':'document.create','args':{'name':'Written summary','text':{'$step':1,'path':'title'}}}]
  p=self.act('plan.enqueue',scope='agent',title='Extract then save',steps=s)['plan']['id']
  self.act('plan.control',id=p,command='pause');self.assertFalse(self.act('scheduler.tick','worker')['worked']);self.act('plan.control',id=p,command='resume')
  self.act('scheduler.tick','worker');self.act('scheduler.tick','worker')
  r=self.act('proposal.list')['items'];self.assertEqual(len(r),1);self.assertEqual(r[0]['args']['text'],'Lecture')
  with self.assertRaises(RuntimeProblem):self.act('proposal.resolve',scope='agent',id=r[0]['id'],decision='accept')
  self.act('proposal.resolve',id=r[0]['id'],decision='accept');self.act('scheduler.tick','worker');self.act('scheduler.tick','worker')
  plan=self.act('plan.get',id=p)['plan'];self.assertEqual(plan['state'],'completed');self.assertEqual([x['state'] for x in plan['steps']],['completed','completed'])
  self.act('entity.save',entity={**e,'private':True});model=self.act('run.get',scope='agent',id=plan['steps'][0]['runId'])
  self.assertNotIn('conclusion',str(model));self.assertNotIn('Lecture',str(model))
 def test_no_forward_refs_or_dynamic_input_and_abort(self):
  with self.assertRaises(RuntimeProblem):self.act('plan.enqueue',title='x',steps=[{'tool':'note.extract','args':{'sourceId':{'$step':2,'path':'secret'}}}])
  with self.assertRaises(RuntimeProblem):self.act('run.enqueue',tool='system.health',args={'execute':'x'})
  p=self.act('plan.enqueue',title='test',steps=[{'tool':'system.health','args':{}},{'tool':'system.health','args':{}}])['plan']
  self.act('plan.control',id=p['id'],command='cancel');self.assertFalse(self.act('scheduler.tick','worker')['worked'])
  self.assertFalse(self.act('run.list')['items'])
 def test_revocation_after_queue_and_class_override(self):
  self.act('run.enqueue',tool='system.health',args={})
  def policy(name,scope,deny):return handle(self.db,self.root,dict(action='permissions.set',requestId=str(uuid4()),scope=scope,name=name,deny=deny))
  policy('system.health','tool',True)
  self.assertEqual(self.act('scheduler.tick','worker')['run']['error'],'permission_denied')
  with self.assertRaises(RuntimeProblem):self.act('run.enqueue',scope='agent',tool='system.health',args={})
  policy('system.health','tool',False);policy('read','class',True)
  self.assertTrue(next(x for x in self.act('catalog')['items'] if x['name']=='system.health')['permissionDenied'])
