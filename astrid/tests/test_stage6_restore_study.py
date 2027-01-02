import base64,hashlib,io,json,sqlite3,tempfile,unittest
from pathlib import Path
from uuid import uuid4
from datetime import datetime,timezone
from core.adapters.storage import profile
from core.api.desktop import dispatch
from core.application.runtime_entities import save,RuntimeProblem, native
from core.application.runtime import handle,tick
from core.application.runtime_study_series import evaluate
from core.application.runtime_export import CHUNK
from core.application.runtime_suggestions import evaluate as notifications
from core.application.library import asset,PART
from PIL import Image

class Stage6(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.folder=self.root/'owner'
 def tearDown(self):self.tmp.cleanup()
 def rt(self,db,action,**kw):return handle(db,self.folder,dict(action=action,requestId=str(uuid4()),**kw))
 def restore(self,db,action,**kw):return dispatch(db,self.folder,dict(op='restore',action=action,**kw))
 def upload(self,db,raw,target,sha=None):
  ticket=self.restore(db,'begin',target=str(target),size=len(raw),sha256=sha or hashlib.sha256(raw).hexdigest(),confirm='inspect-private-profile',requestId=str(uuid4()));i=ticket['restoreId']
  for n,o in enumerate(range(0,len(raw),ticket['chunkSize'])):self.restore(db,'put',restoreId=i,part=n,data=base64.b64encode(raw[o:o+ticket['chunkSize']]).decode())
  return i
 def test_restore_side_by_side_assets_and_quarantine(self):
  with profile(self.folder) as db:
   with db:
    note=save(db,dict(kind='Note',title='Private fixture',private=True,body='owner private material'))
    auto=save(db,dict(kind='Automation',title='fixture',meta={'enabled':True,'trigger':'daily_review','hour':19,'timezone':'Europe/Moscow'}))
    image=io.BytesIO();Image.new('RGB',(6,6),'blue').save(image,format='PNG');raw=image.getvalue();h=hashlib.sha256(raw).hexdigest();ref='media:fixture'
    asset(db,dict(action='put',ref=ref,digest=h,size=len(raw),mime='image/png',part=0,data=base64.b64encode(raw).decode()));asset(db,dict(action='finish',ref=ref,digest=h))
   db.commit();e=self.rt(db,'profile.export.begin',includePrivate=True,confirm='export-profile-with-private');chunks=[]
   for n in range(e['parts']):chunks.append(base64.b64decode(self.rt(db,'profile.export.get',exportId=e['exportId'],part=n)['data']))
   raw=b''.join(chunks);target=self.root/'restored';i=self.upload(db,raw,target);plan=self.restore(db,'plan',restoreId=i)
   self.assertEqual(plan['sourceSha256'],e['sha256']);self.assertEqual(plan['counts']['verifiedAssets'],1);self.assertFalse(target.exists())
   with self.assertRaises(RuntimeProblem):self.restore(db,'commit',restoreId=i,planId='wrong',confirm='restore-to-new-profile')
   out=self.restore(db,'commit',restoreId=i,planId=plan['planId'],confirm='restore-to-new-profile');self.assertTrue(target.is_dir());self.assertNotEqual(out['restoredSha256'],e['sha256']);self.assertEqual(self.restore(db,'commit',restoreId=i,planId=plan['planId'],confirm='restore-to-new-profile'),out)
   with sqlite3.connect(target/'calendar.sqlite') as restored:
    self.assertEqual(native(restored,note['id'],True)['body'],'owner private material');self.assertFalse(native(restored,auto['id'],True)['meta']['enabled']);self.assertEqual(asset(restored,dict(action='stat',ref=ref))['digest'],h)
   out2=self.restore(db,'rollback',restoreId=i,rollbackId=out['rollbackId'],confirm='quarantine-unchanged-restore');self.assertFalse(target.exists());self.assertTrue(Path(out2['target']).is_dir());self.assertTrue(native(db,auto['id'],True)['meta']['enabled'])
   with self.assertRaises(RuntimeProblem):self.restore(db,'begin',target=str(self.folder),size=200,sha256='0'*64,requestId=str(uuid4()),confirm='inspect-private-profile')
   i=self.upload(db,raw,self.root/'wrong','0'*64)
   with self.assertRaisesRegex(RuntimeProblem,'restore_digest_mismatch'):self.restore(db,'plan',restoreId=i)
   self.assertFalse((self.root/'wrong').exists())
 def test_materializer_moves_skips_idempotence_and_revision(self):
  with profile(self.folder) as db:
   with db:t=save(db,dict(kind='Task',title='Anatomy review',meta={'status':'template','seriesRule':{'rrule':'FREQ=DAILY;COUNT=4','dtstart':'2027-01-02T09:00:00','timezone':'Europe/Moscow'}}))
   cfg=self.rt(db,'study.series.configure',seriesId=t['id'],revision=t['revision'],enabled=True,horizonDays=7,confirm='enable-local-materializer',overrides=[{'occurrenceKey':'2027-01-03T06:00:00+00:00','action':'skip'},{'occurrenceKey':'2027-01-04T06:00:00+00:00','action':'move','date':'2027-01-05','localStart':'2027-01-05T11:00:00'}]);self.assertTrue(cfg['config']['enabled'])
   instant=datetime(2027,1,2,7,tzinfo=timezone.utc)
   with db:out=evaluate(db,instant)
   self.assertEqual(out['created'],3)
   with db:self.assertIsNone(evaluate(db,instant))
   items=self.rt(db,'entity.list',kind='Task')['items'];moved=[x for x in items if x['meta'].get('seriesOccurrence')=='2027-01-04T06:00:00+00:00'][0];self.assertEqual(moved['meta']['due'],'2027-01-05T08:00:00+00:00');self.assertEqual(len([x for x in items if x['meta'].get('seriesId')==t['id']]),3)
   with db:save(db,{**t,'title':'changed'})
   with db:self.assertTrue(evaluate(db,instant)['review']);notifications(db)
   self.assertFalse(self.rt(db,'study.series.list')['items'][0]['enabled']);self.assertEqual(self.rt(db,'notifications.list')['items'][0]['kind'],'series_review')
 def test_lecture_source_review_and_staleness(self):
  with profile(self.folder) as db:
   rec=self.rt(db,'recording.begin',title='Fixture lecture',audioRef='fixture')['recording'];sid=rec['id']
   d=self.rt(db,'recording.segment',recordingId=sid,timeMs=2000,endMs=4500,provider='fixture',text='Домашнее задание: подготовить доклад. Термин называется условным. Важно запомнить эту формулировку.')['entity']
   self.rt(db,'recording.finish',recordingId=sid,durationMs=4500)
   with db:notifications(db)
   rows=self.rt(db,'notifications.list')['items'];self.assertEqual(rows[0]['kind'],'lecture_review')
   self.assertTrue(self.rt(db,'notifications.read',id=rows[0]['id'])['item']['read'])
   suggestions=self.rt(db,'recording.suggestions.preview',recordingId=sid)['items'];self.assertEqual({x['kind'] for x in suggestions},{'Task','Term','Note'});task=next(x for x in suggestions if x['kind']=='Task');term=next(x for x in suggestions if x['kind']=='Term')
   x=self.rt(db,'recording.suggestions.accept',recordingId=sid,id=task['id'],confirm='save-reviewed-suggestion')['entity'];self.assertNotIn('due',x['meta']);self.assertEqual(x['meta']['citation']['location']['timeMs'],2000)
   with db:save(db,{**d,'body':'changed after review'})
   with self.assertRaisesRegex(RuntimeProblem,'stale_suggestion'):self.rt(db,'recording.suggestions.accept',recordingId=sid,id=term['id'],confirm='save-reviewed-suggestion')
   with self.assertRaises(RuntimeProblem):handle(db,self.folder,{'action':'recording.suggestions.preview','recordingId':sid},agent=True)

 def test_restore_rejects_modified_schema_assets_and_rollback_changed_target(self):
  with profile(self.folder) as db:
   image=io.BytesIO();Image.new('RGB',(5,5),'red').save(image,format='PNG');b=image.getvalue();h=hashlib.sha256(b).hexdigest();ref='media:fixture-corruption'
   with db:
    asset(db,dict(action='put',ref=ref,digest=h,size=len(b),mime='image/png',part=0,data=base64.b64encode(b).decode()));asset(db,dict(action='finish',ref=ref,digest=h))
   db.commit();e=self.rt(db,'profile.export.begin',includePrivate=True,confirm='export-profile-with-private');raw=b''.join(base64.b64decode(self.rt(db,'profile.export.get',exportId=e['exportId'],part=n)['data']) for n in range(e['parts']))
   for name,sql,error in [('extra-table','CREATE TABLE unexpected_data(id INTEGER)','incompatible_restore_schema'),('wrong-asset',"UPDATE astrid_asset_parts SET bytes=zeroblob(length(bytes)) WHERE ref='media:fixture-corruption'",'asset_integrity_failed')]:
    p=self.root/(name+'.sqlite');p.write_bytes(raw)
    with sqlite3.connect(p) as tampered:tampered.execute(sql)
    target=self.root/name;i=self.upload(db,p.read_bytes(),target)
    with self.assertRaisesRegex(RuntimeProblem,error):self.restore(db,'plan',restoreId=i)
    self.assertFalse(target.exists())
   target=self.root/'safe-target';i=self.upload(db,raw,target);plan=self.restore(db,'plan',restoreId=i);out=self.restore(db,'commit',restoreId=i,planId=plan['planId'],confirm='restore-to-new-profile');(target/'owner-change.txt').write_text('synthetic file after restore')
   with self.assertRaisesRegex(RuntimeProblem,'restored_profile_changed_no_rollback'):self.restore(db,'rollback',restoreId=i,rollbackId=out['rollbackId'],confirm='quarantine-unchanged-restore')
   self.assertTrue((target/'owner-change.txt').is_file());self.assertTrue((target/'calendar.sqlite').is_file())
 def test_late_lecture_and_forgotten_image_alias(self):
  with profile(self.folder) as db:
   r=self.rt(db,'recording.begin',title='Late speech fixture',audioRef='fixture')['recording'];i=r['id'];self.rt(db,'recording.finish',recordingId=i,durationMs=3000)
   with db:notifications(db)
   self.assertEqual(self.rt(db,'notifications.list')['items'],[])
   self.rt(db,'recording.segment',recordingId=i,timeMs=0,endMs=2000,provider='fixture',text='Важно запомнить эту формулировку.')
   with db:notifications(db)
   self.assertEqual(len(self.rt(db,'notifications.list')['items']),1)
   self.rt(db,'recording.segment',recordingId=i,timeMs=2000,endMs=3000,provider='fixture',text='Другой термин.')
   with db:notifications(db)
   self.assertEqual(len(self.rt(db,'notifications.list')['items']),1)
   image=io.BytesIO();Image.new('RGB',(6,6),'blue').save(image,format='PNG');b=image.getvalue();h=hashlib.sha256(b).hexdigest();ref='media:forgotten-vision'
   with db:
    asset(db,dict(action='put',ref=ref,digest=h,size=len(b),mime='image/png',part=0,data=base64.b64encode(b).decode()));asset(db,dict(action='finish',ref=ref,digest=h))
    public=save(db,dict(kind='Photo',title='Public alias',meta={'photoRef':ref}));hidden=save(db,dict(kind='Photo',title='Private alias',meta={'photoRef':ref},private=True))
   with self.assertRaises(RuntimeProblem):self.rt(db,'vision.image.preview',sourceIds=[public['id']])
   self.rt(db,'entity.forget',id=hidden['id'],revision=hidden['revision'],confirmId=hidden['id'])
   with self.assertRaises(RuntimeProblem):self.rt(db,'vision.image.preview',sourceIds=[public['id']])
 def test_concurrent_owner_manual_and_worker_auto_occurrence(self):
  import threading
  with profile(self.folder) as db:
   with db:t=save(db,dict(kind='Task',title='One study task',meta={'status':'template','seriesRule':{'rrule':'FREQ=DAILY;COUNT=1','dtstart':'2027-01-02T09:00:00','timezone':'Europe/Moscow'}}))
   self.rt(db,'study.series.configure',seriesId=t['id'],revision=t['revision'],enabled=True,horizonDays=3,confirm='enable-local-materializer')
  barrier=threading.Barrier(2);errors=[]
  def actor(worker):
   try:
    with sqlite3.connect(self.folder/'calendar.sqlite',timeout=5) as db:
     db.execute('PRAGMA foreign_keys=ON');barrier.wait(timeout=5)
     if worker:evaluate(db,datetime(2027,1,2,7,tzinfo=timezone.utc))
     else:self.rt(db,'task.series.materialize',seriesId=t['id'],occurrences=['2027-01-02T06:00:00+00:00'])
   except Exception as exc:errors.append(str(exc))
  a=threading.Thread(target=actor,args=(True,));b=threading.Thread(target=actor,args=(False,));a.start();b.start();a.join(8);b.join(8);self.assertFalse(a.is_alive() or b.is_alive());self.assertEqual(errors,[])
  with profile(self.folder) as db:self.assertEqual(db.execute("SELECT count(*) FROM rt_entity WHERE kind='Task' AND json_extract(meta,'$.seriesId')=?",(t['id'],)).fetchone()[0],1)
