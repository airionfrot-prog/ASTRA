"""Owner-only bounded OpenXML creation. No external relationships, linked templates,
macros, arbitrary file paths, executable formulas or external network access."""
from __future__ import annotations
import base64
import hashlib
import io
import json
import math
import re
from uuid import UUID
from core.application.runtime_entities import stop
from core.application.library import asset,PART

MAX_SPEC=200_000
MAX_OUTPUT=8*1024*1024
MIME={k:'application/vnd.openxmlformats-officedocument.'+v for k,v in {
    'docx':'wordprocessingml.document','pptx':'presentationml.presentation','xlsx':'spreadsheetml.sheet'}.items()}
FONTS={'Aptos','Arial','Calibri','Times New Roman','DejaVu Sans','Liberation Sans'}
PALETTES={'mono':('202124','454950','EBECEE'),'blue':('173453','285981','E7EFF7'),'sage':('203C38','47766D','E6F0EB')}
FORMULA=re.compile(r'^[=][0-9A-Za-z$:+*/().,%<>= -]{1,290}$')
FUNCTIONS={'SUM','AVERAGE','MIN','MAX','COUNT','ROUND','ABS','SQRT','IF','AND','OR','COUNTIF'}
def valid(q,keys):
    if not isinstance(q,dict) or set(q)-set(keys.split()):stop('office_unknown_fields')
    return q
def text(v,n=2000,required=False):
    if not isinstance(v,str) or len(v)>n or re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f\uD800-\uDFFF]',v) or required and not v.strip():stop('office_text_invalid')
    return v
def arr(v,n,required=False):
    if not isinstance(v,list) or len(v)>n or required and not v:stop('office_list_invalid')
    return v
def number(v,lo=-1e9,hi=1e9):
    if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi:stop('office_numeric_invalid')
    return v
def enum(v,options):
    if v not in options:stop('office_choice_invalid')
    return v
def plain_cell(v):
    if type(v) in (int,float):return number(v)
    return text(v,300)
def rows(v,r=35,c=10):
    data=arr(v,r,True)
    result=[list(map(plain_cell,arr(z,c,True))) for z in data]
    if len(set(map(len,result)))!=1:stop('office_rectangular_table_required')
    return result
def chart_spec(q):
    valid(q,'type title categories series kind')
    cats=arr(q.get('categories'),18,True);cats=[text(x,80,True) for x in cats]
    series=[]
    for s in arr(q.get('series'),5,True):
        valid(s,'name values')
        values=[number(x) for x in arr(s.get('values'),18,True)]
        if len(values)!=len(cats):stop('office_chart_values_mismatch')
        series.append((text(s.get('name'),80,True),values))
    return text(q.get('title',''),120),enum(q.get('kind','column'),{'column','line','bar'}),cats,series
def dependency_status():
    import importlib.util
    needed={'docx':'docx','pptx':'pptx','xlsx':'openpyxl'}
    return {k:importlib.util.find_spec(m) is not None for k,m in needed.items()}
def spec_info(s):
    valid(s,'format title font palette header footer sections slides sheets')
    fmt=enum(s.get('format'),MIME)
    name=text(s.get('title'),160,True)
    # No output path, reserved Windows device filenames or ambiguous extension.
    safe=re.sub(r'[<>:"/\\|?*\x00-\x1f]','_',name).strip(' .')[:100]
    if not safe or re.match(r'(?i)^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\.|$)',safe):stop('office_filename_invalid')
    font=enum(s.get('font','Times New Roman'),FONTS)
    colors=PALETTES[enum(s.get('palette','mono'),PALETTES)]
    if not dependency_status()[fmt] or fmt=='docx' and not dependency_status()['pptx']:stop('office_dependencies_unavailable')
    return fmt,name,safe+'.'+fmt,font,colors
def chart_data(q):
    from pptx.chart.data import CategoryChartData
    from pptx.enum.chart import XL_CHART_TYPE
    title,kind,cats,series=chart_spec(q)
    d=CategoryChartData();d.categories=cats
    for name,val in series:d.add_series(name,val)
    return title,{'column':XL_CHART_TYPE.COLUMN_CLUSTERED,'line':XL_CHART_TYPE.LINE_MARKERS,'bar':XL_CHART_TYPE.BAR_CLUSTERED}[kind],d

def native_chart(container,q,x,y,w,h,colors):
    from pptx.dml.color import RGBColor
    title,kind,data=chart_data(q)
    shape=container.add_chart(kind,x,y,w,h,data)
    chart=shape.chart
    chart.has_title=bool(title)
    if title:chart.chart_title.text_frame.text=title
    chart.has_legend=len(chart.series)>1
    for i,series in enumerate(chart.series):
        if q.get('kind')=='line':
            series.format.line.color.rgb=RGBColor.from_string(colors[i%2])
        else:
            series.format.fill.solid();series.format.fill.fore_color.rgb=RGBColor.from_string(colors[i%2])
    return shape
def append_word_chart(doc,p,q,colors):
    from pptx import Presentation
    from pptx.util import Inches
    from docx.opc.part import Part
    from docx.opc.packuri import PackURI
    from docx.opc.constants import RELATIONSHIP_TYPE as RT
    from docx.oxml import parse_xml
    from lxml import etree
    from docx.oxml.ns import nsdecls
    prs=Presentation();slide=prs.slides.add_slide(prs.slide_layouts[6])
    shape=native_chart(slide.shapes,q,0,0,Inches(6.1),Inches(3.2),colors)
    chart=shape.chart.part
    workbook=chart.chart_workbook.xlsx_part
    pkg=doc.part.package
    cp=pkg.next_partname('/word/charts/chart%d.xml')
    ep=pkg.next_partname('/word/embeddings/data%d.xlsx')
    embed=Part(ep,workbook.content_type,workbook.blob,pkg)
    part=Part(cp,chart.content_type,b'',pkg)
    rid=part.relate_to(embed,RT.PACKAGE)
    root=etree.fromstring(chart.blob);e=root.find('{http://schemas.openxmlformats.org/drawingml/2006/chart}externalData')
    if e is None:stop('office_chart_package_invalid')
    e.set('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id',rid)
    part._blob=etree.tostring(root,encoding='UTF-8',xml_declaration=True,standalone=True)
    ref=doc.part.relate_to(part,RT.CHART)
    n=doc.part.next_id
    run=p.add_run()
    run._r.append(parse_xml('<w:drawing '+nsdecls('w','wp','a','r')+' xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart"><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="5577840" cy="2926080"/><wp:docPr id="'+str(n)+'" name="Диаграмма '+str(n)+'"/><wp:cNvGraphicFramePr/><a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/chart"><c:chart r:id="'+ref+'"/></a:graphicData></a:graphic></wp:inline></w:drawing>'))
def make_docx(s,name,font,colors):
    from docx import Document
    from docx.shared import Pt,Cm,RGBColor
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    doc=Document()
    sec=doc.sections[0];sec.page_height=Cm(29.7);sec.page_width=Cm(21);sec.left_margin=Cm(2);sec.right_margin=Cm(2);sec.top_margin=Cm(2);sec.bottom_margin=Cm(2)
    for n,size in [('Normal',12),('Title',22),('Heading 1',17),('Heading 2',14),('List Bullet',12),('List Number',12)]:
        st=doc.styles[n];st.font.name=font;st.font.size=Pt(size);st.font.color.rgb=RGBColor.from_string(colors[0 if n in ('Normal','List Bullet','List Number') else 1])
        st.paragraph_format.space_after=Pt(7);st.paragraph_format.line_spacing=1.15
    doc.core_properties.title=name;doc.core_properties.author='ASTRID'
    head=text(s.get('header',''),150)
    if head:sec.header.paragraphs[0].text=head;sec.header.paragraphs[0].runs[0].font.name=font
    foot=sec.footer.paragraphs[0];foot.alignment=WD_ALIGN_PARAGRAPH.RIGHT
    foot.add_run(text(s.get('footer',''),150)+'  ').font.name=font
    field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');foot._p.append(field)
    doc.add_heading(name,0)
    def stylecell(cell,val,color=None):
        p=cell.paragraphs[0];p.paragraph_format.space_after=Pt(4);r=p.add_run(str(val));r.font.name=font;r.font.size=Pt(11)
        if color:
            sh=OxmlElement('w:shd');sh.set(qn('w:fill'),color);cell._tc.get_or_add_tcPr().append(sh);r.bold=True;r.font.color.rgb=RGBColor(255,255,255)
    for section in arr(s.get('sections'),30,True):
        valid(section,'title pageBreak blocks')
        if section.get('pageBreak') is True:doc.add_page_break()
        heading=text(section.get('title',''),160)
        if heading:doc.add_heading(heading,1)
        for block in arr(section.get('blocks'),35,True):
            typ=block.get('type') if isinstance(block,dict) else None
            if typ=='paragraph':
                valid(block,'type text runs align style')
                p=doc.add_paragraph(style=enum(block.get('style','Normal'),{'Normal','Heading 2','List Bullet','List Number'}))
                p.alignment={'left':WD_ALIGN_PARAGRAPH.LEFT,'center':WD_ALIGN_PARAGRAPH.CENTER,'right':WD_ALIGN_PARAGRAPH.RIGHT,'justify':WD_ALIGN_PARAGRAPH.JUSTIFY}[enum(block.get('align','left'),{'left','center','right','justify'})]
                if 'runs' in block:
                    for rt in arr(block['runs'],60,True):
                        valid(rt,'text bold italic underline')
                        run=p.add_run(text(rt.get('text'),4000));run.bold=rt.get('bold') is True;run.italic=rt.get('italic') is True;run.underline=rt.get('underline') is True
                else:p.add_run(text(block.get('text'),4000,True))
            elif typ=='table':
                valid(block,'type rows caption')
                caption=text(block.get('caption',''),150)
                if caption:doc.add_paragraph(caption).runs[0].bold=True
                data=rows(block.get('rows'),40,8);t=doc.add_table(rows=len(data),cols=len(data[0]));t.style='Table Grid';t.autofit=True
                for i,row in enumerate(data):
                    for j,v in enumerate(row):stylecell(t.cell(i,j),v,colors[1] if i==0 else None)
                pr=t.rows[0]._tr.get_or_add_trPr();headrow=OxmlElement('w:tblHeader');pr.append(headrow)
            elif typ=='fraction':
                valid(block,'type numerator denominator label')
                label=text(block.get('label',''),160)
                p=doc.add_paragraph();p.alignment=WD_ALIGN_PARAGRAPH.CENTER
                if label:p.add_run(label+'  ')
                mathp=OxmlElement('m:oMath');frac=OxmlElement('m:f')
                for k,v in [('m:num',text(block.get('numerator'),180,True)),('m:den',text(block.get('denominator'),180,True))]:
                    item=OxmlElement(k);r=OxmlElement('m:r');t=OxmlElement('m:t');t.text=v;r.append(t);item.append(r);frac.append(item)
                mathp.append(frac);p._p.append(mathp)
            elif typ=='chart':
                append_word_chart(doc,doc.add_paragraph(),block,colors)
            else:stop('office_document_block_invalid')
    out=io.BytesIO();doc.save(out);return out.getvalue()
def make_pptx(s,name,font,colors):
    from pptx import Presentation
    from pptx.util import Inches,Pt
    from pptx.dml.color import RGBColor
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.enum.text import PP_ALIGN,MSO_ANCHOR
    prs=Presentation();prs.slide_width=Inches(13.333);prs.slide_height=Inches(7.5);prs.core_properties.title=name;prs.core_properties.author='ASTRID'
    def format_text(frame,v,size,color,bold=False,center=False):
        frame.clear();frame.word_wrap=True
        for i,line in enumerate(v.splitlines() or ['']):
            p=frame.paragraphs[0] if not i else frame.add_paragraph()
            p.text=line;p.font.name=font;p.font.size=Pt(size);p.font.bold=bold;p.font.color.rgb=RGBColor.from_string(color)
            p.alignment=PP_ALIGN.CENTER if center else PP_ALIGN.LEFT;p.space_after=Pt(5)
    def box(shapes,v,x,y,w,h,size,bold=False):
        a=shapes.add_textbox(Inches(x),Inches(y),Inches(w),Inches(h));format_text(a.text_frame,v,size,colors[0],bold);return a
    for item in arr(s.get('slides'),30,True):
        valid(item,'title subtitle notes objects')
        slide=prs.slides.add_slide(prs.slide_layouts[6]);fill=slide.background.fill;fill.solid();fill.fore_color.rgb=RGBColor(255,255,255)
        title=text(item.get('title'),120,True)
        box(slide.shapes,title,.48,.25,12.35,.76,28,True)
        sub=text(item.get('subtitle',''),150)
        if sub:box(slide.shapes,sub,.48,1.02,12.35,.42,15)
        foot=box(slide.shapes,name+'  /  '+str(len(prs.slides)),.5,7.05,12.3,.3,10)
        objs=arr(item.get('objects'),6,True)
        bbox=[]
        for i,q in enumerate(objs):
            if not isinstance(q,dict):stop('office_slide_object_invalid')
            keys={'type','x','y','w','h'}
            typ=q.get('type')
            # Exact layout in inches inside the slide body. Automatic 1/2-column grid.
            if any(k in q for k in ('x','y','w','h')):
                x,y,w,h=[number(q.get(k),0,13.4) for k in ('x','y','w','h')]
                if x<.45 or y<1.46 or w<1.5 or h<.65 or x+w>12.88 or y+h>6.94:stop('office_slide_bounds')
            else:
                col=1 if len(objs)==1 else 2
                nrow=math.ceil(len(objs)/col);w=(12.35-(col-1)*.25)/col;h=(5.4-(nrow-1)*.25)/nrow
                x=.49+(i%col)*(w+.25);y=1.49+(i//col)*(h+.25)
            if any(min(l+w2,x+w)>max(l,x)+.015 and min(t+h2,y+h)>max(t,y)+.015 for l,t,w2,h2 in bbox):stop('office_slide_overlap')
            bbox.append((x,y,w,h))
            ix,iy,iw,ih=map(Inches,(x,y,w,h))
            obj={k:v for k,v in q.items() if k not in ('x','y','w','h')}
            if typ=='text':
                valid(obj,'type text size bold');v=text(obj.get('text'),1000,True);size=number(obj.get('size',19),12,38)
                chars=max(10,int(w*72/(size*.58)));lines=sum(max(1,math.ceil(len(k)/chars)) for k in v.splitlines())
                if (lines*(size+5)+9)>h*72:stop('office_slide_text_overflow')
                box(slide.shapes,v,x,y,w,h,size,obj.get('bold') is True)
            elif typ=='shape':
                valid(obj,'type kind label fill');v=text(obj.get('label',''),100)
                shp=slide.shapes.add_shape({'rectangle':MSO_SHAPE.RECTANGLE,'rounded':MSO_SHAPE.ROUNDED_RECTANGLE,'ellipse':MSO_SHAPE.OVAL}[enum(obj.get('kind','rounded'),{'rectangle','rounded','ellipse'})],ix,iy,iw,ih)
                shp.fill.solid();shp.fill.fore_color.rgb=RGBColor.from_string(colors[2] if obj.get('fill')!='accent' else colors[1]);shp.line.color.rgb=RGBColor.from_string(colors[1])
                shp.text_frame.vertical_anchor=MSO_ANCHOR.MIDDLE;format_text(shp.text_frame,v,18,colors[0] if obj.get('fill')!='accent' else 'FFFFFF',True,True)
            elif typ=='table':
                valid(obj,'type rows');data=rows(obj.get('rows'),9,8)
                if h/len(data)<.4 or w/len(data[0])<.9 or any(len(str(v))>max(12,math.floor(w/len(data[0])*10)) for r in data for v in r):stop('office_slide_table_overflow')
                t=slide.shapes.add_table(len(data),len(data[0]),ix,iy,iw,ih).table
                for a,row in enumerate(data):
                    t.rows[a].height=Inches(h/len(data))
                    for b,v in enumerate(row):
                        cell=t.cell(a,b);cell.fill.solid();cell.fill.fore_color.rgb=RGBColor.from_string(colors[1] if a==0 else colors[2] if a%2 else 'FFFFFF')
                        format_text(cell.text_frame,str(v),13,'FFFFFF' if a==0 else colors[0],a==0)
            elif typ=='chart':
                if w<3.2 or h<2.1:stop('office_slide_chart_too_small')
                native_chart(slide.shapes,obj,ix,iy,iw,ih,colors)
            else:stop('office_slide_object_invalid')
        notes=text(item.get('notes',''),4000)
        if notes:slide.notes_slide.notes_text_frame.text=notes
    out=io.BytesIO();prs.save(out);return out.getvalue()
def check_formula(v):
    v=text(v,290,True)
    if not FORMULA.fullmatch(v) or any(t.upper() not in FUNCTIONS for t in re.findall(r'([A-Za-z]+)\s*\(',v)):
        stop('office_formula_unsupported')
    # No names/defined ranges, external workbook refs, external calls or DDE.
    stripped=re.sub(r'([A-Za-z]+)\s*\(', '(', v)
    stripped=re.sub(r'\$?[A-Za-z]{1,3}\$?[1-9]\d{0,6}', '0', stripped)
    if re.search(r'[A-Za-z]',stripped):stop('office_formula_unsupported')
    return v
def make_xlsx(s,name,font,colors):
    from openpyxl import Workbook
    from openpyxl.styles import Font,PatternFill,Alignment
    from openpyxl.chart import BarChart,LineChart,Reference
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.table import Table,TableStyleInfo
    book=Workbook();book.remove(book.active);book.properties.title=name;book.properties.creator='ASTRID'
    seen=set()
    for i,sheet in enumerate(arr(s.get('sheets'),20,True),1):
        valid(sheet,'name rows widths freeze filter table charts')
        label=text(sheet.get('name'),31,True)
        if re.search(r"[\[\]:*?/\\]",label) or label.lower() in seen or label.startswith("'") or label.endswith("'"):stop('office_sheet_name_invalid')
        seen.add(label.lower());ws=book.create_sheet(label)
        cols=None;formula_count=0
        data=arr(sheet.get('rows'),500,True)
        for r,row in enumerate(data,1):
            row=arr(row,30,True)
            if cols is None:cols=len(row)
            if cols!=len(row):stop('office_rectangular_table_required')
            for j,v in enumerate(row,1):
                cell=ws.cell(r,j);fmt='General';bold=r==1;shade=colors[1] if r==1 else colors[2] if r%2==0 else 'FFFFFF'
                if isinstance(v,dict):
                    valid(v,'value formula bold fill numberFormat')
                    if 'formula' in v:
                        if r==1 or 'value' in v:stop('office_formula_unsupported')
                        cell.value=check_formula(v['formula']);formula_count+=1
                    else:
                        cell.value=plain_cell(v.get('value',''))
                    fmt={'general':'General','decimal':'0.00','integer':'0','percent':'0.00%','date':'yyyy-mm-dd'}[enum(v.get('numberFormat','general'),{'general','decimal','integer','percent','date'})]
                    bold=v.get('bold',bold) is True
                    fill=enum(v.get('fill','default'),{'default','light','accent','white'})
                    if fill!='default':shade={'light':colors[2],'accent':colors[1],'white':'FFFFFF'}[fill]
                else:cell.value=plain_cell(v)
                # Plain text, even starting =, is never interpreted as an Excel formula.
                if isinstance(cell.value,str) and not (isinstance(v,dict) and 'formula'in v):cell.data_type='s'
                cell.number_format=fmt;cell.font=Font(name=font,bold=bold,size=11,color='FFFFFF' if shade==colors[1] else colors[0]);cell.fill=PatternFill('solid',fgColor=shade);cell.alignment=Alignment(vertical='center',wrap_text=True)
            ws.row_dimensions[r].height=22
        if sheet.get('freeze',True) is True:ws.freeze_panes='A2'
        widths=arr(sheet.get('widths',[]),30)
        for j in range(1,cols+1):
            w=number(widths[j-1],8,60) if j<=len(widths) else min(48,max(13,2+max(len(str(ws.cell(r,j).value or '')) for r in range(1,len(data)+1))))
            ws.column_dimensions[get_column_letter(j)].width=w
        bounds='A1:'+get_column_letter(cols)+str(len(data))
        if sheet.get('filter') is True:ws.auto_filter.ref=bounds
        if sheet.get('table') is True:
            headers=[ws.cell(1,j).value for j in range(1,cols+1)]
            if not all(isinstance(v,str) and v.strip() for v in headers) or len({v.casefold() for v in headers})!=len(headers) or len(data)<2:stop('office_table_headers_invalid')
            t=Table(displayName='AstridTable'+str(i),ref=bounds);t.tableStyleInfo=TableStyleInfo(name='TableStyleMedium2',showRowStripes=True);ws.add_table(t)
        for ci,q in enumerate(arr(sheet.get('charts',[]),4)):
            valid(q,'title kind categoryColumn valueColumns startRow endRow')
            kind=enum(q.get('kind','column'),{'column','bar','line'})
            start=q.get('startRow',2);end=q.get('endRow',len(data));category=q.get('categoryColumn',1);values=arr(q.get('valueColumns'),5,True)
            if any(type(n)!=int for n in [start,end,category,*values]) or not 2<=start<=end<=len(data) or not 1<=category<=cols or category in values or len(set(values))!=len(values) or any(not 1<=j<=cols for j in values):stop('office_chart_range_invalid')
            if start!=2:stop('office_chart_header_range_required')
            c=LineChart() if kind=='line' else BarChart()
            if kind=='bar':c.type='bar'
            c.title=text(q.get('title',''),120);c.width=22;c.height=12
            for j in values:c.add_data(Reference(ws,min_col=j,min_row=1,max_row=end),titles_from_data=True)
            c.set_categories(Reference(ws,min_col=category,min_row=start,max_row=end));ws.add_chart(c,get_column_letter(min(cols+2,32))+str(2+ci*26))
    out=io.BytesIO();book.save(out);return out.getvalue()
def build(spec):
    """Build plain editable Office, using bounded owner supplied DTO, no IO except
    package-internal templates and final memory buffer."""
    try:canonical=json.dumps(spec,ensure_ascii=True,allow_nan=False,separators=(',',':'),sort_keys=True)
    except (ValueError,TypeError,RecursionError):stop('office_spec_invalid')
    if len(canonical)>MAX_SPEC:stop('office_spec_too_large')
    fmt,name,safe,font,colors=spec_info(spec)
    result={'docx':make_docx,'pptx':make_pptx,'xlsx':make_xlsx}[fmt](spec,name,font,colors)
    if not 0<len(result)<=MAX_OUTPUT:stop('office_output_limit')
    import zipfile
    with zipfile.ZipFile(io.BytesIO(result)) as z:
        if z.testzip() is not None:stop('office_output_corrupt')
    return result
def handle(db,q):
    action=q.get('action')
    if action=='catalog':return {'formats':dependency_status(),'fonts':sorted(FONTS),'palettes':list(PALETTES),'maxSpec':MAX_SPEC,'maxOutput':MAX_OUTPUT}
    if action!='compose':stop('unknown_action')
    valid(q,'op action requestId confirm spec')
    if q.get('confirm')!='create-editable-local-office':stop('confirmation_required')
    try:i=str(UUID(str(q.get('requestId'))))
    except (TypeError,ValueError):stop('invalid_request_id')
    try:sig=hashlib.sha256(json.dumps(q.get('spec'),sort_keys=True,ensure_ascii=True,allow_nan=False,separators=(',',':')).encode()).hexdigest()
    except (ValueError,TypeError,RecursionError):stop('office_spec_invalid')
    key='office-author:'+i
    prior=db.execute('SELECT v FROM rt_state WHERE k=?',(key,)).fetchone()
    if prior:
        old=json.loads(prior[0])
        if old['specDigest']!=sig:stop('request_conflict')
        return old['result']
    spec=q.get('spec')
    fmt,_,name,_,_=spec_info(spec);result=build(spec);digest=hashlib.sha256(result).hexdigest();ref='doc:authored:'+digest
    if not asset(db,{'action':'stat','ref':ref}):
        for off in range(0,len(result),PART):
            asset(db,{'action':'put','ref':ref,'digest':digest,'size':len(result),'mime':'application/octet-stream','part':off//PART,'data':base64.b64encode(result[off:off+PART]).decode('ascii')},private=True)
        asset(db,{'action':'finish','ref':ref,'digest':digest},private=True)
    receipt={'artifact':{'ref':ref,'digest':digest,'size':len(result),'parts':(len(result)+PART-1)//PART,'mime':MIME[fmt],'name':name,'format':fmt},'localOnly':True}
    with db:db.execute('INSERT INTO rt_state VALUES(?,?)',(key,json.dumps({'specDigest':sig,'result':receipt})))
    return receipt
