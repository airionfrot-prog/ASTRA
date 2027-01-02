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
 def test_selected_record_two_way_review(self):
    from core.application.runtime import handle
    from core.application.runtime_entities import native
    from core.application import runtime_record_sync as rs
    def call(db,a,**kw):return handle(db,self.folder,dict(action=a,requestId=str(uuid.uuid4()),**kw))
    with profile(self.folder) as db:
        x=call(db,'entity.save',entity={'kind':'Note','title':'Shared fixture','body':'Original'})['entity'];call(db,'entity.save',entity={'kind':'Note','title':'UNSELECTED FIXTURE SECRET','private':True})
        sel=call(db,'record.sync.preview',items=[{'kind':'native','id':x['id']}])['items'][0]
        grant=call(db,'record.sync.share',items=[{k:sel[k] for k in ('kind','id','revision','digest')}],confirm='share-selected-records-for-review')['grantId']
    # The HTTP handler closes over this relay's scope, not caller-provided IDs.
    with self.assertRaises(ValueError):Relay(self.folder,self.r.tmp,self.key,share=self.original_share,records_grant=grant,records_only=True)
    self.r.share=None;self.r.records_only=True;self.r.records_grant=grant
    status,data=self.request('/v1/records',None,method='GET');self.assertEqual(status,200,data);self.assertNotIn(b'UNSELECTED',data);item=json.loads(data)['items'][0]
    self.assertEqual(self.request('/v1/records',None,method='GET',origin=True)[0],403);self.assertEqual(self.request('/v1/records',None,method='GET',token='invalid')[0],403)
    for path in ('/v1/conversation','/v1/shared','/v1/conversation/runs'):self.assertEqual(self.request(path,None,method='GET')[0],403)
    self.assertEqual(self.request('/v1/blob/'+'a'*64,b'bad','audio/wav')[0],403)
    q={'requestId':str(uuid.uuid4()),'kind':item['kind'],'id':item['id'],'baseRevision':item['revision'],'baseDigest':item['digest'],'fields':{'body':'Remote reviewed'}}
    post=lambda p:self.request('/v1/records/propose',json.dumps(p).encode())
    self.assertEqual(post({**q,'id':str(uuid.uuid4())})[0],409);status,data=post(q);self.assertEqual(status,200,data);receipt=json.loads(data);self.assertEqual(json.loads(post(q)[1]),receipt)
    self.assertEqual(self.request('/v1/records/review',json.dumps(q).encode())[0],403)
    with profile(self.folder) as db:
        self.assertEqual(native(db,x['id'])['body'],'Original');call(db,'record.sync.review',grantId=grant,proposalId=receipt['proposalId'],digest=receipt['digest'],decision='accept',confirm='review-selected-record-change')
    latest=json.loads(self.request('/v1/records',None,method='GET')[1]);self.assertEqual(latest['items'][0]['fields']['body'],'Remote reviewed');self.assertEqual(latest['proposals'][0]['status'],'accepted')
    with profile(self.folder) as db:call(db,'record.sync.revoke',grantId=grant,confirm='revoke-selected-records')
    self.assertEqual(self.request('/v1/records',None,method='GET')[0],403)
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
 def test_incremental_selected_recording_exact_append_and_conflicts(self):
    # All media is synthetic; re-pair simulation clears only the scoped staging
    # cache, exactly as a new token/session would. Durable DB receipt remains.
    wav=io.BytesIO()
    with wave.open(wav,'wb') as w:w.setparams((1,2,8000,0,'NONE','not compressed'));w.writeframes(b'\x00\x00'*8000)
    audio=wav.getvalue();h=lambda b:hashlib.sha256(b).hexdigest();aud=h(audio)
    def png(color):
      b=io.BytesIO();Image.new('RGB',(5,5),color).save(b,format='PNG');return b.getvalue()
    first=png('red');second=png('blue');ph1=h(first);ph2=h(second)
    m1={'id':str(uuid.uuid4()),'timeMs':100,'text':'First fixture mark','photo':ph1}
    q={'id':str(uuid.uuid4()),'title':'Incremental capture fixture','audio':aud,'durationMs':1000,'recordedAt':1798900000000,'marks':[m1]}
    def post(path,value):return self.request(path,json.dumps(value).encode())
    def plan(value):return post('/v1/recording/plan',value)
    def apply(p):return post('/v1/recording/apply',{'planId':p['planId'],'manifestDigest':p['manifestDigest']})
    def upload(sha,bytes,mime):return self.request('/v1/blob/'+sha,bytes,mime)
    status,raw=plan(q);self.assertEqual(status,200,raw);p=json.loads(raw);self.assertEqual(set(p['missing']),{aud,ph1})
    self.assertEqual(apply(p)[0],409) # no writes before selected bytes arrive
    self.assertEqual(upload(aud,audio,'audio/wav')[0],200);self.assertEqual(upload(ph1,first,'image/png')[0],200)
    status,raw=apply(p);self.assertEqual(status,200,raw);receipt=json.loads(raw);rid=receipt['id'];self.assertEqual(receipt['newMarks'],1)
    # New paired session: no retransmission of verified originals already bound to this exact record.
    self.r.staged.clear();self.r.total=0;self.r.incremental_plans.clear()
    status,raw=plan(q);self.assertEqual(status,200,raw);p=json.loads(raw);self.assertEqual(p['missing'],[]);self.assertTrue(p['alreadyCommitted'])
    status,raw=apply(p);self.assertEqual(status,200,raw);self.assertTrue(json.loads(raw)['reused'])
    # A different source cannot query presence of this audio merely by its digest.
    other={**q,'id':str(uuid.uuid4())};status,raw=plan(other);self.assertEqual(status,200,raw);self.assertEqual(set(json.loads(raw)['missing']),{aud,ph1})
    changed={**q,'marks':[dict(m1,text='Silent overwrite')]};self.assertEqual(plan(changed)[0],409)
    removed={**q,'marks':[]};self.assertEqual(plan(removed)[0],409)
    m2={'id':str(uuid.uuid4()),'timeMs':400,'text':'Second fixture mark','photo':ph2};nextq={**q,'marks':[m1,m2]}
    status,raw=plan(nextq);self.assertEqual(status,200,raw);p2=json.loads(raw);self.assertEqual(p2['missing'],[ph2]);self.assertEqual(upload(ph2,second,'image/png')[0],200)
    status,raw=apply(p2);self.assertEqual(status,200,raw);r2=json.loads(raw);self.assertEqual(r2['id'],rid);self.assertEqual(r2['newMarks'],1);self.assertEqual(r2['marks'],2)
    self.r.staged.clear();self.r.total=0;self.r.incremental_plans.clear();status,raw=plan(nextq);self.assertEqual(status,200,raw);self.assertEqual(json.loads(raw)['missing'],[])
    with profile(self.folder) as db:
      items=dispatch(db,self.folder,dict(op='runtime',action='entity.list',kind='Photo'))['items'];self.assertEqual(len([x for x in items if x['meta'].get('recordingId')==rid]),2)
      marker=next(x for x in items if x['meta'].get('recordingId')==rid)
      new=dispatch(db,self.folder,dict(op='runtime',action='entity.save',entity={**marker,'body':'Locally revised'},requestId=str(uuid.uuid4())))['entity']
    self.assertEqual(plan(nextq)[0],409)
    with profile(self.folder) as db:
      dispatch(db,self.folder,dict(op='runtime',action='entity.save',entity={**new,'body':marker['body']},requestId=str(uuid.uuid4())))
    self.assertEqual(plan(nextq)[0],200)
    with profile(self.folder) as db:
      record=dispatch(db,self.folder,dict(op='runtime',action='entity.get',id=rid))['entity'];record=dispatch(db,self.folder,dict(op='runtime',action='entity.save',entity={**record,'private':True},requestId=str(uuid.uuid4())))['entity']
    self.assertEqual(plan(nextq)[0],409)
    with profile(self.folder) as db:
      dispatch(db,self.folder,dict(op='runtime',action='entity.forget',id=record['id'],revision=record['revision'],confirmId=record['id'],requestId=str(uuid.uuid4())))
      self.assertEqual(json.loads(db.execute('SELECT v FROM rt_state WHERE k=?',('orbit:sync:'+q['id'],)).fetchone()[0]),{'forgotten':True})
    self.assertEqual(plan(nextq)[0],409)
    for binary,mime in [(audio,'audio/wav'),(first,'image/png'),(second,'image/png')]:self.assertEqual(upload(h(binary),binary,mime)[0],200)
    self.assertEqual(post('/v1/recording',nextq)[0],400)
    self.r.voice_only=True;self.assertEqual(plan(nextq)[0],403)
if __name__=='__main__':main()
