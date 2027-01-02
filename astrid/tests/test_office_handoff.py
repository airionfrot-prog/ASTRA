"""Owner-only Office byte transfer. Actual engine fixture opt-in, no account/GUI."""
import base64, hashlib, io, json, os, subprocess, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from core.adapters.storage import profile
from core.application.office_handoff import CHUNK,handle,package,configured
from core.application.runtime_entities import RuntimeProblem

def encoded(data):return base64.b64encode(data).decode('ascii')
def hash_(data):return hashlib.sha256(data).hexdigest()
def uid():return str(uuid4())
def bytes_of(obj):b=io.BytesIO();obj.save(b);return b.getvalue()

def fixtures():
    from docx import Document
    from docx.shared import Pt
    from pptx import Presentation
    from pptx.util import Inches
    from pptx.chart.data import ChartData
    from pptx.enum.chart import XL_CHART_TYPE
    from openpyxl import Workbook
    from openpyxl.chart import BarChart,Reference
    from openpyxl.styles import Font
    d=Document();r=d.add_paragraph().add_run('ORIGINAL TEXT');r.bold=True;r.font.size=Pt(16)
    d.sections[0].header.paragraphs[0].text='Stable header';d.add_table(1,2).cell(0,0).text='Stable table'
    p=Presentation();s=p.slides.add_slide(p.slide_layouts[6]);t=s.shapes.add_textbox(Inches(1),Inches(1),Inches(5),Inches(1));t.text='ORIGINAL TEXT'
    table=s.shapes.add_table(2,2,Inches(1),Inches(2),Inches(6),Inches(1)).table;table.cell(0,0).text='Stable table'
    chart=ChartData();chart.categories=['A','B'];chart.add_series('Stable series',(4,7));s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED,Inches(1),Inches(4),Inches(6),Inches(2),chart)
    w=Workbook();a=w.active;a.title='QA';a['A1']='ORIGINAL TEXT';a['B1']=4;a['B2']=7;a['B3']='=SUM(B1:B2)';a['B1'].font=Font(bold=True);c=BarChart();c.add_data(Reference(a,min_col=2,min_row=1,max_row=2));a.add_chart(c,'D1')
    return {'docx':bytes_of(d),'pptx':bytes_of(p),'xlsx':bytes_of(w)}

def verify(kind,data,edited=False):
    text='GENOFFICE EDIT' if edited else 'ORIGINAL TEXT'
    if kind=='docx':
        from docx import Document
        d=Document(io.BytesIO(data));assert d.paragraphs[0].text==text
        assert d.paragraphs[0].runs[0].bold and d.sections[0].header.paragraphs[0].text=='Stable header'
        assert d.tables[0].cell(0,0).text=='Stable table'
        if edited:assert d.paragraphs[0].runs[0].font.size.pt==18 and str(d.paragraphs[0].runs[0].font.color.rgb)=='2B6CB0'
    if kind=='pptx':
        from pptx import Presentation
        s=Presentation(io.BytesIO(data)).slides[0];assert s.shapes[0].text==text
        assert s.shapes[1].table.cell(0,0).text=='Stable table'
        assert list(s.shapes[2].chart.series[0].values)==[4,7]
        if edited:assert s.shapes[0].text_frame.paragraphs[0].runs[0].font.bold and s.shapes[0].text_frame.paragraphs[0].runs[0].font.size.pt==24 and s.shapes[3].text=='New shape'
    if kind=='xlsx':
        from openpyxl import load_workbook
        a=load_workbook(io.BytesIO(data)).active;assert a['A1'].value==text and a['B1'].font.bold
        assert len(a._charts)==1 and a['B3'].value=='=SUM(B1:B2)'
        if edited:assert a['B4'].value=='=B3*2' and a['A1'].font.bold and a['A1'].fill.fgColor.rgb[-6:]=='DDEEFF'

def native_cli_edit(cli,kind,p):
    if kind=='docx':args=['docs','apply'];ops=[{'op':'findReplace','find':'ORIGINAL TEXT','replace':'GENOFFICE EDIT'},{'op':'setMatchedFont','text':'GENOFFICE EDIT','fontSize':18,'color':'#2B6CB0','bold':True}]
    elif kind=='xlsx':args=['sheet','apply'];ops=[{'op':'set_cell','sheet':'QA','address':'A1','value':'GENOFFICE EDIT','expectedValue':'ORIGINAL TEXT'},{'op':'set_formula','sheet':'QA','address':'B4','formula':'=B3*2'},{'op':'format_range','sheet':'QA','range':'A1','format':{'bold':True,'fillColor':'#DDEEFF'}}]
    else:args=['slides','apply'];ops=[{'op':'setText','target':{'slide':0,'el':'e_2'},'paragraphs':[{'runs':[{'text':'GENOFFICE EDIT','bold':True,'fontSize':24,'color':'#2B6CB0'}]}]},{'op':'addElement','target':{'slide':0},'kind':'roundRect','offset':{'x':6500000,'y':800000,'cx':1800000,'cy':750000},'fill':'#DDEEFF','paragraphs':[{'runs':[{'text':'New shape'}]}]}]
    result=subprocess.run([str(cli),*args,str(p),'--ops','-'],input=json.dumps(ops),text=True,capture_output=True,timeout=90,check=True)
    # The independent OOXML parser is the authoritative acceptance check.
    verify(kind,p.read_bytes(),True)
    return result.stdout[-450:]

def mutate(data,changes):
    dst=io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as a,zipfile.ZipFile(dst,'w',zipfile.ZIP_DEFLATED) as b:
        for i in a.infolist():b.writestr(i.filename,changes.pop(i.filename,a.read(i)))
        for k,v in changes.items():b.writestr(k,v)
    return dst.getvalue()

class NativeOfficeTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name).resolve();self.files=fixtures()
        self.addCleanup(self.tmp.cleanup)
    def call(self,action,**kw):
        with profile(self.root) as db:return handle(db,self.root,dict(action=action,**kw))
    def prepare(self,kind='docx',data=None):
        data=data or self.files[kind];q=dict(requestId=uid(),docId=uid(),title='QA.'+kind,format=kind,baseDigest='f'*64,sha256=hash_(data),size=len(data),confirm='prepare-office-working-copy')
        r=self.call('begin',**q);self.assertEqual(r,self.call('begin',**q))
        for n in range(r['parts']):
            b=data[n*CHUNK:(n+1)*CHUNK];v=self.call('put',sessionId=r['sessionId'],part=n,data=encoded(b))
            self.assertEqual(v['sha256'],hash_(b));self.assertEqual(v,self.call('put',sessionId=r['sessionId'],part=n,data=encoded(b)))
        r=self.call('seal',sessionId=r['sessionId']);self.assertTrue(r['sourceVerified']);return r
    def test_exact_package_and_immutable_candidate(self):
        for kind,b in self.files.items():
            package(b,kind);verify(kind,b);s=self.prepare(kind);p=Path(s['workingPath']);orig=p.with_name('original.'+kind);self.assertEqual(p.read_bytes(),b);self.assertEqual(orig.read_bytes(),b)
            c=self.call('inspect',sessionId=s['sessionId'],confirm='inspect-native-office-saved-copy');self.assertFalse(c['changed'])
            # Deliberately change a non-semantic package byte in this independent unit fixture.
            edited=mutate(b,{'docProps/core.xml':zipfile.ZipFile(io.BytesIO(b)).read('docProps/core.xml').replace(b'</cp:coreProperties>',b' </cp:coreProperties>')})
            p.write_bytes(edited);c=self.call('inspect',sessionId=s['sessionId'],confirm='inspect-native-office-saved-copy');self.assertTrue(c['changed']);self.assertEqual(c['sha256'],hash_(edited))
            self.assertEqual(self.call('list',docId=s['docId'])['items'][0]['candidate']['sha256'],c['sha256'])
            p.write_bytes(b);parts=[self.call('candidate_get',sessionId=s['sessionId'],sha256=c['sha256'],part=n) for n in range(c['parts'])]
            self.assertEqual(b''.join(base64.b64decode(x['data']) for x in parts),edited)
            self.assertEqual(orig.read_bytes(),b)
            with self.assertRaises(RuntimeProblem):self.call('ack',sessionId=s['sessionId'],sha256=c['sha256'],savedDocId=uid(),confirm='wrong')
            a=self.call('archive',sessionId=s['sessionId'],confirm='archive-closed-office-session-without-deleting');self.assertTrue(Path(a['archivePath'],'original.'+kind).exists());self.assertFalse(a['deleted'])
    def test_consent_upload_integrity_and_scope(self):
        b=self.files['docx'];q=dict(requestId=uid(),docId=uid(),title='QA.docx',format='docx',baseDigest='f'*64,sha256=hash_(b),size=len(b),confirm='wrong')
        with self.assertRaisesRegex(RuntimeProblem,'confirmation_required'):self.call('begin',**q)
        q['confirm']='prepare-office-working-copy';r=self.call('begin',**q);s=r['sessionId']
        with self.assertRaisesRegex(RuntimeProblem,'request_conflict'):self.call('begin',**{**q,'docId':uid()})
        with self.assertRaises(RuntimeProblem):self.call('get',sessionId='../bad')
        with self.assertRaises(RuntimeProblem):self.call('seal',sessionId=s)
        self.call('put',sessionId=s,part=0,data=encoded(b'0'*len(b)))
        with self.assertRaisesRegex(RuntimeProblem,'office_part_conflict'):self.call('put',sessionId=s,part=0,data=encoded(b))
        with self.assertRaisesRegex(RuntimeProblem,'office_upload_digest_mismatch'):self.call('seal',sessionId=s)
        with patch.dict(os.environ,{'ASTRID_OFFICE_EDITOR':'','ASTRID_OFFICE_EXECUTABLE':''}):
            self.assertEqual(self.call('catalog')['status'],'missing')
        r=self.prepare();i=r['sessionId']
        with patch.dict(os.environ,{'ASTRID_OFFICE_EDITOR':'genoffice','ASTRID_OFFICE_EXECUTABLE':str(self.root/'not/genoffice'),'ASTRID_OFFICE_EXECUTABLE_SHA256':'0'*64}):
            self.assertEqual(self.call('catalog')['status'],'invalid')
            with self.assertRaises(RuntimeProblem):self.call('launch',sessionId=i,requestId=uid(),expectedExecutableSha256='0'*64,confirm='open-reviewed-native-office-copy')
        with self.assertRaisesRegex(RuntimeProblem,'confirmation_required'):self.call('launch',sessionId=i,requestId=uid(),expectedExecutableSha256='0'*64,confirm='wrong')
    def test_unsafe_ooxml_rejected(self):
        b=self.files['docx']
        for name,part in [('word/vbaProject.bin',b'bad'),('../escape.txt',b'x'),('word/media/evil.svg',b'<svg xmlns="http://www.w3.org/2000/svg"><script/></svg>'),('word/embeddings/object.bin',b'OLE'),('word/a.xml',b'<x><instrText>DD</instrText><instrText>EAUTO something</instrText></x>'),('word/alt.xml',b'<x><altChunk/></x>'),('word/foo.xml',b'<!DOCTYPE x [<!ENTITY x "x">]><x/>'),('word/foo.rels',b'<Relationships><Relationship TargetMode="External" Target="https://invalid.example"/></Relationships>'),('word/_rels/other.xml.rels',b'<Relationships><Relationship Target="../../../../escape.xml"/></Relationships>')]:
            with self.subTest(name=name),self.assertRaises(RuntimeProblem):package(mutate(b,{name:part}),'docx')
        package(mutate(b,{'word/media/passive.svg':b'<svg xmlns="http://www.w3.org/2000/svg"><path d="M0 0L1 1"/></svg>'}),'docx')
        with self.assertRaises(RuntimeProblem):package(b,'xlsx')
        x=self.files['xlsx']
        bad=mutate(x,{'xl/unsafe.xml':b'<f>WEBSERVICE(A1)</f>'})
        with self.assertRaisesRegex(RuntimeProblem,'office_active_formula'):package(bad,'xlsx')
    def test_native_launch_scope_fixture_and_metadata_tampering(self):
        # Mock only OS process creation to assert exact argv & default privacy.
        # This is NOT a native GUI or installed-editor acceptance test.
        from unittest.mock import Mock
        r=self.prepare();i=r['sessionId'];work=Path(r['workingPath']);exe=self.root/'genoffice';exe.write_bytes(b'owner fixture')
        config=dict(provider='genoffice',status='ready',sha256='a'*64,privateLaunchAllowed=False)
        q=dict(sessionId=i,requestId=uid(),expectedExecutableSha256='a'*64,confirm='open-reviewed-native-office-copy')
        with patch('core.application.office_handoff.configured',return_value=(config,exe)),patch('core.application.office_handoff.subprocess.Popen',return_value=Mock(pid=4321)) as spawn:
            with self.assertRaisesRegex(RuntimeProblem,'private_copy_requires_isolated'):self.call('launch',**q)
            spawn.assert_not_called()
            self.call('nonprivate_review',sessionId=i,expectedExecutableSha256='a'*64,confirm='declare-this-exact-working-copy-nonprivate-for-genoffice')
            q['nonprivateConsent']='open-declared-nonprivate-copy-in-existing-genoffice-profile'
            launch=self.call('launch',**q);self.assertEqual(launch['state'],'process_created');self.assertFalse(launch['nativeWindowConfirmed'])
            args,kw=spawn.call_args;self.assertEqual(args[0],[str(exe),str(work)]);self.assertFalse(kw['shell']);self.assertNotIn('ASTRID_OFFICE_EXECUTABLE',kw['env'])
            self.assertEqual(self.call('launch',**q),launch);self.assertEqual(spawn.call_count,1)
            raw=work.read_bytes();work.write_bytes(mutate(raw,{'docProps/core.xml':zipfile.ZipFile(io.BytesIO(raw)).read('docProps/core.xml').replace(b'</cp:coreProperties>',b' </cp:coreProperties>')}))
            with self.assertRaisesRegex(RuntimeProblem,'private_copy_requires_isolated'):self.call('launch',**{**q,'requestId':uid()})
        lo=self.root/'soffice';lo.write_bytes(b'owner fixture');cfg=dict(provider='libreoffice',status='ready',sha256='b'*64,privateLaunchAllowed=True)
        with patch('core.application.office_handoff.configured',return_value=(cfg,lo)),patch('core.application.office_handoff.subprocess.Popen',return_value=Mock(pid=4322)) as spawn:
            self.call('launch',sessionId=i,requestId=uid(),expectedExecutableSha256='b'*64,confirm='open-reviewed-native-office-copy')
            args=spawn.call_args.args[0];self.assertEqual(args[1],'-env:UserInstallation='+work.parent.joinpath('lo-profile').as_uri());self.assertEqual(args[-1],str(work))
        desc=work.parent/'session.json';record=json.loads(desc.read_text());record['format']='../../outside';desc.write_text(json.dumps(record))
        with self.assertRaisesRegex(RuntimeProblem,'office_session_metadata_invalid'):self.call('get',sessionId=i)
    @unittest.skipUnless(os.getenv('ASTRID_QA_GENOFFICE_CLI'),'Optional verified official GenOffice release CLI')
    def test_actual_official_native_engine_roundtrip(self):
        cli=Path(os.environ['ASTRID_QA_GENOFFICE_CLI'])
        for kind,b in self.files.items():
            s=self.prepare(kind);p=Path(s['workingPath']);log=native_cli_edit(cli,kind,p);c=self.call('inspect',sessionId=s['sessionId'],confirm='inspect-native-office-saved-copy')
            self.assertTrue(c['changed']);self.assertEqual(c['sha256'],hash_(p.read_bytes()));self.assertEqual(p.with_name('original.'+kind).read_bytes(),b)
            print('Official GenOffice '+kind+': '+str(len(c['modified']))+' changed parts; '+str(c['unchanged'])+' unchanged; original exact',flush=True)
