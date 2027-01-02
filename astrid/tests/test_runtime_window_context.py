import tempfile,unittest,json
from pathlib import Path
from uuid import uuid4
from core.adapters.storage import profile
from core.application.runtime import handle
from core.application.runtime_entities import RuntimeProblem,enc
from core.application.runtime_conversation import remote
class ContextWindows(unittest.TestCase):
 def setUp(self):
    self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.folder=Path(self.tmp.name)
    self.ctx=profile(self.folder);self.db=self.ctx.__enter__();self.addCleanup(self.ctx.__exit__,None,None,None)
    self.rpc('model.configure',routes={'chat':[{'provider':'test','id':'fixture','local':True}]})
 def rpc(self,a,agent=False,internal=False,**kw):return handle(self.db,self.folder,{'action':a,'requestId':str(uuid4()),**kw},agent=agent,internal=internal)
 def record(self,title,body,private=False):return self.rpc('entity.save',entity=dict(kind='Note',title=title,body=body,private=private))['entity']
 def w(self,d,active=True,i=None):return self.rpc('context.window.set',windowId=i or str(uuid4()),kind='desktop',view={'space':'workspace','documentId':d['id'],'selection':d['body']},activate=active)['window']
 def begin(self):return self.rpc('voice.session.begin',title='Explicit session',provider='test')['session']
 def bind(self,s,w,share=False,**kw):
    p=self.rpc('context.window.get',windowId=w['id'])
    return self.rpc('voice.session.context',sessionId=s['id'],windowId=w['id'],windowRevision=w['revision'],shareWithCompanion=share,contextDigest=p['contextDigest'],confirm='bind-current-window-context',**kw)
 def test_windows_isolate_and_scope_review(self):
    a=self.record('Source A','Exact selected Alpha phrase');b=self.record('Source B','SECRET SECOND WINDOW',True)
    wa=self.w(a);wb=self.w(b,False)
    self.assertEqual(self.rpc('context.get',agent=True)['view']['documentId'],a['id'])
    self.assertEqual(wb['view'],{'space':'workspace','private':True})
    with self.assertRaises(RuntimeProblem):self.rpc('context.window.list',agent=True)
    s=self.begin();self.rpc('voice.session.share',sessionId=s['id'],shared=True)
    p=self.rpc('context.window.get',windowId=wa['id'])
    self.assertTrue(p['context']['selectionVerified']);self.assertNotIn('SECRET SECOND',enc(p))
    with self.assertRaises(RuntimeProblem):self.rpc('voice.session.context',sessionId=s['id'],windowId=wa['id'],windowRevision=wa['revision'],contextDigest='wrong',confirm='bind-current-window-context')
    self.bind(s,wa,True)
    turn=remote(self.db,s['id'],{'clientTurnId':str(uuid4()),'text':'Explain current page','useContext':True})['turn']
    c=self.rpc('voice.worker.claim',internal=True)['claim'];self.assertIn('Exact selected Alpha phrase',enc(c['context']));self.assertNotIn('SECRET SECOND',enc(c))
    self.rpc('voice.worker.finish',internal=True,sessionId=s['id'],turnId=turn['id'],lease=c['lease'],status='completed',answer='Alpha derived answer',provider='test',model='fixture')
    self.assertEqual(remote(self.db,s['id'])['items'][-1]['answer'],'Alpha derived answer')
    self.rpc('context.window.activate',windowId=wb['id'])
    self.assertTrue(self.rpc('context.get',agent=True)['view']['private'])
    # An unrelated focused private window never replaces the reviewed A snapshot.
    self.assertEqual(remote(self.db,s['id'])['items'][-1]['answer'],'Alpha derived answer')
    a=self.rpc('entity.save',entity={**a,'private':True})['entity']
    self.assertNotIn('Alpha derived answer',enc(remote(self.db,s['id'])))
    self.rpc('entity.forget',id=a['id'],revision=a['revision'],confirmId=a['id'])
    self.assertNotIn('Alpha derived answer',enc(self.rpc('voice.turn.list',sessionId=s['id'])))
    self.assertNotIn('Exact selected Alpha phrase',' '.join(r[0] for r in self.db.execute('SELECT v FROM rt_state')))
 def test_bind_stale_window_and_old_requests(self):
    a=self.record('A','one');b=self.record('B','two');w=self.w(a);s=self.begin()
    self.bind(s,w,False)
    t=self.rpc('voice.turn.submit',sessionId=s['id'],clientTurnId=str(uuid4()),text='Current',useContext=True)['turn']
    c=self.rpc('voice.worker.claim',internal=True)['claim']
    self.w(b,i=w['id'])
    self.assertFalse(self.rpc('voice.worker.allow',internal=True,sessionId=s['id'],turnId=t['id'],lease=c['lease'])['applied'])
    self.assertEqual(self.rpc('voice.turn.get',sessionId=s['id'],turnId=t['id'])['turn']['error'],'context_stale')
    q=dict(windowId=str(uuid4()),kind='desktop',view={'space':'workspace','documentId':a['id']},activate=True,requestId=str(uuid4()))
    x=self.rpc('context.window.set',**q)
    self.w(b,active=True)
    self.rpc('context.window.set',**q)
    self.assertEqual(self.rpc('context.get',agent=True)['view']['documentId'],b['id'])
    self.rpc('context.window.close',windowId=q['windowId'])
    with self.assertRaises(RuntimeProblem):self.rpc('context.window.set',**q)
