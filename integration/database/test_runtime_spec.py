"""Contract tests with temporary SQLite profiles; no real accounts or devices."""
import base64, hashlib, json, os, subprocess, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
from core.adapters.storage import profile
from core.application.runtime import handle as runtime
from core.application.runtime_entities import RuntimeProblem
from core.application.runtime_connectors import send_telegram, telegram_intent,moodle
class Runtime(unittest.TestCase):
 def setUp(self):
    self.dir=tempfile.TemporaryDirectory();self.root=Path(self.dir.name);self.p=profile(self.root);self.db=self.p.__enter__()
 def tearDown(self):
    self.p.__exit__(None,None,None);self.dir.cleanup()
 def call(self,action,**kw):
    return runtime(self.db,self.root,dict(op='runtime',requestId=str(uuid4()),action=action,**kw))
 def entity(self,k='Note',t='note',b='',**kw):
    return self.call('entity.save',entity=dict(kind=k,title=t,body=b,**kw))['entity']
 def tick(self):
    return runtime(self.db,self.root,dict(op='runtime_worker',action='scheduler.tick'),internal=True)
 def test_01_entities_eight_memory_kinds_and_16_subjects(self):
    c=self.call('catalog');self.assertEqual(len(c['memoryKinds']),8);self.assertEqual(len(self.call('entity.list',kind='subject')['items']),16)
    for k in c['memoryKinds']:self.assertEqual(self.entity('Memory',k,meta={'type':k})['meta']['type'],k)
    with self.assertRaises(RuntimeProblem):self.entity('Memory','bad',meta={'type':'guesses'})
 def test_02_receipts_versions_reindex(self):
    q=dict(op='runtime',action='entity.save',entity={'kind':'Source','title':'Анатомия','body':'Челюстная дуга'},requestId='one')
    a=runtime(self.db,self.root,q)['entity'];self.assertEqual(runtime(self.db,self.root,q)['entity']['id'],a['id'])
    with self.assertRaisesRegex(RuntimeProblem,'request_conflict'):runtime(self.db,self.root,dict(q,entity={'kind':'Task','title':'x'}))
    self.assertEqual(self.entity('Source','Анатомия','Челюстная дуга')['id'],a['id'])
    new=self.call('entity.save',entity=dict(a,body='Обновлено'))['entity'];self.assertEqual(new['revision'],2)
    with self.assertRaisesRegex(RuntimeProblem,'conflict'):self.call('entity.save',entity=a)
    self.assertEqual(len(self.call('entity.versions',id=a['id'])['items']),2)
    self.assertEqual(self.call('memory.search',query='Челюстная')['items'],[])
 def test_03_private_excluded_from_all_model_context(self):
    d=self.entity('File','PRIVATE_TITLE','hidden',private=True)
    self.call('context.set',view={'space':'workspace','documentId':d['id'],'page':22,'selection':'PRIVATE EXCERPT'})
    out=runtime(self.db,self.root,{'op':'runtime_agent','action':'context.get'},agent=True)
    self.assertNotIn('PRIVATE',json.dumps(out));self.assertNotIn('PRIVATE',self.db.execute("SELECT v FROM rt_state WHERE k='view'").fetchone()[0]);self.assertEqual(self.call('memory.search',query='hidden')['items'],[])
    with self.assertRaisesRegex(RuntimeProblem,'permission_denied'):runtime(self.db,self.root,{'op':'runtime_agent','action':'proposal.resolve','id':'x'},agent=True)
 def test_04_relations_and_factual_timeline(self):
    p=self.entity('Project','Exam');a=self.entity('Note','note')
    self.call('entity.link',fromId=a['id'],toId=p['id'],kind='partOf')
    self.assertEqual(self.call('entity.related',id=p['id'])['items'][0]['entity']['id'],a['id'])
    e=self.entity('Event','next month',meta={'at':'2040-01-01'})
    events=self.call('events.list')['items'];self.assertTrue(any(x['entityId']==e['id'] and x['topic']=='calendar.event.changed' for x in events));self.assertFalse(any(x['at'].startswith('2040') for x in events))
 def test_05_recording_two_sessions_and_timestamps(self):
    e=self.entity('Event','Anatomy');r=self.call('recording.begin',eventId=e['id'],subjectId='study-1',audioRef='media:a',offline=True)['recording']
    e2=self.entity('Event','Chemistry');self.call('context.set',view={'space':'organizer','eventId':e2['id']})
    self.assertEqual(self.call('entity.get',id=r['id'])['entity']['meta']['eventId'],e['id'])
    self.call('recording.mark',recordingId=r['id'],timeMs=1000,photoRef='media:board')
    self.call('recording.finish',recordingId=r['id'],durationMs=8000)
    seg=self.call('recording.segment',recordingId=r['id'],timeMs=500,endMs=1200,text='Сигмовидный синус',provider='test-fixture',uncertain=True)['entity']
    self.assertEqual(self.call('memory.search',query='Сигмовидный')['items'][0]['location']['timeMs'],500)
    self.call('recording.edit',recordingId=r['id'],id=seg['id'],revision=1,text='Исправленный термин')
    self.assertEqual(self.call('recording.get_transcript',recordingId=r['id'])['items'][0]['revision'],2)
    with self.assertRaises(RuntimeProblem):self.call('recording.segment',recordingId=r['id'],timeMs=8000,endMs=10000,text='x',provider='test')
 def test_06_background_recovery_and_confirm(self):
    r=self.call('run.enqueue',tool='document.create',args={'name':'demo','text':'fixture'})['run']
    self.assertEqual(r['state'],'waiting_approval');self.assertFalse(self.tick()['worked'])
    p=self.call('proposal.list')['items'][0];self.call('proposal.resolve',id=p['id'],decision='accept');self.assertEqual(self.tick()['run']['state'],'completed')
    self.assertFalse(self.tick()['worked']);self.assertTrue(any(x['topic']=='agent.run.completed' for x in self.call('events.list')['items']))
    r2=self.call('run.enqueue',tool='system.health',args={})['run'];self.call('run.control',id=r2['id'],command='pause');self.assertFalse(self.tick()['worked']);self.call('run.control',id=r2['id'],command='resume');self.assertTrue(self.tick()['worked'])
    self.db.execute("UPDATE rt_run SET state='running' WHERE id=?",(r['id'],));self.db.commit();self.tick();self.assertEqual(self.call('run.get',id=r['id'])['run']['error'],'mutation_status_unknown')
    with self.assertRaisesRegex(RuntimeProblem,'invalid_transition'):self.call('run.control',id=r['id'],command='retry')
 def test_07_source_and_plotter_validation(self):
    s=self.entity('Source','Seminar','Definition one\nExplanation two.')
    self.call('run.enqueue',tool='note.extract',args={'sourceId':s['id']});n=self.tick()['run']['result'];self.assertEqual(n['sourceId'],s['id']);self.assertEqual(n['paragraphs'],['Definition one','Explanation two.'])
    self.call('run.enqueue',tool='plotter.prepare_job',args={'pages':[[[[0,0],[3,4]]]]});res=self.tick()['run']['result'];self.assertEqual(res['drawingMm'],5);self.assertFalse(res['sent'])
    self.call('run.enqueue',tool='plotter.prepare_job',args={'pages':[[[[0,-1]]]]});self.assertEqual(self.tick()['run']['error'],'out_of_bounds')
 def test_08_delete_pin_ambiguity_and_restore(self):
    a=self.entity('Person','Alex');b=self.entity('Person','Alex')
    self.assertEqual(self.call('person.resolve',name='Alex')['status'],'ambiguous')
    self.call('entity.merge',id=a['id'],revision=1,into=b['id']);self.assertEqual(self.call('person.resolve',name='Alex')['items'][0]['id'],b['id'])
    self.call('entity.restore',id=a['id'],revision=2)
    self.assertEqual(self.call('entity.pin',id=b['id'],revision=1)['entity']['meta']['pinned'],True)
 def test_09_routes_budget_tools_and_no_provider_call(self):
    self.call('model.configure',routes={'chat':[{'id':'too-big','provider':'runtime','local':True,'tools':True,'vramMiB':10000},{'id':'fast','provider':'runtime','local':True,'tools':True,'ramMiB':1024}]})
    r=self.call('model.select',capability='chat',available=['too-big','fast'],tools=True);self.assertEqual(r['model']['id'],'fast');self.assertFalse(r['invoked'])
    self.assertIsNone(self.call('model.select',capability='chat',available=[])['model'])
    with self.assertRaises(RuntimeProblem):self.call('memory.reindex')
 def test_10_real_ipc_persist_across_processes(self):
    with tempfile.TemporaryDirectory() as tmp:
      env={**os.environ,'ASTRID_DATA_DIR':tmp};cmd=[sys.executable,'-m','core.api.bridge']
      def invoke(q):return json.loads(subprocess.run(cmd,input=json.dumps(q).encode(),capture_output=True,env=env,check=True).stdout)
      first=invoke({'op':'runtime','action':'run.enqueue','tool':'system.health','args':{},'requestId':'persistent'})['value']['run']
      self.assertEqual(invoke({'op':'runtime_worker','action':'scheduler.tick'})['value']['run']['id'],first['id'])
      self.assertEqual(invoke({'op':'runtime','action':'run.get','id':first['id']})['value']['run']['state'],'completed')
      self.assertFalse(invoke({'op':'runtime','action':'scheduler.tick'})['ok'])
 def test_11_moodle_sanitizes_single_origin_no_credentials_returned(self):
    seen=[]
    def mock(url,data,ctype):
        seen.append((url,data));return [{'name':'Course','modules':[{'name':'Lesson','url':'https://study.volgmed.ru/mod/resource/view.php?id=1&token=secret','modname':'resource','id':1},{'id':2,'name':'off','url':'https://evil.invalid','modname':'url'}]}]
    with patch.dict(os.environ,{'ASTRID_MOODLE_TOKEN':'offline-test-secret'}):
        r=moodle({'courseId':12},mock)
    self.assertEqual(r['items'][0]['url'],'https://study.volgmed.ru/mod/resource/view.php?id=1');self.assertIsNone(r['items'][1]['url']);self.assertNotIn('secret',json.dumps(r));self.assertTrue(r['readOnly'])
 def test_12_telegram_approval_pins_person_file_and_delivery_receipt(self):
    blob=b'FAKE-TEST-DOCUMENT';digest=hashlib.sha256(blob).hexdigest()
    from core.application.library import asset
    for act in ('put','finish'):
        asset(self.db,dict(action=act,ref='doc:fixture',digest=digest,size=len(blob),part=0,mime='application/octet-stream',data=base64.b64encode(blob).decode()))
    p=self.entity('Person','Fixture',meta={'telegramChatId':'42'});f=self.entity('File','sample.pdf',meta={'assetRef':'doc:fixture'})
    args=dict(personId=p['id'],fileId=f['id'])
    with patch.dict(os.environ,{'ASTRID_TELEGRAM_BOT_ID':'19','ASTRID_TELEGRAM_BOT_TOKEN':'19:fixture'}):
        run=self.call('run.enqueue',tool='telegram.send',args=args)['run'];self.assertEqual(run['state'],'waiting_approval')
        proposal=self.call('proposal.list')['items'][0];self.assertEqual(proposal['args']['approvedIntent']['digest'],digest)
        self.call('proposal.resolve',id=proposal['id'],decision='accept')
        with patch('core.application.runtime_connectors.transmit',return_value={'ok':True,'result':{'message_id':7,'chat':{'id':42}}}) as wire:
            sent=self.tick()['run'];self.assertEqual(sent['result']['messageId'],7);self.assertIn(blob,wire.call_args.args[1])
            self.assertFalse(self.tick()['worked']);wire.assert_called_once()
        run=self.call('run.enqueue',tool='telegram.send',args=args)['run'];proposal=self.call('proposal.list')['items'][0]
        self.call('entity.save',entity=dict(p,title='Edited'))
        with self.assertRaisesRegex(RuntimeProblem,'approval_stale'):self.call('proposal.resolve',id=proposal['id'],decision='accept')
 def test_13_calendar_source_journey(self):
    self.call('run.enqueue',tool='calendar.create_event',args={'title':'Семинар','start':'2027-01-03T10:00','end':'2027-01-03T11:00','timezone':'Europe/Moscow'})
    p=self.call('proposal.list')['items'][0];self.call('proposal.resolve',id=p['id'],decision='accept');out=self.tick()['run'];self.assertEqual(out['state'],'completed',out)
    eid=out['result']['id'];self.assertEqual(self.call('entity.get',id=eid)['entity']['title'],'Семинар')
    rec=self.call('recording.begin',eventId=eid,subjectId='study-2',audioRef='media:test')['recording'];self.assertEqual(rec['title'],'Семинар')
 def test_14_offline_image_ocr_jump_and_no_remote(self):
    from PIL import Image,ImageDraw,ImageFont
    import io,shutil
    if not shutil.which("tesseract"):self.skipTest('Tesseract not installed')
    from core.application.library import asset
    buf=io.BytesIO();im=Image.new('RGB',(800,130),'white');font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',44) if Path('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf').is_file() else ImageFont.load_default(size=44);ImageDraw.Draw(im).text((20,30),'CELL BIOLOGY',fill='black',font=font);im.save(buf,format='PNG');raw=buf.getvalue()
    for a in ('put','finish'):asset(self.db,dict(action=a,ref='media:board',digest=hashlib.sha256(raw).hexdigest(),part=0,mime='application/octet-stream',size=len(raw),data=base64.b64encode(raw).decode()))
    p=self.entity('Photo','Board',meta={'photoRef':'media:board','timeMs':1000})
    self.call('run.enqueue',tool='photo.ocr',args={'id':p['id'],'lang':'eng'})
    r=self.tick()['run'];self.assertEqual(r['state'],'completed',r);self.assertEqual(r['result']['timeMs'],1000);self.assertIn('CELL BIOLOGY',r['result']['text'].upper())
 def test_15_event_automation_exactly_once_and_disconnect(self):
    self.call('automation.create',title='Новая лекция',trigger='new_recording')
    r=self.call('recording.begin',audioRef='media:a',title='Fixture')['recording'];self.call('recording.finish',recordingId=r['id'],durationMs=4000)
    queued=self.tick();self.assertTrue(queued['scheduledId']);self.assertEqual(self.tick()['run']['state'],'completed');self.assertFalse(self.tick()['worked'])
    d=self.entity('Device','Pin');res=self.call('device.report',id=d['id'],state='disconnected',source='manual');self.assertTrue(res['requiresFallbackNotice'])
 def test_16_forget_removes_content_versions_and_old_receipts(self):
    e=self.entity('Memory','Sensitive','PRIVATE-PAYLOAD',private=True)
    with self.assertRaises(RuntimeProblem):self.call('entity.forget',id=e['id'],revision=1)
    self.call('entity.forget',id=e['id'],confirmId=e['id'],revision=1)
    self.assertFalse(self.db.execute("SELECT id FROM rt_receipt WHERE instr(response,'PRIVATE-PAYLOAD')>0").fetchone())
    self.assertFalse(self.db.execute('SELECT id FROM rt_version WHERE id=?',(e['id'],)).fetchone())
if __name__=='__main__':unittest.main()
