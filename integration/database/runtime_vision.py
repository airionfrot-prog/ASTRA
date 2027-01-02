"""Owner-selected exact image sources for the official DSH attachment service.
No arbitrary file paths, private aliases, automatic vision fallback or agent access.
"""
import base64,hashlib,re
from core.application.runtime_entities import stop,txt,native,sensitive,integer
from core.application.runtime_evidence import asset_visible
from core.application.runtime_exclusion import criteria
MAX=4*1024*1024;MAX_TOTAL=6*1024*1024;MIMES={'image/png','image/jpeg','image/webp'}
def source(db,i):
    i=txt(i,180,True);d=native(db,i)
    if not d or sensitive(db,i) or d['kind'] not in ('Photo','Artifact','File','FileVersion','Source'):stop('vision_source_unavailable')
    ref=d['meta'].get('photoRef') or d['meta'].get('assetRef')
    if not isinstance(ref,str) or not re.fullmatch(r'(?:media|doc|cache|ppt):[a-zA-Z0-9._:-]{1,180}',ref) or not asset_visible(db,ref):stop('vision_source_unavailable')
    # Photo markers use photoRef; prohibit any private/deleted alias, not only assetRef.
    checked=db.execute("SELECT id FROM rt_entity WHERE json_extract(meta,'$.photoRef')=?",(ref,)).fetchall()
    if any(sensitive(db,x[0]) or not native(db,x[0]) for x in checked):stop('vision_source_unavailable')
    row=db.execute('SELECT digest,size,mime,parts FROM astrid_assets WHERE ref=? AND ready=1',(ref,)).fetchone()
    if not row or row[2] not in MIMES or not 1<=row[1]<=MAX:stop('vision_asset_unavailable')
    return d,ref,row

def preview(db,q):
    ids=q.get('sourceIds')
    if not isinstance(ids,list) or not 1<=len(ids)<=3 or any(not isinstance(i,str) for i in ids) or len(set(ids))!=len(ids):stop('invalid_vision_sources')
    rows=[];total=0
    for i in ids:
        d,ref,(digest,size,mime,parts)=source(db,i);total+=size
        rows.append(dict(sourceId=i,revision=d['revision'],digest=digest,size=size,mime=mime,title=d['title']))
    if total>MAX_TOTAL:stop('vision_size_limit')
    return {'images':rows,'totalBytes':total,'privateIncluded':False,'requiresOwnerConsent':True,'durableHarnessCopy':True}

def selected(db,q,with_bytes=False):
    images=q.get('images')
    if not isinstance(images,list) or not 1<=len(images)<=3 or any(not isinstance(x,dict) or set(x)!={'sourceId','revision','digest'} for x in images):stop('invalid_vision_sources')
    p=preview(db,{'sourceIds':[i['sourceId'] for i in images]});out=[]
    for x,checked in zip(images,p['images']):
        if x['revision']!=checked['revision'] or x['digest']!=checked['digest']:stop('vision_source_changed')
        if with_bytes:
            _,ref,row=source(db,x['sourceId']);h=hashlib.sha256();b=bytearray();n=0
            for idx,raw in db.execute('SELECT part,bytes FROM astrid_asset_parts WHERE ref=? ORDER BY part',(ref,)):
                if idx!=n:stop('vision_integrity_failed')
                b.extend(raw);h.update(raw);n+=1
                if len(b)>MAX:stop('vision_size_limit')
            if h.hexdigest()!=row[0] or len(b)!=row[1] or n!=row[3]:stop('vision_integrity_failed')
            out.append({**checked,'data':base64.b64encode(b).decode('ascii')})
        else:out.append(checked)
    return {'images':out,'privateIncluded':False}
