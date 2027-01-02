"""Actual SQLite semantic review tests. Model outputs are always fixtures here."""
import tempfile,unittest
from pathlib import Path
from uuid import uuid4
from core.adapters.storage import profile
from core.application.runtime import handle
from core.application.runtime_entities import save,native,RuntimeProblem
class Semantic(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.folder=Path(self.tmp.name)/'owner';self.ctx=profile(self.folder);self.db=self.ctx.__enter__()
  self.r=self.rt('recording.begin',title='Synthetic lecture',audioRef='fixture')['recording'];self.rid=self.r['id']
  self.seg=self.rt('recording.segment',recordingId=self.rid,timeMs=2000,endMs=4500,provider='fixture',text='Домашнее задание: подготовить доклад. Термин называется условным.')['entity']
  self.rt('recording.finish',recordingId=self.rid,durationMs=4500)
  self.p=self.rt('recording.semantic.preview',recordingId=self.rid)
  self.q=dict(recordingId=self.rid,offset=0,packetDigest=self.p['packetDigest'],provider='fixture',requestId=str(uuid4()))
  self.items=[dict(kind='Task',title='Доклад',body='Подготовить доклад.',citations=[self.p['citations'][0]['digest']])]
 def tearDown(self):
  self.ctx.__exit__(None,None,None);self.tmp.cleanup()
 def rt(self,a,**kw):return handle(self.db,self.folder,dict(action=a,requestId=str(uuid4()),**kw))
 def internal(self,a,**kw):return handle(self.db,self.folder,dict(action=a,**(self.q|kw)),internal=True)
 def drafted(self):
  self.assertFalse(self.internal('recording.semantic.reserve')['cached'])
  return self.internal('recording.semantic.store',model='synthetic-reason',items=self.items)['draft']
 def test_review_is_exact_and_explicit(self):
  self.assertEqual(self.p['citations'][0]['location']['timeMs'],2000)
  with self.assertRaisesRegex(RuntimeProblem,'permission_denied'):handle(self.db,self.folder,dict(action='recording.semantic.reserve',**self.q))
  with self.assertRaisesRegex(RuntimeProblem,'permission_denied'):handle(self.db,self.folder,dict(action='recording.semantic.preview',recordingId=self.rid),agent=True)
  d=self.drafted();self.assertTrue(self.internal('recording.semantic.reserve')['cached'])
  x=self.rt('recording.semantic.list',recordingId=self.rid)['items'][0];self.assertTrue(x['current']);self.assertFalse(x['interpretationVerified'])
  c=dict(recordingId=self.rid,draftId=d['id'],itemId=d['items'][0]['id'])
  with self.assertRaisesRegex(RuntimeProblem,'confirmation_required'):self.rt('recording.semantic.accept',**c)
  a=self.rt('recording.semantic.accept',**c,confirm='save-reviewed-semantic-candidate',body='Проверено владельцем')['entity']
  self.assertEqual(a['body'],'Проверено владельцем');self.assertNotIn('due',a['meta']);self.assertIn(self.seg['id'],a['meta']['evidenceSourceIds']);self.assertFalse(a['meta']['interpretationVerified'])
  self.assertTrue(self.rt('recording.semantic.accept',**c,confirm='save-reviewed-semantic-candidate')['reused'])
 def test_failed_attempt_cannot_silently_repeat(self):
  self.internal('recording.semantic.reserve')
  with self.assertRaisesRegex(RuntimeProblem,'semantic_attempt_requires_new_request'):self.internal('recording.semantic.reserve')
  with self.assertRaisesRegex(RuntimeProblem,'invalid_semantic_citations'):self.internal('recording.semantic.store',model='fixture',items=[{**self.items[0],'citations':['0'*64]}])
  self.assertTrue(self.internal('recording.semantic.fail')['recorded'])
  with self.assertRaisesRegex(RuntimeProblem,'semantic_attempt_requires_new_request'):self.internal('recording.semantic.reserve')
 def test_stale_and_forgotten_sources(self):
  d=self.drafted()
  with self.db:save(self.db,{**self.seg,'body':'Revised synthetic text'})
  rows=self.rt('recording.semantic.list',recordingId=self.rid)['items'];self.assertFalse(rows[0]['current']);self.assertEqual(rows[0]['items'],[])
  with self.assertRaisesRegex(RuntimeProblem,'lecture_packet_changed'):self.rt('recording.semantic.accept',recordingId=self.rid,draftId=d['id'],itemId=d['items'][0]['id'],confirm='save-reviewed-semantic-candidate')
  cur=native(self.db,self.seg['id']);self.rt('entity.forget',id=cur['id'],revision=cur['revision'],confirmId=cur['id'])
  self.assertEqual(self.rt('recording.semantic.list',recordingId=self.rid)['items'],[])
