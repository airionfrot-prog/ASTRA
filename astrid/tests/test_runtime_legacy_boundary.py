import os,tempfile,unittest,json
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch
from core.adapters.storage import profile
from core.application.runtime_entities import save
from core.application.runtime import handle
from core.application.universe import sync
from core.api.bridge import main as bridge_call
def rpc(**q):return bridge_call(json.dumps(q).encode('utf-8'))['value']
class Boundary(unittest.TestCase):
 def test_legacy_tools_and_brief_respect_privacy_and_limits(self):
  with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'ASTRID_DATA_DIR':d}):
   with profile(Path(d)) as db:
    sync(db,{'memory':dict(rev=0,data=[{'id':'public','text':'public context #контекст'},{'id':'private','text':'PRIVATE-CUE #контекст','private':True},{'id':'excluded','text':'EXCLUDED-CUE #контекст','excluded':True}]),
             'organizer':dict(rev=0,data=[{'id':'private-task','text':'PRIVATE-TASK','kind':2,'private':True,'date':'2027-01-03'}])})
   listing=rpc(op='agent',action='list',space='all')
   self.assertIn('public',str(listing));self.assertNotIn('private',str(listing));self.assertNotIn('excluded',str(listing))
   with self.assertRaisesRegex(ValueError,'not_found'):rpc(op='agent',action='read',space='memory',id='private')
   b=bridge_call(b'{"op":"brief"}')['brief'];self.assertNotIn('PRIVATE',str(b));self.assertNotIn('EXCLUDED',str(b))
   rpc(op='runtime',action='permissions.set',requestId=str(uuid4()),scope='tool',name='memory.search',deny=True)
   with self.assertRaisesRegex(ValueError,'permission_denied'):rpc(op='agent',action='search',query='public',space='all')
   rpc(op='runtime',action='permissions.set',requestId=str(uuid4()),scope='class',name='local',deny=True)
   with self.assertRaisesRegex(ValueError,'permission_denied'):rpc(op='agent',action='office_create',format='docs',name='x',text='x')
   self.assertEqual(rpc(op='runtime',action='entity.save',requestId=str(uuid4()),entity={'kind':'Note','title':'owner'})['entity']['title'],'owner')
 def test_run_reads_evidence_then_rechecks_revision(self):
  with tempfile.TemporaryDirectory() as d,profile(Path(d)) as db:
   f=Path(d)
   def rpc(action,agent=False,internal=False,**kw):return handle(db,f,dict(action=action,requestId=str(uuid4()),**kw),agent=agent,internal=internal)
   x=save(db,dict(kind='Note',title='Заметка',body='Начальный источник.'));db.commit()
   rid=rpc('run.enqueue',agent=True,tool='note.extract',args={'sourceId':x['id']})['run']['id']
   self.assertEqual(rpc('scheduler.tick',internal=True)['run']['state'],'completed')
   result=rpc('run.get',agent=True,id=rid)['run']['result'];self.assertEqual(result['paragraphs'],['Начальный источник.'])
   x['private']=True;save(db,x);db.commit()
   result=rpc('run.get',agent=True,id=rid)['run']['result'];self.assertNotIn('Начальный',str(result));self.assertTrue(result['contentUnavailable'])
