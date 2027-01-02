import base64,hashlib,io,tempfile,unittest
from pathlib import Path
from uuid import uuid4
from core.adapters.storage import profile
from core.application.runtime import handle
from core.application.runtime_entities import save
from core.application.library import asset
class Evidence(unittest.TestCase):
 def setUp(self):
    self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.folder=Path(self.tmp.name)
    self.ctx=profile(self.folder);self.db=self.ctx.__enter__();self.addCleanup(self.ctx.__exit__,None,None,None)
 def call(self,a,agent=False,internal=False,**kw):
    return handle(self.db,self.folder,dict(action=a,requestId=str(uuid4()),**kw),agent=agent,internal=internal)
 def create(self,**kw):return self.call('entity.save',entity=kw)['entity']
 def test_real_pdf_source_page_revision_privacy(self):
    from reportlab.pdfgen.canvas import Canvas
    b=io.BytesIO();c=Canvas(b);c.drawString(40,700,'UNRELATED FIRST PAGE');c.showPage();c.drawString(40,700,'Exact documented anatomy criterion for second page.');c.showPage();c.save()
    raw=b.getvalue();h=hashlib.sha256(raw).hexdigest();ref='doc:fixture:'+h
    asset(self.db,dict(action='put',ref=ref,size=len(raw),digest=h,mime='application/pdf',part=0,data=base64.b64encode(raw).decode()))
    asset(self.db,dict(action='finish',ref=ref,digest=h))
    doc=self.create(kind='File',title='Exact local PDF fixture',meta={'assetRef':ref})
    q={'sourceIds':[doc['id']],'query':'anatomy','page':2}
    result=self.call('source.extract',**q)
    self.assertEqual(len(result['items']),1);cite=result['items'][0]['citation']
    self.assertEqual(cite['location'],{'kind':'page','page':2});self.assertEqual(cite['quote'],'Exact documented anatomy criterion for second page.')
    self.assertTrue(self.call('source.verify',citations=[cite])['allVerified'])
    draft=self.call('source.compose',title='Study evidence',citations=[cite]);self.assertTrue(draft['ready']);self.assertFalse(draft['interpretationVerified'])
    self.assertEqual(draft['sections'][0]['quote'],cite['quote'])
    tampered={**cite,'quote':'Unrelated invented answer'}
    self.assertFalse(self.call('source.verify',citations=[tampered])['allVerified'])
    job=self.call('run.enqueue',agent=True,tool='source.extract',args=q)['run']
    self.call('scheduler.tick',internal=True)
    got=self.call('run.get',agent=True,id=job['id'])['run'];self.assertEqual(got['state'],'completed');self.assertEqual(len(got['result']['items']),1)
    alias=self.create(kind='File',title='Second visible reference to same original',meta={'assetRef':ref})
    a=self.call('source.extract',sourceIds=[alias['id']],query='anatomy',page=2)['items'][0]['citation']
    doc=self.call('entity.save',entity={**doc,'private':True})['entity']
    self.assertFalse(self.call('source.verify',citations=[cite])['allVerified']);self.assertEqual(self.call('source.extract',**q)['items'],[])
    self.assertTrue(self.call('run.get',agent=True,id=job['id'])['run']['result']['contentUnavailable'])
    self.assertFalse(self.call('source.verify',citations=[a])['allVerified'])
    self.assertEqual(self.call('source.extract',sourceIds=[alias['id']],query='anatomy',page=2)['items'],[])
    self.assertTrue(self.call('entity.forget',id=doc['id'],revision=doc['revision'],confirmId=doc['id'])['forgotten'])
    self.assertFalse(self.call('source.verify',citations=[a])['allVerified'])
    self.assertEqual(self.call('source.extract',sourceIds=[alias['id']],query='anatomy',page=2)['items'],[])
 def test_cyrillic_timing_and_owner_standard(self):
    rec=self.create(kind='TranscriptSegment',title='Сегмент',body='Слова  преподавателя: точная   фраза.',meta={'timeMs':1000,'endMs':3200})
    rubric=self.create(kind='Question',title='Учебный эталон',meta={'answer':'Проверяемое определение'})
    c=self.call('source.extract',sourceIds=[rec['id']],query='ТОЧНАЯ')['items'][0]['citation']
    self.assertEqual(c['location'],{'kind':'time','timeMs':1000,'endMs':3200});self.assertEqual(c['quote'],'Слова преподавателя: точная фраза.')
    e=self.call('source.extract',sourceIds=[rubric['id']],query='определение')['items'][0]['citation']
    self.assertEqual(e['location'],{'kind':'field','field':'answer'})
    self.assertTrue(self.call('source.verify',citations=[c,e])['allVerified'])
    r=self.call('run.enqueue',agent=True,tool='source.verify',args={'citations':[c,e]})['run'];self.call('scheduler.tick',internal=True)
    self.assertTrue(self.call('run.get',agent=True,id=r['id'])['run']['result']['allVerified'])
    self.call('entity.save',entity={**rubric,'meta':{'answer':'Изменённый эталон'}})
    self.assertFalse(self.call('source.verify',citations=[c,e])['allVerified'])
    self.assertFalse(self.call('run.get',agent=True,id=r['id'])['run']['result']['allVerified'])
