"""Roundtrip real OOXML fixtures via current application buttons; no Windows/Office automation required."""
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
from tempfile import TemporaryDirectory
import sys, os, shutil, subprocess
from xml.etree import ElementTree as X

def bundle(data):
    with ZipFile(BytesIO(data)) as z:return {p:z.read(p) for p in z.namelist()}

def build_fixtures():
    from docx import Document
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from PIL import Image
    from docx.shared import Inches
    d=Document();d.sections[0].header.paragraphs[0].text='Control header';d.sections[0].footer.paragraphs[0].text='Control footer'
    d.add_heading('ASTRID test document',0);d.add_paragraph('SELECTED WORDS');table=d.add_table(rows=1,cols=1);table.cell(0,0).text='Unchanged table'
    img=BytesIO();Image.new('RGB',(90,30),'navy').save(img,'PNG');img.seek(0);d.add_picture(img,width=Inches(1))
    e=OxmlElement('m:oMath');r=OxmlElement('m:r');t=OxmlElement('m:t');t.text='x+y';r.append(t);e.append(r);d.add_paragraph()._p.append(e)
    ref=OxmlElement('w:footnoteReference');ref.set(qn('w:id'),'1');d.add_paragraph('Note').add_run()._r.append(ref);f=BytesIO();d.save(f)
    parts=bundle(f.getvalue());ns='http://schemas.openxmlformats.org/wordprocessingml/2006/main';parts['word/footnotes.xml']=('<w:footnotes xmlns:w="'+ns+'"><w:footnote w:type="separator" w:id="-1"><w:p><w:r><w:separator/></w:r></w:p></w:footnote><w:footnote w:type="continuationSeparator" w:id="0"><w:p><w:r><w:continuationSeparator/></w:r></w:p></w:footnote><w:footnote w:id="1"><w:p><w:r><w:footnoteRef/></w:r><w:r><w:t>Control footnote</w:t></w:r></w:p></w:footnote></w:footnotes>').encode()
    parts['[Content_Types].xml']=parts['[Content_Types].xml'].replace(b'</Types>',b'<Override PartName="/word/footnotes.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml"/></Types>')
    parts['word/_rels/document.xml.rels']=parts['word/_rels/document.xml.rels'].replace(b'</Relationships>',b'<Relationship Id="rId980" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footnotes" Target="footnotes.xml"/></Relationships>');f=BytesIO()
    with ZipFile(f,'w',ZIP_DEFLATED) as z:
        for k,v in parts.items():z.writestr(k,v)
    doc=f.getvalue()
    from pptx import Presentation
    from pptx.util import Inches as PIn
    from pptx.chart.data import ChartData
    from pptx.enum.chart import XL_CHART_TYPE
    slides=Presentation();slide=slides.slides.add_slide(slides.slide_layouts[6]);slide.shapes.add_textbox(PIn(1),PIn(.5),PIn(7),PIn(.8)).text='SELECTED WORDS';slide.notes_slide.notes_text_frame.text='Control speaker notes'
    chart=ChartData();chart.categories=['A','B'];chart.add_series('QA',(1,2));slide.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED,PIn(1),PIn(1.6),PIn(6),PIn(3),chart)
    f=BytesIO();slides.save(f);ppt=f.getvalue()
    from openpyxl import Workbook
    from openpyxl.chart import BarChart,Reference
    wb=Workbook();ws=wb.active;ws.column_dimensions['A'].width=30;ws.append(['Label','Count']);ws.append(['SELECTED WORDS',2]);ws.append(['A',3]);ws['B4']='=SUM(B2:B3)';ws.auto_filter.ref='A1:B3';c=BarChart();c.add_data(Reference(ws,min_col=2,min_row=1,max_row=3),titles_from_data=True);ws.add_chart(c,'D1')
    f=BytesIO();wb.save(f);xlsx=f.getvalue()
    return [('docx',doc,'word/document.xml'),('pptx',ppt,'ppt/slides/slide1.xml'),('xlsx',xlsx,'xl/worksheets/sheet1.xml')]

def exercise(page,field,get,shot):
    from docx import Document
    from pptx import Presentation
    from openpyxl import load_workbook
    old=b'SELECTED WORDS';new=b'Wording &amp; proof';usertext='Wording & proof'
    field.get_by_role('button',name='Мастерская',exact=True).click();get('Точная правка Office').click()
    for ext,base,path in build_fixtures():
        name='QA-'+ext+'.'+ext;page.get_by_label('Открыть пакет Office').set_input_files({'name':name,'mimeType':'application/octet-stream','buffer':base})
        page.get_by_role('heading',name=name,exact=True).wait_for();page.get_by_label('Часть документа').select_option(path);option=page.get_by_label('Точный текстовый фрагмент').locator('option').filter(has_text='SELECTED WORDS');option.wait_for(state='attached');page.get_by_label('Точный текстовый фрагмент').select_option(label=option.text_content())
        page.get_by_label('Новый текст выбранного фрагмента').fill(usertext);get('Сохранить правку Office').click();page.get_by_label('Ревизия пакета Office').locator('option').filter(has_text='v2').wait_for(state='attached')
        if ext=='docx':shot('15-precise-office-edit')
        with page.expect_download() as dl:get('Скачать выбранную версию Office').click()
        changed=Path(dl.value.path()).read_bytes();a,b=bundle(base),bundle(changed);assert a.keys()==b.keys();assert [k for k in a if a[k]!=b[k]]==[path];assert a[path].count(old)==1 and b[path]==a[path].replace(old,new)
        page.get_by_label('Ревизия пакета Office').select_option('0')
        with page.expect_download() as d0:get('Скачать выбранную версию Office').click()
        assert Path(d0.value.path()).read_bytes()==base
        if ext=='docx':
            result=Document(BytesIO(changed));assert result.sections[0].header.paragraphs[0].text=='Control header' and result.sections[0].footer.paragraphs[0].text=='Control footer' and result.tables[0].cell(0,0).text=='Unchanged table' and len(result.inline_shapes)==1 and b'x+y' in b[path] and b'Control footnote' in b['word/footnotes.xml']
        if ext=='pptx':
            result=Presentation(BytesIO(changed));assert result.slides[0].notes_slide.notes_text_frame.text=='Control speaker notes' and any(shape.has_chart for shape in result.slides[0].shapes)
        if ext=='xlsx':
            result=load_workbook(BytesIO(changed));assert result.active['A2'].value==usertext and result.active['B4'].value=='=SUM(B2:B3)' and result.active.auto_filter.ref=='A1:B3' and len(result.active._charts)==1
        if os.environ.get('ASTRID_QA_RENDER_OFFICE')=='1':
            with TemporaryDirectory() as tmp:
                dir=Path(tmp);src=dir/name;src.write_bytes(changed);args=[shutil.which('soffice') or 'soffice','-env:UserInstallation='+ (dir/'profile').as_uri(),'--headless','--convert-to','pdf','--outdir',tmp,str(src)];subprocess.run(args,check=True,timeout=60,capture_output=True);pdf=src.with_suffix('.pdf');assert pdf.read_bytes().startswith(b'%PDF');reported=subprocess.check_output(['pdftotext','-layout',str(pdf),'-']).decode('utf8');assert usertext in reported,reported;print('PDF rendering '+ext+' verified in LibreOffice: '+str(pdf.stat().st_size),flush=True)
        if ext=='docx':
            ad=b'Footnote from ASTRID';page.get_by_label('Часть документа').select_option('word/document.xml');picked=page.get_by_label('Точный текстовый фрагмент').locator('option').filter(has_text=usertext);picked.wait_for(state='attached');page.get_by_label('Точный текстовый фрагмент').select_option(label=picked.text_content());field.get_by_text('Сноска и формула Word',exact=True).click();page.get_by_label('Текст сноски Word').fill(ad.decode());get('Добавить сноску').click();page.get_by_label('Ревизия пакета Office').locator('option').filter(has_text='v3').wait_for(state='attached')
            page.get_by_label('Часть документа').select_option('word/document.xml');picked=page.get_by_label('Точный текстовый фрагмент').locator('option').filter(has_text=usertext);page.get_by_label('Точный текстовый фрагмент').select_option(label=picked.text_content());field.get_by_text('Сноска и формула Word',exact=True).click();page.get_by_label('Числитель формулы Word').fill('x+1');page.get_by_label('Знаменатель формулы Word').fill('2');get('Добавить математическую дробь').click();page.get_by_label('Ревизия пакета Office').locator('option').filter(has_text='v4').wait_for(state='attached')
            with page.expect_download() as db:get('Скачать выбранную версию Office').click()
            data=Path(db.value.path()).read_bytes();after=bundle(data);assert set(k for k in a if b[k]!=after[k])=={'word/document.xml','word/footnotes.xml'};math='http://schemas.openxmlformats.org/officeDocument/2006/math';root=X.fromstring(after[path]);assert root.find('.//{'+math+'}num//{'+math+'}t').text=='x+1' and root.find('.//{'+math+'}den//{'+math+'}t').text=='2';assert ad in after['word/footnotes.xml'];assert [t.text for t in Document(BytesIO(data)).paragraphs].count(usertext)==1
            if os.environ.get('ASTRID_QA_RENDER_OFFICE')=='1':
                with TemporaryDirectory() as tmp:
                    dir=Path(tmp);src=dir/'formula-and-note.docx';src.write_bytes(data);subprocess.run([shutil.which('soffice') or 'soffice','-env:UserInstallation='+(dir/'user').as_uri(),'--headless','--convert-to','pdf','--outdir',tmp,str(src)],check=True,timeout=60,capture_output=True);t=subprocess.check_output(['pdftotext',str(src.with_suffix('.pdf')),'-']);assert ad in t and b'x+1' in b''.join(t.split()),t;print('LibreOffice rendered native new footnote and OMML x+1/2',flush=True)
        print('Office roundtrip',ext,len(b),'parts: only one targeted fragment changed; original version byte-exact.',flush=True)
