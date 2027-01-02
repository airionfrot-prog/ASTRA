"""Rich Office tool: exact owner approval, private actual binary output."""
import importlib.util,io,tempfile,unittest,zipfile,hashlib,base64
from pathlib import Path
from uuid import uuid4
from core.adapters.storage import profile
from core.application.runtime import handle
from core.application.runtime_entities import native
from core.application.library import asset
@unittest.skipUnless(importlib.util.find_spec('core.application.office_author'),'product Office authoring not installed in core-only checkout')
class AgentOffice(unittest.TestCase):
 def test_approved_real_docx_and_private_asset(self):
    from docx import Document
    with tempfile.TemporaryDirectory() as d,profile(Path(d)) as db:
      folder=Path(d)
      def call(action,agent=False,internal=False,**kw):return handle(db,folder,dict(action=action,requestId=str(uuid4()),**kw),agent=agent,internal=internal)
      source=call('entity.save',entity=dict(kind='Note',title='Verified fixture',body='Exact sourced paragraph.'))['entity']
      c=call('source.extract',sourceIds=[source['id']],query='sourced')['items'][0]['citation']
      spec={'format':'docx','title':'Approved fixture','sections':[{'title':'Source','blocks':[{'type':'paragraph','text':c['quote']},{'type':'fraction','numerator':'1','denominator':'2','label':'Formula'}]}]}
      r=call('run.enqueue',agent=True,tool='office.author',args={'spec':spec,'citations':[c]})['run']
      self.assertEqual(r['state'],'waiting_approval')
      self.assertEqual(db.execute("SELECT COUNT(*) FROM astrid_assets").fetchone()[0],0)
      p=call('proposal.list')['items'][0]
      call('proposal.resolve',id=p['id'],decision='accept')
      call('scheduler.tick',internal=True)
      done=call('run.get',id=r['id'])['run'];self.assertEqual(done['state'],'completed',done)
      out=done['result'];f=native(db,out['artifactId'],True);self.assertTrue(f['private']);self.assertIsNone(native(db,f['id'],False))
      ref=out['artifact']['ref'];raw=b''.join(base64.b64decode(asset(db,dict(action='get',ref=ref,part=i))) for i in range(out['artifact']['parts']))
      self.assertEqual(hashlib.sha256(raw).hexdigest(),out['digest']);self.assertTrue(any('Exact sourced paragraph.' in p.text for p in Document(io.BytesIO(raw)).paragraphs))
      with zipfile.ZipFile(io.BytesIO(raw)) as z:self.assertIn(b'm:oMath',z.read('word/document.xml'))
      restricted=call('run.get',agent=True,id=r['id'])['run']['result'];self.assertTrue(restricted['ownerOnly']);self.assertNotIn('artifact',restricted)
      stale=call('run.enqueue',agent=True,tool='office.author',args={'spec':spec,'citations':[c]})['run']
      p=next(x for x in call('proposal.list')['items'] if x['runId']==stale['id'])
      call('entity.save',entity={**source,'private':True})
      with self.assertRaisesRegex(ValueError,'source_context_changed'):call('proposal.resolve',id=p['id'],decision='accept')
      self.assertEqual(call('run.get',id=stale['id'])['run']['state'],'waiting_approval')
