"""Actual SQLite history admission, explicit turns, and no implicit leakage."""
import tempfile,unittest
from pathlib import Path
from uuid import uuid4
from core.adapters.storage import profile
from core.application.runtime import handle
from core.application.runtime_conversation import remote
from core.application.runtime_entities import RuntimeProblem
class ReviewedHistory(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.folder=Path(self.tmp.name);self.ctx=profile(self.folder);self.db=self.ctx.__enter__();self.addCleanup(self.ctx.__exit__,None,None,None)
  self.rpc('model.configure',routes={'chat':[{'provider':'fixture','id':'local','local':True},{'provider':'remote','id':'cloud','local':False}]})
  self.sid=self.rpc('voice.session.begin',title='Local owner',provider='fixture',localOnly=True)['session']['id']
 def rpc(self,a,agent=False,internal=False,**kw):return handle(self.db,self.folder,dict(action=a,requestId=str(uuid4()),**kw),agent=agent,internal=internal)
 def bind(self,sid=None,**kw):return self.rpc('voice.worker.dshHistory.bind',internal=True,sessionId=sid or self.sid,sourceSessionId='selected-fixture',cursor=10,sourceDigest='a'*64,items=[dict(seq=5,role='user',text='exact selected text',time=1730000000)],confirm='bind-reviewed-dsh-excerpts-to-local-omnichat',**kw)['binding']
 def test_owner_claim_uses_only_exact_opt_in_and_never_derived_history(self):
  b=self.bind();self.assertTrue(b['restricted']);self.assertEqual(b['count'],1)
  self.assertRaises(RuntimeProblem,self.rpc,'voice.session.share',sessionId=self.sid,shared=True)
  self.assertRaises(RuntimeProblem,remote,self.db,self.sid,{'clientTurnId':str(uuid4()),'text':'forbidden'})
  self.assertRaises(RuntimeProblem,self.rpc,'voice.session.dshHistory.get',agent=True,sessionId=self.sid)
  self.assertRaisesRegex(RuntimeProblem,'dsh_history_chat_only',self.rpc,'voice.session.planMode',sessionId=self.sid,enabled=True,confirm='allow-reviewed-plan-drafts')
  self.assertRaisesRegex(RuntimeProblem,'dsh_history_chat_only',self.rpc,'voice.turn.submit',sessionId=self.sid,clientTurnId=str(uuid4()),text='plan',intent='plan',useDshHistory=True,dshHistoryDigest=b['digest'])
  turn=self.rpc('voice.turn.submit',sessionId=self.sid,clientTurnId=str(uuid4()),text='q',useDshHistory=True,dshHistoryDigest=b['digest'])['turn'];c=self.rpc('voice.worker.claim',internal=True)['claim'];self.assertEqual(c['dshHistory']['items'][0]['text'],'exact selected text')
  self.rpc('voice.worker.finish',internal=True,sessionId=self.sid,turnId=turn['id'],lease=c['lease'],status='completed',provider='fixture',model='local',answer='derived restricted answer')
  turn2=self.rpc('voice.turn.submit',sessionId=self.sid,clientTurnId=str(uuid4()),text='another q')['turn'];c2=self.rpc('voice.worker.claim',internal=True)['claim'];self.assertIsNone(c2['dshHistory']);self.assertEqual(c2['history'],[])
  self.rpc('voice.worker.finish',internal=True,sessionId=self.sid,turnId=turn2['id'],lease=c2['lease'],status='completed',provider='fixture',model='local',answer='clean answer')
  t3=self.rpc('voice.turn.submit',sessionId=self.sid,clientTurnId=str(uuid4()),text='q3',useDshHistory=True,dshHistoryDigest=b['digest'])['turn']
  self.rpc('voice.session.dshHistory.clear',sessionId=self.sid,digest=b['digest'],confirm='clear-reviewed-dsh-history-copy');self.assertEqual(self.rpc('voice.turn.get',sessionId=self.sid,turnId=t3['id'])['turn']['error'],'dsh_history_revoked');self.assertEqual(self.rpc('voice.session.dshHistory.get',sessionId=self.sid)['items'],[])
  self.assertRaises(RuntimeProblem,self.rpc,'voice.session.share',sessionId=self.sid,shared=True)
 def test_no_remote_or_shared_destination_or_direct_owner_worker_injection(self):
  self.assertRaises(RuntimeProblem,self.rpc,'voice.worker.dshHistory.bind',sessionId=self.sid)
  other=self.rpc('voice.session.begin',title='Remote',provider='remote',localOnly=False,confirm='allow-remote-model-for-this-session')['session']['id'];self.assertRaises(RuntimeProblem,self.bind,other)
  self.rpc('voice.session.share',sessionId=self.sid,shared=True);self.assertRaises(RuntimeProblem,self.bind)
