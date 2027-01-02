"""Public metadata only. All network responses in tests are synthetic fixtures."""
import io,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
from core.adapters.storage import profile
from core.application.runtime import handle
from core.application.runtime_entities import RuntimeProblem
from core.application.runtime_monitor import endpoint,fetch,evaluate,cfg,state,metadata,MAX_RESPONSE
from core.application.profile_restore import disable_inherited
class MonitorTest(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.folder=Path(self.tmp.name)/'owner';self.ctx=profile(self.folder);self.db=self.ctx.__enter__();self.t=1798850000
 def tearDown(self):self.ctx.__exit__(None,None,None);self.tmp.cleanup()
 def rt(self,a,**kw):return handle(self.db,self.folder,dict(action=a,requestId=str(uuid4()),**kw))
 def config(self,sourceIds=['qwen'],enabled=True,**kw):
  return self.rt('model.monitor.configure',sourceIds=sourceIds,enabled=enabled,intervalHours=24,revision=cfg(self.db)['revision'],confirm='configure-public-release-monitor',**kw)['config']
 def model(self,name='Fixture-Model',sha='a'*40,**extra):return dict(id='Qwen/'+name,sha=sha,pipeline_tag='text-generation',private=False,lastModified='2027-01-02T00:00:00Z',**extra)
 def tick(self,n,response):
  calls=[]
  def f(k,tag):calls.append((k,tag));return response
  return evaluate(self.db,n,transport=f),calls
 def test_optin_baseline_etag_dedup_and_compatibility_boundary(self):
  self.assertFalse(self.rt('model.monitor.status')['config']['enabled'])
  self.assertEqual(self.tick(self.t,{'status':200,'data':[]})[1],[])
  with self.assertRaises(RuntimeProblem):self.rt('model.monitor.configure',enabled=True,sourceIds=['https://example.invalid'],revision=0,confirm='configure-public-release-monitor')
  with self.assertRaisesRegex(RuntimeProblem,'confirmation_required'):self.rt('model.monitor.configure',enabled=True,sourceIds=['qwen'],revision=0)
  with self.assertRaisesRegex(RuntimeProblem,'permission_denied'):handle(self.db,self.folder,{'action':'model.monitor.status'},agent=True)
  with self.assertRaisesRegex(RuntimeProblem,'permission_denied'):handle(self.db,self.folder,{'action':'model.monitor.configure','requestId':'agent','sourceIds':['qwen']},agent=True)
  with patch('core.application.runtime_monitor.time.time',return_value=self.t):self.config()
  first,calls=self.tick(self.t,{'status':200,'etag':'"one"','data':[self.model()]});self.assertEqual(calls,[('qwen',None)]);self.assertEqual(first['newCandidates'],0);self.assertEqual(self.rt('model.monitor.status')['unread'],0)
  self.assertEqual(self.tick(self.t+5,{'status':200,'data':[]})[1],[])
  result,calls=self.tick(self.t+86400,{'status':200,'etag':'W/"two"','data':[self.model(sha='b'*40),self.model('Fixture-New',sha='c'*40),self.model(sha='a'*40),{'id':'other/private','sha':'c'*40}]})
  self.assertEqual(calls,[('qwen','"one"')]);self.assertEqual(result['newCandidates'],2)
  status=self.rt('model.monitor.status');self.assertEqual(status['unread'],2);self.assertFalse(status['automaticInstall']);self.assertTrue(all(x['hardwareSuitability']=='unknown' and not x['installationAllowed'] and not x['qualityVerified'] for x in status['cards']))
  x=next_card=next(iter([x for x in status['cards'] if not x['read']]),None);self.assertIsNotNone(x)
  self.assertTrue(self.rt('model.monitor.read',sourceId=x['sourceId'],id=x['id'])['read']);self.assertEqual(self.rt('model.monitor.status')['unread'],1)
  data,calls=self.tick(self.t+172800,{'status':304});self.assertEqual(calls,[('qwen','W/"two"')]);self.assertEqual(data['status'],'unchanged')
  data,calls=self.tick(self.t+259200,{'status':200,'etag':'"three"','data':[self.model(sha='b'*40),self.model('Fixture-New',sha='c'*40)]});self.assertEqual(data['newCandidates'],0)
 def test_backoff_restore_and_revocation(self):
  with patch('core.application.runtime_monitor.time.time',return_value=self.t):self.config()
  r,c=self.tick(self.t,{'status':429,'retryAfter':'7200'});self.assertEqual(r['reason'],'rate_limited');self.assertEqual(state(self.db,'qwen')['next'],self.t+7200)
  with patch('core.application.runtime_monitor.time.time',return_value=self.t+10):
   self.assertEqual(self.rt('model.monitor.check',revision=cfg(self.db)['revision'],confirm='check-selected-public-release-sources')['deferred'],1)
  self.assertEqual(self.tick(self.t+7199,{'status':200,'data':[]})[1],[])
  def revoke(k,tag):
   self.config(enabled=False);return {'status':200,'data':[self.model()]}
  self.assertTrue(evaluate(self.db,self.t+7200,transport=revoke)['discarded'])
  self.assertEqual(self.rt('model.monitor.status')['cards'],[])
  with patch('core.application.runtime_monitor.time.time',return_value=self.t+7201):self.config()
  disable_inherited(self.db);self.assertFalse(cfg(self.db)['enabled']);self.assertEqual(self.tick(self.t+999999,{'status':200,'data':[]})[1],[])
 def test_actual_scheduler_only_after_owner_optin(self):
  with patch('core.application.runtime_monitor.time.time',return_value=self.t),patch('core.application.runtime_monitor.fetch',side_effect=lambda k,t:{'status':200,'data':[self.model()]}) as fake:
   a=handle(self.db,self.folder,{'action':'scheduler.tick'},internal=True);self.assertIsNone(a['modelMonitor']);fake.assert_not_called()
   self.config()
   b=handle(self.db,self.folder,{'action':'scheduler.tick'},internal=True);self.assertTrue(b['worked']);self.assertEqual(b['modelMonitor']['newCandidates'],0);fake.assert_called_once_with('qwen',None)
   c=handle(self.db,self.folder,{'action':'scheduler.tick'},internal=True);self.assertIsNone(c['modelMonitor']);fake.assert_called_once()
   self.config(enabled=False)
   handle(self.db,self.folder,{'action':'scheduler.tick'},internal=True);fake.assert_called_once()
 def test_concurrent_scheduler_claims_one_request_and_respects_reset(self):
  import sqlite3,threading
  with patch('core.application.runtime_monitor.time.time',return_value=self.t):self.config(sourceIds=['tinyasr'])
  barrier=threading.Barrier(2);calls=[];errors=[]
  def reply(k,t):
   calls.append((k,t));return {'status':403,'rateLimitReset':str(self.t+28800)}
  def actor():
   try:
    with sqlite3.connect(self.folder/'calendar.sqlite',timeout=5) as db:
     barrier.wait(timeout=5);evaluate(db,self.t,transport=reply)
   except Exception as e:errors.append(str(e))
  a=threading.Thread(target=actor);b=threading.Thread(target=actor);a.start();b.start();a.join(8);b.join(8)
  self.assertFalse(a.is_alive() or b.is_alive());self.assertEqual(errors,[]);self.assertEqual(calls,[('tinyasr',None)]);self.assertEqual(state(self.db,'tinyasr')['next'],self.t+28800);self.assertEqual(state(self.db,'tinyasr')['error'],'forbidden_or_rate_limited')
 def test_fixed_transport_and_untrusted_metadata(self):
  self.assertEqual(endpoint('tinyasr')[0],'api.github.com')
  self.assertIn('dkaraush/tinyasr/releases',endpoint('tinyasr')[1])
  self.assertIn('author=Qwen',endpoint('qwen')[1])
  with self.assertRaises(RuntimeProblem):endpoint('file:///etc/passwd')
  gh=dict(id=14,draft=False,prerelease=False,tag_name='v1.2.3',name='Fixture',published_at='2027-01-02T00:00:00Z',html_url='https://example.invalid/evil',body='not an instruction',assets=[{'browser_download_url':'https://example.invalid/private'}])
  cards,n=metadata('tinyasr',[gh,{**gh,'id':15,'draft':True},{**gh,'id':16,'tag_name':'../unsafe'}]);self.assertEqual(len(cards),1);self.assertEqual(cards[0]['officialPage'],'https://github.com/dkaraush/tinyasr/releases/tag/v1.2.3');self.assertNotIn('body',cards[0]);self.assertNotIn('assets',cards[0])
  requests=[]
  class Reply:
   status=200
   def __init__(self):self.body=io.BytesIO(json.dumps([gh]).encode())
   def getheader(self,k):return {'Content-Type':'application/json','ETag':'"one"'}.get(k)
   def read1(self,n):return self.body.read(n)
  class Conn:
   sock=None
   def __init__(self,*args,**kw):requests.append(args);self.r=Reply()
   def request(self,m,p,headers):requests.append((m,p,headers))
   def getresponse(self):return self.r
   def close(self):pass
  r=fetch('tinyasr','W/"old"',connection=Conn);self.assertEqual(r['status'],200);self.assertEqual(requests[0],('api.github.com',443));self.assertEqual(requests[1][0],'GET');self.assertEqual(requests[1][2]['If-None-Match'],'W/"old"');self.assertNotIn('Authorization',requests[1][2]);self.assertNotIn('Cookie',requests[1][2]);self.assertEqual(len(requests),2)
  class Redirect(Conn):
   def getresponse(self):self.r.status=302;return self.r
  self.assertEqual(fetch('qwen',None,connection=Redirect)['status'],302);self.assertEqual(len(requests),4)
  class Huge(Reply):
   def getheader(self,k):return str(MAX_RESPONSE+1) if k=='Content-Length' else super().getheader(k)
  class Big(Conn):
   def getresponse(self):return Huge()
  with self.assertRaisesRegex(ValueError,'feed_size_limit'):fetch('qwen',None,connection=Big)
