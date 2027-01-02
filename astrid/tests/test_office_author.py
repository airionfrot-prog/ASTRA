from unittest import TestCase
from tempfile import TemporaryDirectory
from pathlib import Path
from uuid import uuid4
from io import BytesIO
from zipfile import ZipFile
from xml.etree import ElementTree as E
import base64
import hashlib
from core.adapters.storage import profile
from core.application.office_author import build,handle,dependency_status
from core.application.runtime_entities import RuntimeProblem
from core.application.library import asset

CHART={'type':'chart','title':'Проверяемая диаграмма','kind':'column','categories':['I','II','III'],'series':[{'name':'Баллы','values':[3,5,4]}]}
DOC={'format':'docx','title':'Учебный отчёт','font':'Times New Roman','palette':'blue','header':'Учебный материал · QA','footer':'Источник: тестовая таблица','sections':[{'title':'Теоретическая часть','blocks':[{'type':'paragraph','runs':[{'text':'Определение: ','bold':True},{'text':'проверяемый эталон','italic':True}]},{'type':'table','caption':'Таблица 1','rows':[['Тема','Балл'],['Анатомия',5],['Биология',4]]},{'type':'fraction','label':'Формула','numerator':'a+b','denominator':'c'},CHART]}]}
PPT={'format':'pptx','title':'Учебная презентация','font':'Times New Roman','palette':'sage','slides':[{'title':'Проверка данных','subtitle':'Синтетический набор','notes':'QA заметки докладчика','objects':[CHART,{'type':'table','rows':[['Тема','Баллы'],['А',3],['Б',5]]}]},{'title':'Вторая страница','objects':[{'type':'shape','kind':'rounded','label':'Вывод','fill':'accent'},{'type':'text','text':'Редактируемый текст','size':20,'bold':True}]}]}
XLS={'format':'xlsx','title':'Учебная таблица','font':'Times New Roman','palette':'mono','sheets':[{'name':'Учебные баллы','rows':[['Тема','Балл','Формула'],['A',3,{'formula':'=SUM(B2:B3)','numberFormat':'decimal'}],['B',5,'=HYPERLINK("https://example.invalid","TEST")']],'widths':[24,18,42],'freeze':True,'filter':True,'table':True,'charts':[{'kind':'column','title':'Баллы','categoryColumn':1,'valueColumns':[2],'startRow':2,'endRow':3}]}]}
def check(fmt,raw):
    with ZipFile(BytesIO(raw)) as z:
        assert z.testzip() is None
        for n in z.namelist():
            if n.endswith('.rels'):
                assert not any(e.get('TargetMode')=='External' for e in E.fromstring(z.read(n))),n
            assert 'vbaProject' not in n
        if fmt=='docx':
            from docx import Document
            d=Document(BytesIO(raw))
            assert d.tables[0].cell(1,0).text=='Анатомия'
            p=next(x for x in d.paragraphs if 'Определение:' in x.text)
            assert p.runs[0].bold and p.runs[1].italic
            assert d.sections[0].header.paragraphs[0].text=='Учебный материал · QA'
            assert 'm:f' in z.read('word/document.xml').decode()
            assert 'word/charts/chart1.xml' in z.namelist() and 'word/embeddings/data1.xlsx' in z.namelist()
            from openpyxl import load_workbook
            w=load_workbook(BytesIO(z.read('word/embeddings/data1.xlsx')))
            assert w.active['B3'].value==5
        elif fmt=='pptx':
            from pptx import Presentation
            p=Presentation(BytesIO(raw));assert len(p.slides)==2
            s=p.slides[0]
            assert s.shapes[3].has_chart and list(s.shapes[3].chart.series[0].values)==[3.0,5.0,4.0]
            assert s.shapes[4].has_table and s.shapes[4].table.cell(1,0).text=='А'
            assert s.notes_slide.notes_text_frame.text=='QA заметки докладчика'
            assert p.slides[1].shapes[2].text=='Вывод'
        else:
            from openpyxl import load_workbook
            w=load_workbook(BytesIO(raw));s=w.active
            assert s['C2'].data_type=='f' and s['C2'].value=='=SUM(B2:B3)'
            assert s['C3'].data_type=='s' and s['C3'].value.startswith('=HYPERLINK')
            assert len(s._charts)==1 and s.tables and s.freeze_panes=='A2'
            assert s.auto_filter.ref=='A1:C3'
class OfficeAuthorTest(TestCase):
    def setUp(self):
        self.assertTrue(all(dependency_status().values()),'Install requirements-office.txt for this test.')
    def test_native_editable_objects(self):
        for spec in (DOC,PPT,XLS):
            raw=build(spec);check(spec['format'],raw)
    def test_owner_receipt_and_digest(self):
        with TemporaryDirectory() as tmp, profile(Path(tmp)) as db:
            q={'op':'author','action':'compose','requestId':str(uuid4()),'confirm':'create-editable-local-office','spec':DOC}
            r=handle(db,q);self.assertEqual(r,handle(db,q));a=r['artifact'];st=asset(db,{'action':'stat','ref':a['ref']})
            data=b''.join(base64.b64decode(asset(db,{'action':'get','ref':a['ref'],'part':i})) for i in range(st['parts']))
            self.assertEqual(hashlib.sha256(data).hexdigest(),a['digest']);check('docx',data)
            for changed in [{**q,'confirm':'wrong'},{**q,'spec':{**DOC,'title':'Другое'}}]:
                with self.assertRaises(RuntimeProblem):handle(db,changed)
    def test_invalid_macros_formulas_bounds(self):
        import copy
        for f in ('=WEBSERVICE(A1)','=SUM([Book.xlsx]A1)','=cmd|foo!A1','=HYPERLINK(A1)'):
            s=copy.deepcopy(XLS);s['sheets'][0]['rows'][1][2]={'formula':f}
            with self.assertRaises(RuntimeProblem):build(s)
        s=copy.deepcopy(PPT);s['slides'][0]['objects'][0].update(x=0,y=0,w=12,h=8)
        with self.assertRaises(RuntimeProblem):build(s)
        s=copy.deepcopy(PPT);s['slides'][1]['objects'][0].update(x=.5,y=1.5,w=6,h=3);s['slides'][1]['objects'][1].update(x=.6,y=1.6,w=5,h=2)
        with self.assertRaises(RuntimeProblem):build(s)
        s=copy.deepcopy(DOC);s['sections'][0]['blocks'][1]['rows'][1].append('лишняя')
        with self.assertRaises(RuntimeProblem):build(s)
