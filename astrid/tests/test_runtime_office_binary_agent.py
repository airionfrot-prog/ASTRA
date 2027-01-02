"""Actual binary Office agent tools: structured read/edit, owner proposal, CAS and privacy."""
import io,tempfile,unittest,hashlib,base64,json
from pathlib import Path
from uuid import uuid4
from core.adapters.storage import profile
from core.application.runtime import handle
from core.application.runtime_entities import native
from core.application.library import asset

SPEC={
 'docx':{'format':'docx','title':'Word binary fixture','sections':[{'title':'Section','blocks':[{'type':'paragraph','runs':[{'text':'Original run','bold':True}]},{'type':'table','rows':[['Header','Value'],['A','8']]},{'type':'fraction','numerator':'1','denominator':'2','label':'Formula'}]}]},
 'xlsx':{'format':'xlsx','title':'Excel binary fixture','sheets':[{'name':'Data','rows':[['Name','Value'],['A',4],['B',7],['Total',{'formula':'=SUM(B2:B3)'}]],'charts':[{'title':'Original chart','categoryColumn':1,'valueColumns':[2],'endRow':3}]}]},
 'pptx':{'format':'pptx','title':'Slides binary fixture','slides':[{'title':'Original slide','objects':[{'type':'text','text':'Original slide body'},{'type':'table','rows':[['Header','Value'],['A','8']]},{'type':'chart','title':'Chart','categories':['A','B'],'series':[{'name':'Value','values':[4,7]}]}]}]}
}
class BinaryAgentOffice(unittest.TestCase):
 def setUp(self):
    self.tmp=tempfile.TemporaryDirectory();self.folder=Path(self.tmp.name);self.cm=profile(self.folder);self.db=self.cm.__enter__()
 def tearDown(self):
    self.cm.__exit__(None,None,None);self.tmp.cleanup()
 def call(self,action,agent=False,internal=False,**kw):
    return handle(self.db,self.folder,dict(action=action,requestId=str(uuid4()),**kw),agent=agent,internal=internal)
 def enqueue(self,tool,args):
    return self.call('run.enqueue',agent=True,tool=tool,args=args)['run']
 def approve(self,r):
    self.assertEqual(r['state'],'waiting_approval')
    p=next(x for x in self.call('proposal.list')['items'] if x['runId']==r['id'])
    if r['tool']=='office.edit':
      pr=self.call('office.file.previewEdit',proposalId=p['id'])
      self.assertEqual(pr['changes'],len(p['args']['changes']));self.assertTrue(pr['reviewRequired'])
    self.call('proposal.resolve',id=p['id'],decision='accept')
    return p
 def tick(self,r,success=True):
    self.call('scheduler.tick',internal=True)
    out=self.call('run.get',id=r['id'])['run'];self.assertEqual(out['state'],'completed' if success else 'error',out);return out
 def bytes(self,i):
    e=native(self.db,i,True);ref=e['meta']['assetRef'];d=asset(self.db,{'action':'stat','ref':ref})
    raw=b''.join(base64.b64decode(asset(self.db,{'action':'get','ref':ref,'part':n})) for n in range(d['parts']))
    self.assertEqual(hashlib.sha256(raw).hexdigest(),e['meta']['sha256']);return e,raw
 def create(self,fmt):
    r=self.enqueue('office.author',{'spec':SPEC[fmt]});self.approve(r);done=self.tick(r)['result']
    e,raw=self.bytes(done['artifactId']);masked=self.call('run.get',agent=True,id=r['id'])['run']['result'];self.assertEqual(masked['digest'],done['digest']);self.assertNotIn('artifact',masked);self.assertTrue(e['private'])
    return e,raw,dict(id=e['id'],revision=e['revision'],digest=e['meta']['sha256'])
 def test_author_schema_matches_backend_contract(self):
    from core.application.runtime import route_catalog
    from core.application.office_author import FONTS,PALETTES,spec_info
    from core.application.runtime_evidence import MAX_CITATIONS
    schema=next(i['inputSchema'] for i in route_catalog(self.db)['items'] if i['name']=='office.author')
    fields=schema['properties']['spec']['properties']
    self.assertEqual(set(fields['font']['enum']),FONTS)
    self.assertEqual(set(fields['palette']['enum']),set(PALETTES))
    default=spec_info(SPEC['docx']);self.assertEqual(default[3],fields['font']['default']);self.assertEqual(default[4],PALETTES[fields['palette']['default']])
    for font in fields['font']['enum']:
      self.assertEqual(spec_info({**SPEC['docx'],'font':font})[3],font)
    for palette in fields['palette']['enum']:
      self.assertEqual(spec_info({**SPEC['docx'],'palette':palette})[4],PALETTES[palette])
    with self.assertRaisesRegex(ValueError,'office_choice_invalid'):spec_info({**SPEC['docx'],'palette':'monochrome'})
    self.assertNotIn('citations',schema['required']);self.assertEqual(schema['properties']['citations']['minItems'],1);self.assertEqual(schema['properties']['citations']['maxItems'],MAX_CITATIONS)
    edit=next(i['inputSchema'] for i in route_catalog(self.db)['items'] if i['name']=='office.edit')['properties']['changes']
    self.assertEqual(edit['items']['required'],['type']);self.assertIn('pptx.run.set',edit['items']['properties']['type']['enum']);self.assertEqual((edit['minItems'],edit['maxItems']),(1,32))
    r=self.enqueue('office.author',{'spec':SPEC['docx'],'citations':[]})
    with self.assertRaisesRegex(ValueError,'invalid_citations'):self.approve(r)
 def test_three_formats_real_and_scoped(self):
    from docx import Document
    from pptx import Presentation
    from openpyxl import load_workbook
    for fmt in SPEC:
      with self.subTest(format=fmt):
        e,original,q=self.create(fmt)
        # no content read until exact reviewed share; owner local inspection allowed
        read=self.enqueue('office.inspect',q);self.tick(read,False)
        self.assertNotIn('items',self.call('run.get',agent=True,id=read['id'])['run'].get('result') or {})
        owner=self.call('office.file.inspect',**q)
        with self.assertRaisesRegex(ValueError,'permission_denied'):self.call('office.file.inspect',agent=True,**q)
        with self.assertRaisesRegex(ValueError,'permission_denied'):self.call('office.file.share',agent=True,**q,enabled=True,declaredNonprivate=True,confirm='share-reviewed-nonprivate-office-version')
        self.call('office.file.share',**q,enabled=True,declaredNonprivate=True,confirm='share-reviewed-nonprivate-office-version')
        read=self.enqueue('office.inspect',q);self.tick(read)
        report=self.call('run.get',id=read['id'],agent=True)['run']['result'];self.assertTrue(report['verified']);self.assertEqual(report['digest'],q['digest']);self.assertEqual(report['items'],owner['items'])
        self.call('office.file.share',**q,enabled=False,confirm='revoke-exact-office-read')
        self.assertNotIn('items',self.call('run.get',id=read['id'],agent=True)['run']['result'])
        if fmt=='docx':
          r=next(i for i in report['items'] if i['type']=='paragraph' and i['text']=='Original run')
          changes=[dict(type='docx.run.set',paragraph=r['index'],run=0,expected='Original run',text='Edited genuine Word run'),dict(type='docx.table.cell.set',table=0,row=1,column=1,expected='8',text='10'),dict(type='docx.paragraph.add',style='Heading 2',text='New heading')]
        elif fmt=='xlsx':
          changes=[dict(type='xlsx.cell.set',sheet='Data',cell='B2',expected=4,value=8),dict(type='xlsx.cell.set',sheet='Data',cell='B4',expected='=SUM(B2:B3)',formula='=AVERAGE(B2:B3)'),dict(type='xlsx.chart.add',sheet='Data',title='Additional chart',kind='line',categoryColumn=1,valueColumns=[2],endRow=3,anchor='F15')]
        else:
          r=next(i for i in report['items'] if i['type']=='shape_paragraph' and i['text']=='Original slide body')
          changes=[dict(type='pptx.run.set',slide=r['slide'],shape=r['shape'],paragraph=r['paragraph'],run=0,expected='Original slide body',text='Edited genuine slide'),dict(type='pptx.slide.add',title='Added slide',text='New text',rows=[['Name','Value'],['A','9']])]
        r=self.enqueue('office.edit',{**q,'changes':changes});self.assertEqual(self.bytes(e['id'])[1],original)
        self.approve(r);done=self.tick(r)['result'];edited,new=self.bytes(e['id']);self.assertEqual(edited['revision'],e['revision']+1);self.assertNotEqual(original,new);self.assertEqual(done['appliedChanges'],len(changes))
        masked=self.call('run.get',agent=True,id=r['id'])['run']['result'];self.assertNotIn('artifact',masked);self.assertEqual(masked['digest'],done['digest'])
        history=self.call('entity.versions',id=e['id'])['items'];self.assertTrue(any(x.get('meta',{}).get('sha256')==q['digest'] or x.get('entity',{}).get('meta',{}).get('sha256')==q['digest'] for x in history),history)
        if fmt=='docx':
          d=Document(io.BytesIO(new));p=next(x for x in d.paragraphs if x.text=='Edited genuine Word run');self.assertTrue(p.runs[0].bold);self.assertEqual(d.tables[0].cell(1,1).text,'10')
          self.assertTrue(any(x.text=='New heading' for x in d.paragraphs))
        elif fmt=='xlsx':
          d=load_workbook(io.BytesIO(new));s=d['Data'];self.assertEqual(s['B2'].value,8);self.assertEqual(s['B4'].value,'=AVERAGE(B2:B3)');self.assertEqual(len(s._charts),2)
        else:
          p=Presentation(io.BytesIO(new));self.assertEqual(len(p.slides),2);self.assertTrue(any(x.has_text_frame and x.text=='Edited genuine slide' for x in p.slides[0].shapes));self.assertTrue(any(x.has_chart for x in p.slides[0].shapes));self.assertTrue(any(x.has_table for x in p.slides[1].shapes))
        current=dict(id=edited['id'],revision=edited['revision'],digest=edited['meta']['sha256'])
        denied=self.enqueue('office.inspect',current);self.tick(denied,False) # new private revision requires new share
        stale=self.enqueue('office.edit',{**q,'changes':changes})
        with self.assertRaisesRegex(ValueError,'office_revision_conflict'):self.approve(stale)
        self.assertEqual(self.bytes(e['id'])[1],new)
 def test_approval_stale_and_private_ancestry(self):
    e,original,q=self.create('docx')
    r=self.enqueue('office.edit',{**q,'changes':[dict(type='docx.paragraph.add',style='Normal',text='Should not overwrite')]});self.approve(r)
    saved=self.call('entity.save',entity={**e,'title':e['title']})['entity'];self.assertGreater(saved['revision'],q['revision'])
    failed=self.tick(r,False);self.assertEqual(failed['error'],'office_revision_conflict');self.assertEqual(self.bytes(e['id'])[1],original)
    secret=self.call('entity.save',entity=dict(kind='Note',title='Private source',body='secret',private=True))['entity']
    d=self.call('entity.save',entity={**saved,'meta':{**saved['meta'],'sourceId':secret['id']}})['entity'];a=dict(id=d['id'],revision=d['revision'],digest=d['meta']['sha256'])
    with self.assertRaisesRegex(ValueError,'office_private_ancestry'):self.call('office.file.share',**a,enabled=True,declaredNonprivate=True,confirm='share-reviewed-nonprivate-office-version')
    read=self.enqueue('office.inspect',a);self.tick(read,False)
if __name__=='__main__':unittest.main()
