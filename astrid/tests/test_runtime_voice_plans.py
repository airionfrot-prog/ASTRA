import tempfile,unittest,json
from pathlib import Path
from uuid import uuid4
from core.adapters.storage import profile
from core.application.runtime import handle
from core.application.runtime_entities import RuntimeProblem
from core.application.runtime_conversation import remote
class VoicePlans(unittest.TestCase):
 def setUp(self):
    self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.folder=Path(self.tmp.name)
    self.ctx=profile(self.folder);self.db=self.ctx.__enter__();self.addCleanup(self.ctx.__exit__,None,None,None)
    self.rpc('model.configure',routes={'chat':[{'provider':'test','id':'fixture','local':True}]})
    self.s=self.rpc('voice.session.begin',title='Reviewed companion',provider='test')['session']
    self.sid=self.s['id'];self.rpc('voice.session.share',sessionId=self.sid,shared=True)
 def rpc(self,a,agent=False,internal=False,**kw):return handle(self.db,self.folder,{'action':a,'requestId':str(uuid4()),**kw},agent=agent,internal=internal)
 def enable(self,want=True):return self.rpc('voice.session.planMode',sessionId=self.sid,enabled=want,confirm='allow-reviewed-plan-drafts')
 def turn(self,**kw):return remote(self.db,self.sid,{'clientTurnId':str(uuid4()),'text':'Prepare a calendar activity','intent':'plan',**kw})['turn']
 def finish(self,c,plan):return self.rpc('voice.worker.finish',internal=True,sessionId=self.sid,turnId=c['turn']['id'],lease=c['lease'],status='completed',provider='test',model='fixture',plan=plan)
 def test_reviewed_plan_queues_only_after_owner_and_each_local_consent(self):
    with self.assertRaises(RuntimeProblem):self.turn()
    with self.assertRaises(RuntimeProblem):self.rpc('voice.session.planMode',sessionId=self.sid,enabled=True)
    self.enable()
    t=self.turn();claim=self.rpc('voice.worker.claim',internal=True)['claim']
    self.assertTrue(any(x['tool']=='calendar.create_event' for x in claim['planTools']))
    self.assertFalse(any(x['tool']=='telegram.send' for x in claim['planTools']))
    args={'title':'Fixture activity','start':'2027-01-05T10:00:00+03:00','end':'2027-01-05T11:00:00+03:00','timezone':'Europe/Moscow'}
    self.finish(claim,{'title':'Reviewed plan','steps':[{'tool':'calendar.create_event','args':args}]})
    d=self.rpc('voice.turn.get',sessionId=self.sid,turnId=t['id'])['turn']['planDraft'];self.assertEqual(d['state'],'pending')
    self.assertEqual(self.rpc('plan.list')['items'],[])
    q=dict(sessionId=self.sid,turnId=t['id'],digest=d['digest'],confirm='accept-voice-plan:'+d['digest'])
    with self.assertRaises(RuntimeProblem):self.rpc('voice.plan.accept',agent=True,**q)
    with self.assertRaises(RuntimeProblem):self.rpc('voice.plan.accept',**{**q,'confirm':'wrong'})
    # Existing focused window must not become an unseen part of a mobile plan.
    self.rpc('context.set',view={'space':'workspace','selection':'UNRELATED CURRENT DESKTOP'})
    a=self.rpc('voice.plan.accept',**q)
    self.assertEqual(self.rpc('voice.plan.accept',**q)['planId'],a['planId'])
    p=self.rpc('plan.get',id=a['planId'])['plan'];self.assertEqual(p['sourceView'],{})
    self.rpc('scheduler.tick',internal=True)
    p=self.rpc('plan.get',id=a['planId'])['plan'];self.assertEqual(p['steps'][0]['state'],'waiting_approval')
    proposals=self.rpc('proposal.list')['items'];self.assertEqual(len(proposals),1)
    self.assertEqual(self.db.execute("SELECT COUNT(*) FROM occurrences WHERE subject='Fixture activity'").fetchone()[0],0)
    self.rpc('proposal.resolve',id=proposals[0]['id'],decision='accept')
    for _ in range(5):self.rpc('scheduler.tick',internal=True)
    self.assertEqual(self.rpc('plan.get',id=a['planId'])['plan']['state'],'completed')
    self.assertEqual(self.db.execute("SELECT COUNT(*) FROM occurrences WHERE subject='Fixture activity'").fetchone()[0],1)
 def test_invalid_or_revoked_drafts_never_execute(self):
    self.enable();t=self.turn();c=self.rpc('voice.worker.claim',internal=True)['claim']
    self.finish(c,{'title':'Prohibited','steps':[{'tool':'telegram.send','args':{'personId':'person','fileId':'file'}}]})
    self.assertEqual(self.rpc('voice.turn.get',sessionId=self.sid,turnId=t['id'])['turn']['error'],'plan_tool_not_allowed')
    t=self.turn();c=self.rpc('voice.worker.claim',internal=True)['claim'];self.finish(c,{'title':'Read only','steps':[{'tool':'memory.search','args':{'query':'fixture'}}]})
    d=self.rpc('voice.turn.get',sessionId=self.sid,turnId=t['id'])['turn']['planDraft'];q=dict(sessionId=self.sid,turnId=t['id'],digest=d['digest'],confirm='accept-voice-plan:'+d['digest'])
    self.rpc('permissions.set',scope='tool',name='memory.search',deny=True)
    with self.assertRaises(RuntimeProblem):self.rpc('voice.plan.accept',**q)
    self.enable(False)
    self.assertEqual(self.rpc('voice.turn.get',sessionId=self.sid,turnId=t['id'])['turn']['planDraft']['state'],'rejected')
    self.assertEqual(self.rpc('plan.list')['items'],[])
 def test_privacy_change_after_plan_accept_blocks_even_later_local_approval(self):
    self.enable()
    src=self.rpc('entity.save',entity={'kind':'Note','title':'Bound evidence','body':'exact private fixture'})['entity']
    w=self.rpc('context.window.set',windowId=str(uuid4()),kind='desktop',view={'space':'workspace','documentId':src['id']},activate=True)['window']
    p=self.rpc('context.window.get',windowId=w['id'])
    self.rpc('voice.session.context',sessionId=self.sid,windowId=w['id'],windowRevision=w['revision'],contextDigest=p['contextDigest'],confirm='bind-current-window-context',shareWithCompanion=True)
    t=self.turn(useContext=True);c=self.rpc('voice.worker.claim',internal=True)['claim']
    self.finish(c,{'title':'Bound draft','steps':[{'tool':'document.create','args':{'name':'Fixture derived note','text':'exact private fixture'}}]})
    d=self.rpc('voice.turn.get',sessionId=self.sid,turnId=t['id'])['turn']['planDraft']
    plan=self.rpc('voice.plan.accept',sessionId=self.sid,turnId=t['id'],digest=d['digest'],confirm='accept-voice-plan:'+d['digest'])['planId']
    self.rpc('scheduler.tick',internal=True)
    p=self.rpc('proposal.list')['items'][0];self.assertEqual(p['status'],'pending')
    self.rpc('entity.save',entity={**src,'private':True})
    with self.assertRaisesRegex(RuntimeProblem,'source_context_changed'):self.rpc('proposal.resolve',id=p['id'],decision='accept')
    self.rpc('scheduler.tick',internal=True)
    self.assertEqual(self.rpc('plan.get',id=plan)['plan']['error'],'source_context_changed')
    self.assertEqual(self.rpc('proposal.list')['items'][0]['status'],'cancelled')
