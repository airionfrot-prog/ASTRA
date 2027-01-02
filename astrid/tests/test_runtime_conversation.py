import tempfile,unittest,json
from pathlib import Path
from uuid import uuid4
from core.adapters.storage import profile
from core.application.runtime import handle
from core.application.runtime_entities import RuntimeProblem,enc
from core.application.runtime_conversation import remote
class VoiceSession(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.folder=Path(self.temp.name);self.context=profile(self.folder);self.db=self.context.__enter__();self.addCleanup(self.context.__exit__,None,None,None)
        self.rpc('model.configure',routes={'chat':[{'provider':'local-test','id':'stub','local':True},{'provider':'remote-test','id':'stub','local':False}]})
    def rpc(self,a,agent=False,internal=False,**q):
        q={'action':a,'requestId':str(uuid4()),**q}
        return handle(self.db,self.folder,q,agent=agent,internal=internal)
    def begin(self,name='Fixture session',**kw):
        return self.rpc('voice.session.begin',title=name,provider='local-test',**kw)['session']
    def submit(self,s,text,client=None):
        return self.rpc('voice.turn.submit',sessionId=s['id'],clientTurnId=client or str(uuid4()),text=text)['turn']
    def claim(self):
        return self.rpc('voice.worker.claim',internal=True)['claim']
    def finish(self,c,**q):
        return self.rpc('voice.worker.finish',internal=True,sessionId=c['session']['id'],turnId=c['turn']['id'],lease=c['lease'],**q)
    def test_isolation_consent_history_replay(self):
        for a in ('voice.session.list','voice.worker.claim','voice.session.begin'):
            with self.assertRaises(RuntimeProblem):self.rpc(a,agent=True,title='Fixture',provider='local-test')
        with self.assertRaises(RuntimeProblem):self.rpc('voice.worker.claim')
        with self.assertRaises(RuntimeProblem):self.rpc('voice.session.begin',title='Remote',provider='remote-test',localOnly=False)
        with self.assertRaises(RuntimeProblem):self.rpc('voice.session.begin',title='Remote',provider='remote-test',localOnly=True)
        s=self.begin();other=self.begin('Other')
        prior=self.submit(other,'OTHER SESSION CONTENT')
        c=self.claim();self.assertEqual(c['turn']['id'],prior['id']);self.assertEqual(c['history'],[])
        self.finish(c,status='completed',answer='OTHER ANSWER',provider='local-test',model='stub')
        turn=self.submit(s,'Первый');self.assertEqual(self.submit(s,'Первый',turn['id']),turn)
        with self.assertRaises(RuntimeProblem):self.submit(s,'changed',turn['id'])
        c=self.claim();self.assertEqual(c['history'],[])
        self.finish(c,status='completed',answer='Ответ один',provider='local-test',model='stub')
        self.submit(s,'Второй');c=self.claim();self.assertEqual(c['history'],[{'user':'Первый','assistant':'Ответ один'}]);self.assertNotIn('OTHER',enc(c))
        self.assertTrue(self.finish(c,status='completed',answer='Ответ два',provider='local-test',model='stub')['applied'])
        self.assertEqual(self.rpc('voice.turn.list',sessionId=s['id'])['items'][-1]['answer'],'Ответ два')
    def test_relay_revocation_private_forget_and_recovery(self):
        s=self.begin();sid=s['id'];q={'clientTurnId':str(uuid4()),'text':'fixture private material'}
        with self.assertRaises(RuntimeProblem):remote(self.db,sid,q)
        self.rpc('voice.session.share',sessionId=sid,shared=True)
        a=remote(self.db,sid,q)['turn'];self.assertEqual(a,remote(self.db,sid,q)['turn'])
        c=self.claim();self.rpc('voice.session.share',sessionId=sid,shared=False)
        with self.assertRaises(RuntimeProblem):self.finish(c,status='completed',answer='should not survive',provider='local-test',model='stub')
        with self.assertRaises(RuntimeProblem):remote(self.db,sid)
        self.assertEqual(self.rpc('voice.turn.get',sessionId=sid,turnId=a['id'])['turn']['error'],'sharing_revoked')
        self.rpc('voice.session.share',sessionId=sid,shared=True)
        a=self.submit(s,'Another turn');c=self.claim()
        r=self.rpc('entity.get',id=sid)['entity'];r['private']=True;r=self.rpc('entity.save',entity=r)['entity']
        with self.assertRaises(RuntimeProblem):remote(self.db,sid)
        with self.assertRaises(RuntimeProblem):self.finish(c,status='completed',answer='should not survive',provider='local-test',model='stub')
        r['private']=False;r=self.rpc('entity.save',entity=r)['entity']
        with self.assertRaises(RuntimeProblem):remote(self.db,sid)
        t=self.submit(s,'Crash');c=self.claim()
        key='voice:turn:'+sid+':'+t['id']
        with self.db:
            row=json.loads(self.db.execute('SELECT v FROM rt_state WHERE k=?',(key,)).fetchone()[0]);row['leaseUntil']='2000-01-01T00:00:00+00:00';self.db.execute('UPDATE rt_state SET v=? WHERE k=?',(enc(row),key))
        self.assertIsNone(self.claim());self.assertEqual(self.rpc('voice.turn.get',sessionId=sid,turnId=t['id'])['turn']['error'],'outcome_unknown')
        self.rpc('entity.forget',id=sid,revision=r['revision'],confirmId=sid)
        self.assertFalse(self.db.execute('SELECT 1 FROM rt_state WHERE k LIKE ? OR instr(v,?)>0',('voice:turn:'+sid+':%','fixture private material')).fetchone())
        with self.assertRaises(RuntimeProblem):self.rpc('voice.turn.list',sessionId=sid)
    def test_share_replay_and_folder_exclusion_never_restore_grant(self):
        begin_args=dict(title='New paired fixture',provider='local-test',requestId=str(uuid4()))
        s=self.rpc('voice.session.begin',**begin_args)['session'];sid=s['id']
        grant=dict(sessionId=sid,shared=True,requestId=str(uuid4()))
        self.rpc('voice.session.share',**grant);self.rpc('voice.session.share',sessionId=sid,shared=False)
        self.assertFalse(self.rpc('voice.session.share',**grant)['session']['shared'])
        self.rpc('voice.session.share',sessionId=sid,shared=True)
        record=self.rpc('entity.get',id=sid)['entity'];record['meta']['sourcePath']='/fictional/private/dialog';record=self.rpc('entity.save',entity=record)['entity']
        self.rpc('privacy.folders.set',paths=['/fictional/private'],libraryIds=[])
        with self.assertRaises(RuntimeProblem):remote(self.db,sid)
        self.rpc('privacy.folders.set',paths=[],libraryIds=[])
        with self.assertRaises(RuntimeProblem):remote(self.db,sid)
        self.rpc('entity.forget',id=sid,revision=record['revision'],confirmId=sid)
        with self.assertRaises(RuntimeProblem):self.rpc('voice.session.begin',**begin_args)
