"""Owner revision reviews, pause gate and single-effect claim semantics."""
import sqlite3,tempfile,unittest
from contextlib import closing
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch
from core.adapters.storage import profile
from core.application.runtime import handle,perform
from core.application.runtime_entities import RuntimeProblem
class Durable(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.folder=Path(self.tmp.name)
  self.ctx=profile(self.folder);self.db=self.ctx.__enter__();self.addCleanup(self.ctx.__exit__,None,None,None)
 def rpc(self,a,internal=False,agent=False,**kw):return handle(self.db,self.folder,dict(action=a,requestId=str(uuid4()),**kw),internal=internal,agent=agent)
 def tick(self):return self.rpc('scheduler.tick',internal=True)
 def plan(self,steps):return self.rpc('plan.enqueue',title='Reviewed plan',steps=steps)['plan']
 def getp(self,i):return self.rpc('plan.get',id=i)['plan']
 def test_pause_blocks_approval_and_revision_review(self):
  health={'tool':'system.health','args':{}}
  create={'tool':'calendar.create_event','args':{'title':'Fixture event','start':'2027-01-05T10:00:00+03:00','end':'2027-01-05T11:00:00+03:00','timezone':'Europe/Moscow'}}
  p=self.plan([health,create,health]);i=p['id'];self.tick();self.tick()
  proposal=self.rpc('proposal.list')['items'][0];self.rpc('plan.control',id=i,command='pause')
  self.assertRaisesRegex(RuntimeProblem,'plan_paused',self.rpc,'proposal.resolve',id=proposal['id'],decision='accept')
  self.assertFalse(self.tick()['worked']);self.assertEqual(self.rpc('proposal.list')['items'][0]['status'],'pending')
  view=self.rpc('plan.preview',id=i)['plan'];self.assertEqual(view['replaceFrom'],3);self.assertEqual(view['steps'][1]['args'],create['args'])
  self.assertRaises(RuntimeProblem,self.rpc,'plan.preview',id=i,agent=True)
  self.assertRaisesRegex(RuntimeProblem,'plan_changed_review_again',self.rpc,'plan.revise',id=i,revision=view['revision']-1,steps=[],confirm='review-replace-future-plan-steps')
  rev=self.rpc('plan.revise',id=i,revision=view['revision'],steps=[],confirm='review-replace-future-plan-steps')['plan'];self.assertEqual(len(rev['steps']),2);self.assertEqual(rev['steps'][0]['runId'],view['steps'][0]['runId'])
  self.rpc('plan.control',id=i,command='resume');self.rpc('proposal.resolve',id=proposal['id'],decision='accept');self.tick();self.tick()
  self.assertEqual(self.getp(i)['state'],'completed');self.assertEqual(self.db.execute("SELECT count(*) FROM occurrences WHERE subject='Fixture event'").fetchone()[0],1)
 def test_read_retry_uses_new_linked_run_and_preserves_old_attempt(self):
  p=self.plan([{'tool':'system.health','args':{}},{'tool':'system.health','args':{}}]);i=p['id']
  with patch('core.application.runtime.perform',side_effect=RuntimeProblem('test_read_failed')):self.tick()
  self.tick();view=self.getp(i);self.assertEqual(view['state'],'error');old=view['steps'][0]['runId']
  self.assertRaisesRegex(RuntimeProblem,'plan_retry_required',self.rpc,'run.control',id=old,command='retry')
  retry=self.rpc('plan.retry',id=i,revision=view['revision'],confirm='retry-read-only-plan-step')['plan'];self.assertNotEqual(retry['steps'][0]['runId'],old);self.assertEqual(retry['steps'][0]['attemptRunIds'],[old])
  for _ in range(3):self.tick()
  self.assertEqual(self.getp(i)['state'],'completed');self.assertEqual(self.rpc('run.get',id=old)['run']['state'],'error')
 def test_cancel_during_claim_never_hides_actual_result_or_starts_next(self):
  p=self.plan([{'tool':'system.health','args':{}},{'tool':'system.health','args':{}}]);i=p['id']
  def side(db,folder,tool,args,run_id):
   with closing(sqlite3.connect(folder/'calendar.sqlite')) as other:
    r=handle(other,folder,dict(action='plan.control',id=i,command='cancel',requestId=str(uuid4())))['plan'];self.assertEqual(r['state'],'cancelled');self.assertEqual(r['inFlight'],[run_id]);self.assertFalse(r['settled'])
   return {'observed':True}
  with patch('core.application.runtime.perform',side_effect=side):self.assertEqual(self.tick()['run']['state'],'completed')
  self.assertFalse(self.tick()['worked']);v=self.getp(i);self.assertEqual(v['state'],'cancelled');self.assertTrue(v['settled']);self.assertEqual(v['steps'][0]['state'],'completed');self.assertIsNone(v['steps'][1]['runId'])
 def test_unknown_mutation_never_automatically_retried(self):
  p=self.plan([{'tool':'document.create','args':{'name':'Fixture','text':'Local'}}]);i=p['id'];self.tick();proposal=self.rpc('proposal.list')['items'][0];self.rpc('proposal.resolve',id=proposal['id'],decision='accept')
  rid=self.getp(i)['steps'][0]['runId'];self.db.execute("UPDATE rt_run SET state='running' WHERE id=?",(rid,));self.db.commit();self.tick();self.tick();v=self.getp(i);self.assertEqual(v['state'],'error');self.assertEqual(v['steps'][0]['error'],'mutation_status_unknown')
  self.assertRaisesRegex(RuntimeProblem,'plan_not_retryable',self.rpc,'plan.retry',id=i,revision=v['revision'],confirm='retry-read-only-plan-step')
