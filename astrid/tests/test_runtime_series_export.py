import tempfile,unittest,sqlite3,base64,hashlib
from uuid import uuid4
from pathlib import Path
from core.adapters.storage import profile
from core.application.runtime import handle
from core.application.runtime_entities import RuntimeProblem
class SeriesExport(unittest.TestCase):
 def test_durable_occurrence_binding(self):
  with tempfile.TemporaryDirectory() as d,profile(Path(d)) as db:
   def rpc(action,**q):return handle(db,Path(d),dict(action=action,requestId=str(uuid4()),**q))
   s=rpc('entity.save',entity=dict(kind='Task',title='Practice',meta={'status':'template','seriesRule':{'anchor':'2027-01-03','freq':'weekly','interval':1}}))['entity']
   dates=['2027-01-03','2027-01-10'];a=rpc('task.series.materialize',seriesId=s['id'],dates=dates);self.assertEqual(a['created'],2)
   first=a['items'][0];first['meta']['status']='done';rpc('entity.save',entity=first)
   b=rpc('task.series.materialize',seriesId=s['id'],dates=dates);self.assertEqual(b['reused'],2);self.assertEqual(b['items'][0]['meta']['status'],'done')
   with self.assertRaises(RuntimeProblem):rpc('task.series.materialize',seriesId=s['id'],dates=['2027-01-04'])
   rpc('entity.delete',id=b['items'][1]['id'],revision=b['items'][1]['revision'])
   c=rpc('task.series.materialize',seriesId=s['id'],dates=dates);self.assertEqual(c['suppressed'],1);self.assertEqual(c['created'],0)
 def test_export_requires_owner_and_preserves_binary_profile(self):
  with tempfile.TemporaryDirectory() as d,profile(Path(d)) as db:
   f=Path(d)
   def rpc(action,agent=False,**q):return handle(db,f,dict(action=action,**q),agent=agent)
   x=rpc('entity.save',requestId=str(uuid4()),entity=dict(kind='Note',title='private authentic',private=True))['entity']
   rid=str(uuid4());args=dict(requestId=rid,includePrivate=True,confirm='export-profile-with-private')
   with self.assertRaises(RuntimeProblem):rpc('profile.export.begin',agent=True,**args)
   with self.assertRaises(RuntimeProblem):rpc('profile.export.begin',requestId=rid)
   descriptor=rpc('profile.export.begin',**args);self.assertEqual(descriptor,rpc('profile.export.begin',**args));self.assertTrue(descriptor['includesPrivate'])
   raw=b''.join(base64.b64decode(rpc('profile.export.get',exportId=rid,part=n)['data']) for n in range(descriptor['parts']))
   self.assertEqual(descriptor['sha256'],hashlib.sha256(raw).hexdigest())
   with self.assertRaises(RuntimeProblem):rpc('profile.export.get',agent=True,exportId=rid,part=0)
   restored=f/'test-restored.sqlite';restored.write_bytes(raw)
   with sqlite3.connect(restored) as c:
    self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0],'ok')
    self.assertEqual(c.execute('SELECT title,private FROM rt_entity WHERE id=?',(x['id'],)).fetchone(),('private authentic',1))
   rpc('profile.export.drop',exportId=rid,confirmId=rid)
   with self.assertRaises(RuntimeProblem):rpc('profile.export.stat',exportId=rid)
