"""Portable HTTPS roundtrip under temporary PKI; no Android/GMS/physical devices involved."""
import base64, hashlib, http.client, io, json, os, secrets, ssl, subprocess, sys, tempfile, threading, uuid, wave
from pathlib import Path
from unittest import TestCase, main
from http.server import HTTPServer
from PIL import Image
from orbit_relay import Relay,handler
from core.adapters.storage import profile
from core.api.desktop import dispatch
class RelayProtocol(TestCase):
 def setUp(self):
    self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);t=Path(self.tmp.name);self.folder=t/'profile';self.folder.mkdir();sdir=t/'blobs';sdir.mkdir();shared=t/'chosen.txt';shared.write_bytes(b'owner-selected example')
    self.original_share=shared;self.key=secrets.token_urlsafe(32);self.r=Relay(self.folder,sdir,self.key,share=shared)
    ca=t/'cert';key=t/'key';subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-sha256','-nodes','-days','1','-subj','/CN=localhost','-addext','subjectAltName=DNS:localhost','-keyout',str(key),'-out',str(ca)],capture_output=True,check=True)
    self.srv=HTTPServer(('127.0.0.1',0),handler(self.r));cs=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);cs.minimum_version=ssl.TLSVersion.TLSv1_2;cs.load_cert_chain(ca,key);self.srv.socket=cs.wrap_socket(self.srv.socket,server_side=True)
    self.ca=ssl.create_default_context(cafile=str(ca));self.thread=threading.Thread(target=self.srv.serve_forever,daemon=True);self.thread.start();self.addCleanup(self.srv.server_close);self.addCleanup(self.srv.shutdown)
 def request(self,path,body,mime='application/json',token=None,method='POST',origin=False):
    c=http.client.HTTPSConnection('localhost',self.srv.server_port,context=self.ca,timeout=12);hdr={'Authorization':'Bearer '+(self.key if token is None else token),'Content-Type':mime}
    if origin:hdr['Origin']='https://example.invalid'
    c.request(method,path,body,headers=hdr);resp=c.getresponse();data=resp.read();c.close();return resp.status,data
 def test_transfer(self):
    buf=io.BytesIO()
    with wave.open(buf,'wb') as w:w.setparams((1,2,16000,1,'NONE',''));w.writeframes(b'\x11\x01'*48000)
    audio=buf.getvalue();buf=io.BytesIO();Image.new('RGB',(46,35),'teal').save(buf,'PNG');pic=buf.getvalue()
    self.assertEqual(self.request('/v1/shared',None,method='GET',token='not-paired')[0],403)
    self.assertEqual(self.request('/v1/shared',None,method='GET',origin=True)[0],403)
    self.original_share.write_bytes(b'Not the version shared by owner')
    self.assertEqual(self.request('/v1/shared',None,method='GET'),(200,b'owner-selected example'))
    for binary,mime in [(audio,'audio/wav'),(pic,'image/png')]:
      digest=hashlib.sha256(binary).hexdigest();self.assertEqual(self.request('/v1/blob/'+digest,binary,mime)[0],200)
    self.assertEqual(self.request('/v1/blob/'+'a'*64,pic,'image/png')[0],400)
    h=lambda x:hashlib.sha256(x).hexdigest();q={'id':str(uuid.uuid4()),'audio':h(audio),'title':'Synthetic recording – TLS acceptance','durationMs':3000,'recordedAt':1798848000000,'marks':[{'id':str(uuid.uuid4()),'timeMs':1000,'photo':h(pic),'text':'Fixture photo'}]}
    a=self.request('/v1/recording',json.dumps(q).encode());self.assertEqual(a[0],200,a);got=json.loads(a[1]);self.assertEqual(got['sha256'],h(audio));self.assertEqual(got['size'],len(audio));self.assertEqual(got['marks'],1)
    self.assertEqual(self.request('/v1/recording',json.dumps(q).encode()),a)
    changed={**q,'marks':q['marks']+[{'id':str(uuid.uuid4()),'timeMs':1200,'text':'Not in the approved manifest'}]}
    self.assertEqual(self.request('/v1/recording',json.dumps(changed).encode())[0],400)
    with profile(self.folder) as db:
      r=dispatch(db,self.folder,dict(op='runtime',action='entity.get',id=got['id']))['entity'];self.assertEqual(r['meta']['status'],'stopped');self.assertEqual(r['meta']['capturedAtMs'],q['recordedAt'])
      media=dispatch(db,self.folder,dict(op='asset',action='get',ref=r['meta']['audioRef'],part=0));self.assertEqual(base64.b64decode(media),audio)
      m=dispatch(db,self.folder,dict(op='runtime',action='entity.list',kind='Photo'))['items'];self.assertEqual(len(m),1);self.assertEqual(m[0]['meta']['timeMs'],1000)
      ref=m[0]['meta']['photoRef'];self.assertEqual(base64.b64decode(dispatch(db,self.folder,dict(op='asset',action='get',ref=ref,part=0))),pic)
    self.r.end=0;self.assertEqual(self.request('/v1/shared',None,method='GET')[0],410)
 def test_scoped_conversation_and_revocation(self):
    from core.application.runtime import handle
    from core.application.runtime_conversation import remote
    def call(db,a,**kw):return handle(db,self.folder,dict(action=a,requestId=str(uuid.uuid4()),**kw))
    with profile(self.folder) as db:
      call(db,'model.configure',routes={'chat':[{'id':'fixture','provider':'fixture','local':True}]})
      a=call(db,'voice.session.begin',title='Paired session',provider='fixture')['session']
      b=call(db,'voice.session.begin',title='Other conversation',provider='fixture')['session']
      call(db,'voice.session.share',sessionId=a['id'],shared=True)
      call(db,'voice.session.share',sessionId=b['id'],shared=True)
      call(db,'voice.turn.submit',sessionId=b['id'],clientTurnId=str(uuid.uuid4()),text='OTHER SECRET FIXTURE')
    self.r.conversation=a['id'];self.r.voice_only=True
    v=self.request('/v1/conversation',None,method='GET');self.assertEqual(v[0],200,v)
    self.assertEqual(json.loads(v[1])['session']['id'],a['id']);self.assertNotIn(b'OTHER SECRET',v[1])
    q={'clientTurnId':str(uuid.uuid4()),'text':'Mobile request fixture'}
    result=self.request('/v1/conversation/turn',json.dumps(q).encode());self.assertEqual(result[0],200,result)
    retry=self.request('/v1/conversation/turn',json.dumps(q).encode());self.assertEqual(retry[0],200);self.assertEqual(json.loads(retry[1]),json.loads(result[1]))
    self.assertEqual(self.request('/v1/conversation/turn',json.dumps({**q,'sessionId':b['id']}).encode())[0],400)
    self.assertEqual(self.request('/v1/blob/'+'a'*64,b'fixture','audio/wav')[0],403)
    self.assertEqual(self.request('/v1/conversation',None,method='GET',origin=True)[0],403)
    with profile(self.folder) as db:call(db,'voice.session.share',sessionId=a['id'],shared=False)
    self.assertEqual(self.request('/v1/conversation',None,method='GET')[0],403)
    self.assertEqual(self.request('/v1/conversation/turn',json.dumps(q).encode())[0],400)
 def test_companion_context_and_plan_scope(self):
    from core.application.runtime import handle
    from core.application.runtime_entities import save
    def call(db,a,**kw):return handle(db,self.folder,dict(action=a,requestId=str(uuid.uuid4()),**kw))
    with profile(self.folder) as db:
      call(db,'model.configure',routes={'chat':[{'id':'fixture','provider':'fixture','local':True}]})
      a=call(db,'voice.session.begin',title='Paired context',provider='fixture')['session']
      call(db,'voice.session.share',sessionId=a['id'],shared=True)
      with db:source=save(db,dict(kind='Note',title='QA reviewed source',body='Fixture exact current window evidence'))
      w=call(db,'context.window.set',windowId=str(uuid.uuid4()),kind='desktop',view={'space':'workspace','documentId':source['id'],'selection':'Fixture exact current window evidence'},activate=True)['window']
      preview=call(db,'context.window.get',windowId=w['id'])
      call(db,'voice.session.context',sessionId=a['id'],windowId=w['id'],windowRevision=w['revision'],contextDigest=preview['contextDigest'],shareWithCompanion=True,confirm='bind-current-window-context')
    self.r.conversation=a['id'];self.r.voice_only=True
    q={'clientTurnId':str(uuid.uuid4()),'text':'Prepare a scoped plan','useContext':True,'intent':'plan'}
    self.assertEqual(self.request('/v1/conversation/turn',json.dumps(q).encode())[0],400)
    with profile(self.folder) as db:call(db,'voice.session.planMode',sessionId=a['id'],enabled=True,confirm='allow-reviewed-plan-drafts')
    status,data=self.request('/v1/conversation/turn',json.dumps(q).encode());self.assertEqual(status,200,data)
    result=json.loads(data)['turn'];self.assertTrue(result['usedContext']);self.assertEqual(result['intent'],'plan');self.assertNotIn('Fixture exact current window evidence',data.decode())
    self.assertEqual(self.request('/v1/conversation/turn',json.dumps({**q,'confirm':'fake-owner-accept'}).encode())[0],400)
    self.assertEqual(self.request('/v1/conversation/plan/accept',json.dumps(q).encode())[0],403)
    with profile(self.folder) as db:
      c=handle(db,self.folder,{'action':'voice.worker.claim'},internal=True)['claim'];self.assertIn('Fixture exact current window evidence',str(c['context']))
      self.assertEqual(c['turn']['intent'],'plan')
      call(db,'voice.session.context',sessionId=a['id'],clear=True)
      affected=handle(db,self.folder,dict(action='voice.worker.allow',sessionId=a['id'],turnId=c['turn']['id'],lease=c['lease']),internal=True)
      self.assertFalse(affected['applied'])
    current=json.loads(self.request('/v1/conversation',None,method='GET')[1]);self.assertEqual(current['items'][0]['error'],'context_unavailable')
 def test_scoped_run_control_and_grant_revocation(self):
    from core.application.runtime import handle
    def call(db,a,**kw):return handle(db,self.folder,dict(action=a,requestId=str(uuid.uuid4()),**kw))
    with profile(self.folder) as db:
      call(db,'model.configure',routes={'chat':[{'id':'fixture','provider':'fixture','local':True}]})
      a=call(db,'voice.session.begin',title='Selected runs',provider='fixture')['session']
      b=call(db,'voice.session.begin',title='Other secret session',provider='fixture')['session']
      call(db,'voice.session.share',sessionId=a['id'],shared=True)
      call(db,'voice.session.planMode',sessionId=a['id'],enabled=True,confirm='allow-reviewed-plan-drafts')
      unrelated=call(db,'plan.enqueue',title='Unrelated owner plan',steps=[{'tool':'system.health','args':{}}])['plan']
    self.r.conversation=a['id'];self.r.voice_only=True
    status,data=self.request('/v1/conversation/runs',None,method='GET');self.assertEqual(status,200);self.assertEqual(json.loads(data)['items'],[])
    q={'clientTurnId':str(uuid.uuid4()),'text':'Prepare a study plan','intent':'plan'}
    self.assertEqual(self.request('/v1/conversation/turn',json.dumps(q).encode())[0],200)
    with profile(self.folder) as db:
      c=handle(db,self.folder,{'action':'voice.worker.claim'},internal=True)['claim'];self.assertEqual(c['session']['id'],a['id'])
      handle(db,self.folder,dict(action='voice.worker.finish',sessionId=a['id'],turnId=c['turn']['id'],lease=c['lease'],status='completed',provider='fixture',model='fixture',plan={'title':'Reviewed fixture task','steps':[{'tool':'memory.search','args':{'query':'Anatomy'}}]}),internal=True)
      t=call(db,'voice.turn.get',sessionId=a['id'],turnId=c['turn']['id'])['turn'];digest=t['planDraft']['digest'];prepared=call(db,'voice.plan.accept',sessionId=a['id'],turnId=c['turn']['id'],digest=digest,confirm='accept-voice-plan:'+digest);pid=prepared['planId']
    def control(pid,cmd,rid=None):return self.request('/v1/conversation/run',json.dumps({'planId':pid,'command':cmd,'requestId':rid or str(uuid.uuid4())}).encode())
    self.assertEqual(control(pid,'pause')[0],403)
    with profile(self.folder) as db:call(db,'voice.session.runControl',sessionId=a['id'],enabled=True,confirm='allow-current-session-run-control')
    report=json.loads(self.request('/v1/conversation/runs',None,method='GET')[1]);self.assertEqual([x['id'] for x in report['items']],[pid]);self.assertNotIn('Anatomy',json.dumps(report));self.assertNotIn(unrelated['id'],json.dumps(report));self.assertEqual(control(unrelated['id'],'pause')[0],403)
    rid=str(uuid.uuid4());first=control(pid,'pause',rid);self.assertEqual(first[0],200,first);self.assertEqual(json.loads(first[1])['plan']['state'],'paused');self.assertEqual(control(pid,'pause',rid)[0],200)
    self.assertEqual(control(pid,'resume')[0],200);self.assertEqual(control(pid,'cancel')[0],200)
    q={'clientTurnId':str(uuid.uuid4()),'text':'Mobile request to cancel'};self.assertEqual(self.request('/v1/conversation/turn',json.dumps(q).encode())[0],200)
    with profile(self.folder) as db:
      owner_turn=call(db,'voice.turn.submit',sessionId=a['id'],clientTurnId=str(uuid.uuid4()),text='Owner private pending request')['turn']
    self.assertEqual(self.request('/v1/conversation/run',json.dumps({'turnId':owner_turn['id'],'command':'cancel'}).encode())[0],403)
    self.assertEqual(self.request('/v1/conversation/run',json.dumps({'turnId':q['clientTurnId'],'command':'cancel'}).encode())[0],200)
    with profile(self.folder) as db:call(db,'voice.session.share',sessionId=a['id'],shared=False)
    self.assertEqual(control(pid,'resume')[0],403);self.assertEqual(self.request('/v1/conversation/runs',None,method='GET')[0],403)
if __name__=='__main__':main()
