"""Bounded exact-revision editable OOXML operations for ASTRID agent runs.

No arbitrary paths, shell, external services, arbitrary XML, macro, external
relationship or executable formula. Real document libraries edit actual bytes.
An agent result never leaks private package bytes. Read access is either an
already public artifact or a short-lived, explicitly reviewed exact-version
grant with no private ancestry. Changes require the ordinary owner proposal.
"""
from __future__ import annotations
import base64, hashlib, io, json, re, time
from core.application.runtime_entities import stop,txt,integer,native,save,sensitive,inherited_privacy,enc
from core.application.runtime_exclusion import excluded
from core.application.office_author import MIME,MAX_OUTPUT,check_formula,plain_cell,rows,text,valid,number,enum
from core.application.office_handoff import package
from core.application.library import PART

MAX=8*1024*1024
FORMATS=set(MIME)
GRANT_TTL=15*60

def dependencies():
    from core.application.office_author import dependency_status
    return all(dependency_status().values())

def key(i):return 'office-read-grant:'+i

def metadata(db,q):
    i=txt(q.get('id'),180,True);rev=integer(q.get('revision'),1,10**9);digest=txt(q.get('digest'),64,True)
    if not re.fullmatch('[a-f0-9]{64}',digest):stop('office_digest_required')
    f=native(db,i,True)
    if not f or f['kind']!='File':stop('office_source_unavailable')
    m=f['meta'];kind=str(m.get('format') or '').lower()
    if kind not in FORMATS:kind=f['title'].lower().rsplit('.',1)[-1]
    if kind not in FORMATS or not f['title'].lower().endswith('.'+kind):stop('office_source_unavailable')
    if f['revision']!=rev or m.get('sha256',m.get('hash'))!=digest:stop('office_revision_conflict')
    if not isinstance(m.get('assetRef'),str):stop('office_source_unavailable')
    if db.execute('SELECT 1 FROM rt_state WHERE k=?',('forgotten-source:'+i,)).fetchone():stop('office_source_unavailable')
    return f,kind

def shareable(db,f):
    return not excluded(db,f['meta']) and not f['meta'].get('excluded') and not inherited_privacy(db,f['meta']) and not db.execute('SELECT 1 FROM rt_state WHERE k=?',('forgotten-source:'+f['id'],)).fetchone()

def permitted_read(db,f,digest):
    if not shareable(db,f):return False
    if not sensitive(db,f['id']) and native(db,f['id']):return True
    row=db.execute('SELECT v FROM rt_state WHERE k=?',(key(f['id']),)).fetchone()
    if not row:return False
    g=json.loads(row[0]);return g.get('revision')==f['revision'] and g.get('digest')==digest and g.get('expires',0)>=time.time()

def share(db,q):
    f,_=metadata(db,q);digest=q['digest']
    if q.get('enabled') is False:
        if q.get('confirm')!='revoke-exact-office-read':stop('office_read_review_required')
        db.execute('DELETE FROM rt_state WHERE k=?',(key(f['id']),));return {'shared':False}
    if q.get('enabled') is not True or q.get('declaredNonprivate') is not True or q.get('confirm')!='share-reviewed-nonprivate-office-version':stop('office_read_review_required')
    if not shareable(db,f):stop('office_private_ancestry')
    g={'id':f['id'],'revision':f['revision'],'digest':digest,'expires':int(time.time())+GRANT_TTL}
    db.execute('INSERT OR REPLACE INTO rt_state VALUES(?,?)',(key(f['id']),enc(g)))
    return {'shared':True,'revision':f['revision'],'digest':digest,'expires':g['expires']}

def snapshot(db,q,owner=False,reading=False):
    try:f,fmt=metadata(db,q)
    except Exception:
        if reading and not owner:stop('office_source_unavailable')
        raise
    if reading and not owner and not permitted_read(db,f,q['digest']):stop('office_source_unavailable')
    m=f['meta'];ref=m['assetRef']
    row=db.execute('SELECT digest,size,mime,parts,ready FROM astrid_assets WHERE ref=?',(ref,)).fetchone()
    if not row or not row[4] or row[0]!=q['digest'] or not 1<=row[1]<=MAX or row[3]!=(row[1]+PART-1)//PART:stop('office_source_unavailable')
    raw_parts=db.execute('SELECT part,bytes FROM astrid_asset_parts WHERE ref=? ORDER BY part',(ref,)).fetchall()
    if len(raw_parts)!=row[3] or any(i!=n or len(v)!=min(PART,row[1]-n*PART) for n,(i,v) in enumerate(raw_parts)):stop('office_source_unavailable')
    raw=b''.join(v for _,v in raw_parts)
    if len(raw)!=row[1] or hashlib.sha256(raw).hexdigest()!=q['digest']:stop('office_source_digest_mismatch')
    package(raw,fmt)
    return f,fmt,raw

def load(raw,fmt):
    if fmt=='docx':
        from docx import Document
        return Document(io.BytesIO(raw))
    if fmt=='pptx':
        from pptx import Presentation
        return Presentation(io.BytesIO(raw))
    from openpyxl import load_workbook
    return load_workbook(io.BytesIO(raw),keep_links=False,data_only=False)

def bounded(v):
    if v is None or type(v) in (str,int,float,bool):return v[:3000] if isinstance(v,str) else v
    return str(v)[:3000]

def inspect(db,q,owner=False):
    f,fmt,raw=snapshot(db,q,owner,reading=True);doc=load(raw,fmt)
    offset=integer(q.get('offset',0),0,100000);limit=integer(q.get('limit',40),1,100);items=[];n=0;cap=0;room=True
    def add(i):
        nonlocal n,cap,room
        n+=1
        if n>100000:return
        if n<=offset or len(items)>=limit or not room:return
        cost=len(enc(i))
        if cap+cost>48000:
            # At least one bounded row should be returned, never permit a huge
            # spreadsheet/content response to become a model-context dump.
            room=False;return
        items.append(i);cap+=cost
    if fmt=='docx':
        counts={'paragraphs':len(doc.paragraphs),'tables':len(doc.tables)}
        for j,p in enumerate(doc.paragraphs):
            if len(p.runs)>128:continue
            add({'type':'paragraph','index':j,'style':p.style.name,'text':p.text[:3000],'runs':[{'run':k,'text':r.text[:1000],'bold':r.bold,'italic':r.italic} for k,r in enumerate(p.runs[:24])]})
        for j,t in enumerate(doc.tables):
            for r,row in enumerate(t.rows[:100]):
                for c,cell in enumerate(row.cells[:30]):add({'type':'table_cell','table':j,'row':r,'column':c,'text':cell.text[:1000]})
    elif fmt=='pptx':
        counts={'slides':len(doc.slides),'tables':0,'charts':0}
        for j,s in enumerate(doc.slides):
            for k,sh in enumerate(s.shapes):
                if sh.has_chart:
                    counts['charts']+=1;add({'type':'chart','slide':j,'shape':k})
                if sh.has_text_frame:
                    for m,p in enumerate(sh.text_frame.paragraphs[:100]):add({'type':'shape_paragraph','slide':j,'shape':k,'paragraph':m,'text':p.text[:3000],'runs':[{'run':r,'text':x.text[:1000],'bold':x.font.bold,'italic':x.font.italic} for r,x in enumerate(p.runs[:24])]})
                if sh.has_table:
                    counts['tables']+=1;t=sh.table
                    for r in range(min(len(t.rows),100)):
                        for c in range(min(len(t.columns),30)):add({'type':'table_cell','slide':j,'shape':k,'row':r,'column':c,'text':t.cell(r,c).text[:1000]})
    else:
        counts={'sheets':[{'name':s.title,'hidden':s.sheet_state!='visible','charts':len(s._charts),'tables':len(s.tables)} for s in doc.worksheets]}
        for s in doc.worksheets:
            # Hidden sheet contents are not surfaced as ambient agent context.
            if s.sheet_state!='visible' and not owner:continue
            for _,c in sorted(s._cells.items())[:100000]:
                if c.value is not None:add({'type':'cell','sheet':s.title,'cell':c.coordinate,'value':bounded(c.value),'formula':c.data_type=='f','numberFormat':str(c.number_format)[:160]})
    return {'artifactId':f['id'],'revision':f['revision'],'digest':q['digest'],'format':fmt,'items':items,'counts':counts,'offset':offset,'nextOffset':offset+len(items) if offset+len(items)<n and items else None,'truncated':offset+len(items)<n,'untrusted':True,'readOnly':True}

def model_inspect(db,value):
    q={'id':value.get('artifactId'),'revision':value.get('revision'),'digest':value.get('digest')}
    try:f,_=metadata(db,q)
    except Exception:return {'verified':True,'contentUnavailable':True}
    if not permitted_read(db,f,q['digest']):return {'verified':True,'contentUnavailable':True}
    return {**value,'verified':True,'untrusted':True}

def idx(seq,k):
    n=integer(k,0,100000)
    if n>=len(seq):stop('office_target_missing')
    return seq[n]

def no_active_run(r,word=True):
    # Replacing a plain text run preserves its formatting. Refuse structures
    # that include fields, drawings, tabs or embedded objects instead of
    # flattening them silently.
    el=r._r
    if word:
        from docx.oxml.ns import qn
        allowed={qn('w:rPr'),qn('w:t')}
        if any(c.tag not in allowed for c in el):stop('office_complex_run_requires_manual_edit')
    else:
        from lxml.etree import QName
        if any(QName(c).localname not in ('rPr','t') for c in el):stop('office_complex_run_requires_manual_edit')

def set_run(r,expected,value,word=True):
    no_active_run(r,word)
    if r.text!=text(expected,4000):stop('office_edit_expected_mismatch')
    r.text=text(value,4000)

def set_plain_word_cell(c,expected,value):
    if len(c.paragraphs)!=1 or c.tables:stop('office_complex_cell_requires_manual_edit')
    p=c.paragraphs[0]
    if c.text!=text(expected,4000):stop('office_edit_expected_mismatch')
    if len(p.runs)>1:stop('office_complex_cell_requires_manual_edit')
    if p.runs:set_run(p.runs[0],expected,value)
    else:p.add_run(text(value,4000))

def set_plain_slide_cell(c,expected,value):
    if len(c.text_frame.paragraphs)!=1:stop('office_complex_cell_requires_manual_edit')
    p=c.text_frame.paragraphs[0]
    if c.text!=text(expected,4000):stop('office_edit_expected_mismatch')
    if len(p.runs)>1:stop('office_complex_cell_requires_manual_edit')
    if p.runs:set_run(p.runs[0],expected,value,False)
    else:p.add_run().text=text(value,4000)

def changes(a):
    ch=a.get('changes')
    if not isinstance(ch,list) or not 1<=len(ch)<=32:stop('office_changes_limit')
    if len(enc(ch))>96000:stop('office_changes_limit')
    if any(not isinstance(c,dict) or not isinstance(c.get('type'),str) for c in ch):stop('office_change_invalid')
    return ch

def apply_word(doc,c):
    op=c['type']
    if op=='docx.run.set':
        valid(c,'type paragraph run expected text');p=idx(doc.paragraphs,c.get('paragraph'));r=idx(p.runs,c.get('run'));set_run(r,c.get('expected'),c.get('text'))
    elif op=='docx.table.cell.set':
        valid(c,'type table row column expected text');t=idx(doc.tables,c.get('table'));r=idx(t.rows,c.get('row'));cell=idx(r.cells,c.get('column'));set_plain_word_cell(cell,c.get('expected'),c.get('text'))
    elif op=='docx.paragraph.add':
        valid(c,'type text style');doc.add_paragraph(text(c.get('text'),4000,True),style=enum(c.get('style','Normal'),{'Normal','Heading 1','Heading 2','List Bullet','List Number'}))
    elif op=='docx.table.add':
        valid(c,'type rows');data=rows(c.get('rows'),40,8);t=doc.add_table(rows=len(data),cols=len(data[0]));t.style='Table Grid'
        for i,row in enumerate(data):
            for j,v in enumerate(row):t.cell(i,j).text=str(v)
    else:stop('office_change_wrong_format')

def sheet(doc,c):
    name=text(c.get('sheet'),31,True)
    if name not in doc.sheetnames or doc[name].sheet_state!='visible':stop('office_target_missing')
    return doc[name]

def apply_sheet(doc,c):
    from openpyxl.utils.cell import coordinate_from_string,column_index_from_string
    op=c['type'];ws=sheet(doc,c)
    if op=='xlsx.cell.set':
        valid(c,'type sheet cell expected value formula')
        address=text(c.get('cell'),10,True).upper()
        if not re.fullmatch(r'[A-Z]{1,3}[1-9][0-9]{0,4}',address):stop('office_cell_invalid')
        col,row=coordinate_from_string(address)
        if row>5000 or column_index_from_string(col)>100:stop('office_cell_invalid')
        cell=ws[address];expected=c.get('expected')
        if 'expected' not in c or expected is not None and type(expected) not in (str,int,float,bool) or type(cell.value)!=type(expected) or cell.value!=expected:stop('office_edit_expected_mismatch')
        if 'formula' in c:
            if 'value' in c:stop('office_formula_unsupported')
            cell.value=check_formula(c['formula'])
        elif 'value' in c:
            v=c['value'];cell.value=None if v is None else plain_cell(v)
            if isinstance(v,str):cell.data_type='s'
        else:stop('office_change_invalid')
    elif op=='xlsx.chart.add':
        valid(c,'type sheet title kind categoryColumn valueColumns endRow anchor')
        from openpyxl.chart import BarChart,LineChart,Reference
        kind=enum(c.get('kind','column'),{'column','bar','line'});end=integer(c.get('endRow'),2,5000);category=integer(c.get('categoryColumn'),1,100);values=c.get('valueColumns')
        if not isinstance(values,list) or not 1<=len(values)<=5 or any(type(j)is not int or not 1<=j<=100 or j==category for j in values) or len(set(values))!=len(values) or end>ws.max_row or max([category,*values])>ws.max_column:stop('office_chart_range_invalid')
        anchor=text(c.get('anchor','D2'),10,True).upper()
        if not re.fullmatch(r'[A-Z]{1,2}[1-9][0-9]{0,3}',anchor):stop('office_cell_invalid')
        ch=LineChart() if kind=='line' else BarChart()
        if kind=='bar':ch.type='bar'
        ch.title=text(c.get('title',''),120);ch.width=20;ch.height=10
        for j in values:ch.add_data(Reference(ws,min_col=j,min_row=1,max_row=end),titles_from_data=True)
        ch.set_categories(Reference(ws,min_col=category,min_row=2,max_row=end));ws.add_chart(ch,anchor)
    else:stop('office_change_wrong_format')

def apply_slide(doc,c):
    from pptx.util import Inches,Pt
    op=c['type']
    if op=='pptx.run.set':
        valid(c,'type slide shape paragraph run expected text');s=idx(doc.slides,c.get('slide'));sh=idx(s.shapes,c.get('shape'))
        if not sh.has_text_frame:stop('office_target_missing')
        p=idx(sh.text_frame.paragraphs,c.get('paragraph'));r=idx(p.runs,c.get('run'));set_run(r,c.get('expected'),c.get('text'),False)
    elif op=='pptx.table.cell.set':
        valid(c,'type slide shape row column expected text');s=idx(doc.slides,c.get('slide'));sh=idx(s.shapes,c.get('shape'))
        if not sh.has_table:stop('office_target_missing')
        t=sh.table;r=integer(c.get('row'),0,len(t.rows)-1);col=integer(c.get('column'),0,len(t.columns)-1);set_plain_slide_cell(t.cell(r,col),c.get('expected'),c.get('text'))
    elif op=='pptx.slide.add':
        valid(c,'type title text rows');title=text(c.get('title'),160,True);body=text(c.get('text',''),2000);s=doc.slides.add_slide(doc.slide_layouts[6])
        w,h=doc.slide_width,doc.slide_height
        sh=s.shapes.add_textbox(int(w*.07),int(h*.07),int(w*.86),int(h*.13));p=sh.text_frame.paragraphs[0];r=p.add_run();r.text=title;r.font.size=Pt(30);r.font.bold=True
        if body:
            sh=s.shapes.add_textbox(int(w*.07),int(h*.22),int(w*.86),int(h*(.20 if 'rows' in c else .65)));p=sh.text_frame.paragraphs[0];r=p.add_run();r.text=body;r.font.size=Pt(18)
        if 'rows' in c:
            data=rows(c['rows'],8,6);sh=s.shapes.add_table(len(data),len(data[0]),int(w*.07),int(h*.46),int(w*.86),int(h*.43));t=sh.table
            for i,row in enumerate(data):
                for j,v in enumerate(row):t.cell(i,j).text=str(v)
    else:stop('office_change_wrong_format')

def preview(db,a):
    # On owner acceptance, recheck source identity and all proposed edits on a
    # memory-only copy before queuing. No actual asset mutation here.
    f,fmt,raw=snapshot(db,a,owner=True)
    ops=changes(a);doc=load(raw,fmt)
    for c in ops:{'docx':apply_word,'pptx':apply_slide,'xlsx':apply_sheet}[fmt](doc,c)
    buf=io.BytesIO();doc.save(buf);candidate=buf.getvalue()
    if not 1<=len(candidate)<=MAX:stop('office_output_limit')
    package(candidate,fmt)
    return f,fmt,candidate,len(ops)

def apply(db,a,run_id):
    if not run_id:stop('approved_run_required')
    # One locked DB transaction for source stamp, new content-addressed asset,
    # revision receipt and run completion; no nested asset() commit.
    db.execute('BEGIN IMMEDIATE')
    f,fmt,candidate,count=preview(db,a)
    digest=hashlib.sha256(candidate).hexdigest();ref='doc:edited:'+digest;parts=(len(candidate)+PART-1)//PART
    existing=db.execute('SELECT digest,size,parts,ready FROM astrid_assets WHERE ref=?',(ref,)).fetchone()
    if existing:
        if existing!=(digest,len(candidate),parts,1):stop('office_asset_conflict')
        stored=b''.join(r[0] for r in db.execute('SELECT bytes FROM astrid_asset_parts WHERE ref=? ORDER BY part',(ref,)))
        if stored!=candidate:stop('office_asset_conflict')
    else:
        db.execute('INSERT INTO astrid_assets(ref,digest,mime,size,parts,ready) VALUES(?,?,?,?,?,1)',(ref,digest,'application/octet-stream',len(candidate),parts))
        for n in range(parts):db.execute('INSERT INTO astrid_asset_parts VALUES(?,?,?)',(ref,n,candidate[n*PART:(n+1)*PART]))
    # Preserve source ACL/provenance; generated edits stay closed until owner
    # reviews the new exact version. All historical asset refs remain.
    m={**f['meta'],'assetRef':ref,'sha256':digest,'hash':digest,'size':len(candidate),'bytes':len(candidate),'format':fmt,'mime':MIME[fmt],'officeEditRunId':run_id,'officeBaseRevision':f['revision'],'officeBaseDigest':a['digest']}
    out=save(db,{**f,'meta':m,'private':True})
    db.execute('DELETE FROM rt_state WHERE k=?',(key(f['id']),))
    return {'artifactId':out['id'],'revision':out['revision'],'digest':digest,'size':len(candidate),'format':fmt,'private':True,'ownerOnly':True,'appliedChanges':count,'artifact':{'ref':ref,'digest':digest,'size':len(candidate),'parts':parts,'mime':MIME[fmt],'name':out['title'],'format':fmt}}
