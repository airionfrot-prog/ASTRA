"""Shared file storage and retrieval for the desktop profile. All identifiers are logical keys."""
import base64
import hashlib
import json
import re
import sqlite3

PART=768*1024
MAX=128*1024*1024
IMAGE_MAX=16*1024*1024
IMAGE_FORMATS={"image/png":"PNG","image/jpeg":"JPEG","image/webp":"WEBP"}

def passages(text):
    pos=0
    while pos<len(text):
        end=min(len(text),pos+1100)
        if end<len(text):
            split=max(text.rfind('\n',pos+650,end),text.rfind(' ',pos+650,end))
            if split>pos:
                end=split
        yield pos,text[pos:end]
        if end>=len(text): break
        pos=end-120

def index_record(db,oid,revision,payload,status):
    key='obj:'+str(oid)
    db.execute('DELETE FROM astrid_passages WHERE origin=?',(key,))
    if status in ('active','done'):
        r=json.loads(payload)
        from core.application.runtime_exclusion import excluded
        if r.get('private') or r.get('excluded') or excluded(db,r):
            db.execute('INSERT OR REPLACE INTO astrid_index_state VALUES(?,?)',(oid,revision));return
        title=r.get('name') or r.get('collection') or r.get('type') or ''
        text=r.get('text','')
        course=db.execute('SELECT title FROM astrid_courses WHERE id=?',(r.get('course'),)).fetchone()
        meta=' '.join(str(v) for v in (course[0] if course else '',r.get('date'),r.get('project'),r.get('la'),r.get('ru'),r.get('en')) if v)
        if r.get('academic')=='progress':
            text+='\nОценки: '+', '.join(map(str,r.get('grades',[])))+'\nПопыток: '+str(len(r.get('tests',[])))
        if r.get('tool')==9:
            for field,label in (('transcript','Расшифровка'),('audioOutline','Конспект')):
                content=r.get(field,'')
                if not isinstance(content,str):continue
                for block in re.split(r'(?m)(?=^[0-9]{2,}:[0-9]{2}:[0-9]{2})',content):
                    mark=re.match(r'[0-9]{2,}:[0-9]{2}:[0-9]{2}',block)
                    for pos,excerpt in passages(block.strip()):
                        location=label+' · '+(mark[0] if mark else 'фрагмент '+str(pos+1))
                        db.execute('INSERT INTO astrid_passages VALUES(?,?,?,?)',(key,location,title,excerpt))
        slides=r.get('tool')==1
        for n,body in enumerate(text.split('\n---\n') if slides else [text],1):
            if slides and isinstance(r.get('notes'),list) and len(r['notes'])>=n:
                body+='\n'+str(r['notes'][n-1] or '')
            for start,s in passages(body or title or meta):
                loc='Слайд '+str(n) if slides else 'Символ '+str(start+1)
                db.execute('INSERT INTO astrid_passages VALUES(?,?,?,?)',(key,loc,str(title)+' '+meta,s))
    db.execute('INSERT OR REPLACE INTO astrid_index_state VALUES(?,?)',(oid,revision))

def catch_up(db,transaction=True):
    rows=db.execute("""SELECT o.oid,o.revision,o.payload,o.status FROM astrid_objects o
        LEFT JOIN astrid_index_state i ON i.oid=o.oid
        WHERE o.stream NOT IN ('widgets','navigation') AND (i.revision IS NULL OR i.revision!=o.revision)""").fetchall()
    if rows:
        from contextlib import nullcontext
        with (db if transaction else nullcontext()):
            if not transaction and not db.in_transaction:raise RuntimeError('transaction_required')
            for row in rows:index_record(db,*row)

def folder_paths(db):
    from core.application.universe import snapshot
    folders = snapshot(db,'library')['data']
    by_id = {r['id']:r for r in folders}
    paths = {}
    for folder in folders:
        names = []
        current = folder
        while current:
            names.append(current['name'])
            current = by_id.get(current['parent'])
        paths[folder['id']] = list(reversed(names))
    return paths


def folder_scope(db,req):
    key=req.get('folderId')
    if key is None:
        return None
    if key=='':
        return ['']
    paths=folder_paths(db)
    if not isinstance(key,str) or key not in paths:
        raise ValueError('not_found')
    base=paths[key]
    return [k for k,p in paths.items() if p[:len(base)]==base]


def folders(db,req):
    from core.application.universe import snapshot,sync
    from uuid import uuid4
    snap=snapshot(db,'library')
    rows=snap['data']
    if 'path' in req:
        path=req['path']
        if not isinstance(path,list) or not 1<=len(path)<=24:
            raise ValueError('invalid')
        parent=''
        created=[]
        for part in path:
            if not isinstance(part,str) or not 1<=len(part.strip())<=100:
                raise ValueError('invalid')
            name=part.strip()
            row=next((x for x in rows if x['parent']==parent and x['name'].casefold()==name.casefold()),None)
            if row is None:
                row=dict(id=str(uuid4()),name=name,parent=parent)
                rows.append(row)
                created.append(row['id'])
            from core.application.runtime_exclusion import excluded
            if excluded(db,{'folderId':row['id']}) or excluded(db,{'folderId':parent}):raise ValueError('not_found')
            parent=row['id']
        if created:
            sync(db,{'library':dict(rev=snap['rev'],data=rows)})
        return dict(folderId=parent,path=folder_paths(db)[parent],created=created)
    offset=req.get('offset',0)
    if type(offset)!=int or offset<0:
        raise ValueError('invalid')
    paths=folder_paths(db)
    from core.application.runtime_exclusion import excluded,criteria
    ordered=sorted((i for i in paths if not excluded(db,{'folderId':i})),key=paths.get)
    projects=[row[0] for row in db.execute("""SELECT DISTINCT json_extract(payload,'$.project') AS p
        FROM astrid_objects WHERE status IN ('active','done') AND p IS NOT NULL AND p!='' AND coalesce(json_extract(payload,'$.private'),0)=0 AND coalesce(json_extract(payload,'$.excluded'),0)=0 AND """+criteria(db,'payload')+' ORDER BY p')]
    return dict(folders=[dict(folderId=k,path=paths[k]) for k in ordered[offset:offset+60]],
                projects=projects[offset:offset+60],nextOffset=offset+60 if max(len(paths),len(projects))>offset+60 else None)


def retrieve(db,req):
    scope=req.get('space','all')
    if scope not in ('all','study','workspace','memory','organizer'): raise ValueError('scope')
    tokens=list(dict.fromkeys(re.findall(r'[^\W_]+',str(req.get('query','')).lower())))[:12]
    if not tokens:return []
    words=['"'+(t[:-2] if len(t)>=7 and re.fullmatch('[а-яё]+',t) else t)+'"*' for t in tokens]
    folders=folder_scope(db,req)
    project=req.get('project')
    paths=folder_paths(db)
    hits=[]
    seen=set()
    from core.application.runtime_exclusion import criteria
    for join in (' AND ',' OR '):
        rows=db.execute(f"""SELECT a.space,a.object_id,a.title,a.revision,a.subject,p.location,p.content,p.origin,
            a.stream,a.status,a.collection,coalesce(json_extract(o.payload,'$.folderId'),''),json_extract(o.payload,'$.project')
            FROM astrid_passages p JOIN astrid_library_all a
            ON p.origin='obj:'||a.oid OR p.origin='media:'||a.media_key
            JOIN astrid_objects o ON o.oid=a.oid
            WHERE coalesce(json_extract(o.payload,'$.private'),0)=0 AND coalesce(json_extract(o.payload,'$.excluded'),0)=0 AND {criteria(db,'o.payload')} AND astrid_passages MATCH ? AND (?='all' OR a.space=? OR (?='memory' AND a.stream='memory') OR (?='study' AND a.stream='workspace' AND a.subject IS NOT NULL))
            AND (? IS NULL OR a.subject=?) AND (?='all' OR a.status=?)
            AND (? IS NULL OR coalesce(json_extract(o.payload,'$.folderId'),'') IN (SELECT value FROM json_each(?)))
            AND (? IS NULL OR json_extract(o.payload,'$.project')=?)
            ORDER BY bm25(astrid_passages,0,0,1.0,2.0),a.modified DESC LIMIT 50""",
            ('content : ('+join.join(words)+')',scope,scope,scope,scope,req.get('course'),req.get('course'),req.get('state','all'),req.get('state','all'),req.get('folderId'),json.dumps(folders),project,project))
        for space,oid,title,rev,course,loc,body,origin,stream,status,collection,folder,project_name in rows:
            key=(origin,loc,body[:64])
            if key in seen or sum(x[0]==origin for x in seen)>=3:continue
            seen.add(key)
            hits.append(dict(space=space,id=oid,revision=rev,title=title or collection or 'Запись',course=course,
                             folderId=folder,path=paths.get(folder,[]),project=project_name,location=loc,excerpt=body,match='all' if join==' AND ' else 'partial',status=status))
            if len(hits)>=6:return hits
        if hits or len(words)==1:break
    return hits

def pdf_index(db,ref):
    import io
    from pypdf import PdfReader
    buf=io.BytesIO()
    for row in db.execute('SELECT bytes FROM astrid_asset_parts WHERE ref=? ORDER BY part',(ref,)):
        buf.write(row[0])
    buf.seek(0)
    pdf=PdfReader(buf,strict=False)
    if pdf.is_encrypted:return -1
    count=0
    for i,page in enumerate(pdf.pages):
        if i>=300:break
        text=(page.extract_text() or '')[:60000].strip()
        if not text:continue
        count+=1
        for _,s in passages(text):
            db.execute('INSERT INTO astrid_passages VALUES(?,?,?,?)',(ref,'Страница '+str(i+1),'PDF',s))
    return count

def asset(db,r,private=False):
    ref=r.get('ref','')
    if not isinstance(ref,str) or not re.fullmatch(r'(?:media|doc|cache|ppt):[a-zA-Z0-9._:-]{1,180}',ref):
        raise ValueError('ref')
    op=r.get('action')
    prior=db.execute('SELECT digest,size,mime,parts,ready,indexed_pages FROM astrid_assets WHERE ref=?',(ref,)).fetchone()
    if op=='stat':
        return dict(digest=prior[0],size=prior[1],mime=prior[2],parts=prior[3],indexed=prior[5]) if prior and prior[4] else None
    part=r.get('part')
    if op=='get':
        if not prior or not prior[4] or type(part)!=int or not 0<=part<prior[3]:raise ValueError('not_found')
        data=db.execute('SELECT bytes FROM astrid_asset_parts WHERE ref=? AND part=?',(ref,part)).fetchone()[0]
        return base64.b64encode(data).decode('ascii')
    digest=r.get('digest','')
    if not re.fullmatch('[0-9a-f]{64}',digest):raise ValueError('digest')
    if op=='put':
        size=r.get('size')
        mime=r.get('mime','')
        if type(size)!=int or not 0<size<=MAX or not isinstance(mime,str):raise ValueError('limit')
        if mime not in IMAGE_FORMATS and not re.fullmatch(r'application/(pdf|octet-stream)|audio/[a-zA-Z0-9.+-]{1,42}',mime):raise ValueError('mime')
        if mime in IMAGE_FORMATS and size>IMAGE_MAX:raise ValueError('image_limit')
        parts=(size+PART-1)//PART
        if type(part)!=int or not 0<=part<parts:raise ValueError('part')
        b=base64.b64decode(r['data'],validate=True)
        if len(b)!=min(PART,size-part*PART):raise ValueError('size')
        with db:
            if prior and prior[:4]!=(digest,size,mime,parts):raise ValueError('conflict')
            if prior and prior[4]:return True
            if not prior:db.execute('INSERT INTO astrid_assets(ref,digest,size,mime,parts) VALUES(?,?,?,?,?)',(ref,digest,size,mime,parts))
            db.execute('INSERT OR REPLACE INTO astrid_asset_parts VALUES(?,?,?)',(ref,part,b))
        return True
    if op!='finish' or not prior or prior[0]!=digest:raise ValueError('state')
    if prior[4]:return True
    h=hashlib.sha256()
    image=bytearray() if prior[2] in IMAGE_FORMATS else None
    for row in db.execute('SELECT bytes FROM astrid_asset_parts WHERE ref=? ORDER BY part',(ref,)):
        h.update(row[0])
        if image is not None:image.extend(row[0])
    if h.hexdigest()!=digest:raise ValueError('incomplete')
    if image is not None:
        from io import BytesIO
        try:
            from PIL import Image
        except ImportError as exc:
            raise ValueError('image_decoder_unavailable') from exc
        try:
            with Image.open(BytesIO(image)) as im:
                if im.format!=IMAGE_FORMATS[prior[2]] or im.width*im.height>24_000_000:raise ValueError('image_format_or_size')
                im.verify()
        except (OSError,ValueError,SyntaxError,EOFError,Image.DecompressionBombError) as exc:raise ValueError('invalid_image') from exc
    with db:
        indexed=None
        if prior[2]=='application/pdf' and not private:
            try:indexed=pdf_index(db,ref)
            except Exception:
                db.execute('DELETE FROM astrid_passages WHERE origin=?',(ref,))
                indexed=-1
        db.execute('UPDATE astrid_assets SET ready=1,indexed_pages=? WHERE ref=?',(indexed,ref))
    return True

