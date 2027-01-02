"""Bounded extractive evidence from exact visible source revisions.

Quotes are copied from the normalized stored source/passage, not generated.
A valid citation proves the cited bytes/characters and location, not the
truth, correctness, or sufficiency of a model's interpretation.
"""
from __future__ import annotations
import hashlib,re,unicodedata
from core.application.runtime_entities import stop,txt,integer,enc,native,legacy,sensitive
MAX_SOURCES=8
MAX_PASSAGES=360
MAX_QUOTE=600
MAX_CITATIONS=24
FIELDS={'sourceId','revision','location','passageDigest','start','end','quote','digest'}
KINDS={'Source','File','FileVersion','Note','TranscriptSegment','Transcript','Artifact','Photo','Question','Term'}
def norm(value):
    return ' '.join(unicodedata.normalize('NFC',str(value)).split())
def h(s):return hashlib.sha256(s.encode('utf8')).hexdigest()
def visible(db,i):
    i=txt(i,180,True)
    if sensitive(db,i):return None
    d=native(db,i) or legacy(db,i)
    return d if d and d['kind'] in KINDS else None

def asset_visible(db,ref):
    # A second public alias must not resurrect indexed original bytes after
    # their owner hides/excludes an earlier link to the same asset.
    from core.application.runtime_exclusion import criteria
    if db.execute('SELECT 1 FROM rt_state WHERE k=?',('forgotten-asset:'+h(ref),)).fetchone():return False
    n=db.execute("SELECT 1 FROM rt_entity WHERE json_extract(meta,'$.assetRef')=? AND (private=1 OR deleted=1 OR NOT ("+criteria(db,'meta')+")) LIMIT 1",(ref,)).fetchone()
    if n:return False
    return not bool(db.execute("SELECT 1 FROM astrid_library_all a JOIN astrid_objects o ON a.oid=o.oid WHERE a.media_key=? AND (a.status NOT IN ('active','done') OR coalesce(json_extract(o.payload,'$.private'),0)=1 OR coalesce(json_extract(o.payload,'$.excluded'),0)=1 OR NOT ("+criteria(db,'o.payload')+")) LIMIT 1",(ref.removeprefix('media:'),)).fetchone())

def passages(db,d,page=None):
    """Only direct source contents; do not walk arbitrary linked documents."""
    m=d.get('meta',{});body=norm(d.get('body',''))
    ref=m.get('assetRef')
    rows=[];clipped=False
    if isinstance(ref,str) and asset_visible(db,ref):
        ready=db.execute('SELECT ready,mime FROM astrid_assets WHERE ref=?',(ref,)).fetchone()
        if ready and ready[0]:
            args=[ref]
            sql='SELECT location,content FROM astrid_passages WHERE origin=?'
            if page is not None:sql+=' AND location=?';args.append('Страница '+str(page))
            sql+=' ORDER BY rowid LIMIT ?';args.append(MAX_PASSAGES+1)
            raw=db.execute(sql,args).fetchall();clipped=len(raw)>MAX_PASSAGES
            for loc,text in raw[:MAX_PASSAGES]:
                # Extracted PDF passages use the library's verified page labels.
                hit=re.fullmatch(r'Страница ([1-9][0-9]{0,6})',loc)
                if hit:rows.append(({'kind':'page','page':int(hit.group(1))},norm(text)))
    if d.get('origin') and not rows and page is not None:
        # Legacy file indexes link actual object ID to its known media key.
        row=db.execute("SELECT oid,media_key FROM astrid_library_all WHERE object_id=? AND status IN ('active','done') LIMIT 1",(d['id'],)).fetchone()
        if row:
            origins=['obj:'+str(row[0])]
            if row[1] and asset_visible(db,'media:'+row[1]):origins.append('media:'+row[1])
            placeholders=','.join('?' for _ in origins)
            raw=db.execute('SELECT location,content FROM astrid_passages WHERE origin IN ('+placeholders+') AND location=? ORDER BY rowid LIMIT ?',(*origins,'Страница '+str(page),MAX_PASSAGES+1)).fetchall()
            clipped|=len(raw)>MAX_PASSAGES
            rows += [({'kind':'page','page':page},norm(content)) for _,content in raw[:MAX_PASSAGES]]
    if body and (page is None or m.get('page')==page):
        loc={'kind':'body'}
        if type(m.get('page')) is int and m['page']>0:loc['declaredPage']=m['page']
        if d['kind']=='TranscriptSegment' and type(m.get('timeMs')) is int:
            loc={'kind':'time','timeMs':m['timeMs']}
            if type(m.get('endMs')) is int:loc['endMs']=m['endMs']
        rows.append((loc,body[:120000]));clipped|=len(body)>120000
    # Owner-reviewed answer/definition can be a cited field but is never
    # promoted to an independently authoritative medical/academic fact.
    if page is None:
        for key in ('answer','definition'):
            value=m.get(key)
            if isinstance(value,str) and value.strip() and len(value)<=120000:
                rows.append(({'kind':'field','field':key},norm(value)))
    return [(loc,v) for loc,v in rows if v],clipped
def citation(d,loc,s,start,end):
    c=dict(sourceId=d['id'],revision=d['revision'],location=loc,passageDigest=h(s),start=start,end=end,quote=s[start:end])
    return {**c,'digest':h(enc(c))}
def extract(db,q):
    ids=q.get('sourceIds');query=txt(q.get('query',''),500);limit=integer(q.get('limit',8),1,16);page=q.get('page')
    if not isinstance(ids,list) or not 1<=len(ids)<=MAX_SOURCES or any(not isinstance(i,str) or not 1<=len(i)<=180 for i in ids) or len(set(ids))!=len(ids):stop('invalid_sources')
    if page is not None:integer(page,1,1000000)
    words=list(dict.fromkeys(re.findall(r'[\w-]{2,}',norm(query).casefold())))[:16]
    candidates=[];unavailable=[];truncated=False
    for i in ids:
        d=visible(db,i)
        if not d:unavailable.append(i);continue
        rows,clip=passages(db,d,page);truncated|=clip
        for loc,s in rows:
            # Search in the original normalized string with Unicode-safe
            # regex; casefold length changes must never corrupt quote offsets.
            hits=[]
            for w in words:
                hit=re.search(re.escape(w),s,re.IGNORECASE)
                if hit:hits.append(hit.start())
            if words and not hits:continue
            start=max(0,(min(hits) if hits else 0)-120)
            if start>0:
                cut=s.find(' ',start,min(start+80,len(s)))
                if cut>=0:start=cut+1
            end=min(len(s),start+MAX_QUOTE)
            if end<len(s):
                cut=s.rfind(' ',max(start+200,end-80),end)
                if cut>start:end=cut
            if end<=start:continue
            candidates.append((len(hits),citation(d,loc,s,start,end),d['title']))
    candidates.sort(key=lambda x:(-x[0],x[1]['sourceId'],enc(x[1]['location']),x[1]['start']))
    items=[];seen=set()
    for score,c,title in candidates:
        if c['digest'] in seen:continue
        if len(items)>=limit:truncated=True;break
        seen.add(c['digest']);items.append({'citation':c,'title':title,'matchedTerms':score})
    return dict(items=items,unavailable=unavailable,truncated=truncated,mode='extractive',untrusted=True,
                interpretationVerified=False)
def verify_one(db,c):
    if not isinstance(c,dict) or set(c)!=FIELDS:return {'status':'invalid'}
    try:
        i=txt(c['sourceId'],180,True);rev=integer(c['revision'],1,2**53-1);start=integer(c['start'],0,120000);end=integer(c['end'],start+1,120000)
        quote=txt(c['quote'],MAX_QUOTE,True);digest=txt(c['digest'],64,True);pd=txt(c['passageDigest'],64,True)
        loc=c['location']
        if not isinstance(loc,dict) or loc.get('kind') not in ('body','page','time','field') or not re.fullmatch('[a-f0-9]{64}',digest) or not re.fullmatch('[a-f0-9]{64}',pd):return {'status':'invalid'}
        if h(enc({k:v for k,v in c.items() if k!='digest'}))!=digest:return {'status':'mismatch','sourceId':i}
        d=visible(db,i)
        if not d:return {'status':'unavailable','sourceId':i}
        if d['revision']!=rev:return {'status':'stale','sourceId':i}
        rows,_=passages(db,d,loc.get('page') if loc['kind']=='page' else None)
        for actual,s in rows:
            if actual==loc and h(s)==pd and s[start:end]==quote and end-start==len(quote):
                return dict(status='verified',sourceId=i,revision=rev,location=loc,digest=digest)
        return {'status':'mismatch','sourceId':i}
    except (ValueError,TypeError,KeyError):return {'status':'invalid'}
def checks(db,q):
    cs=q.get('citations')
    if not isinstance(cs,list) or not 1<=len(cs)<=MAX_CITATIONS:stop('invalid_citations')
    items=[verify_one(db,c) for c in cs]
    return dict(items=items,allVerified=all(x['status']=='verified' for x in items),interpretationVerified=False,
                mode='exact_source_location',untrusted=True)
def compose(db,q):
    """Prepare a cited outline, no invented claims, labels or silent grading."""
    title=txt(q.get('title'),200,True);cs=q.get('citations');ver=checks(db,q)
    if not ver['allVerified']:return dict(**ver,ready=False,sections=[])
    groups=[]
    for c in cs:
        d=visible(db,c['sourceId']);loc=c['location']
        name=d['title']
        if loc['kind']=='page':name+=' · с. '+str(loc['page'])
        if loc['kind']=='time':name+=' · '+str(loc['timeMs'])+' мс'
        if loc['kind']=='field':name+=' · сохранённый эталон'
        groups.append({'heading':name,'quote':c['quote'],'citation':c})
    return dict(**ver,ready=True,title=title,sections=groups,requiresReview=True)
def model_result(db,tool,value):
    """Run result reads remain safe after source edits, exclusions or forgetting."""
    if tool=='source.extract':
        items=[x for x in value.get('items',[]) if verify_one(db,x.get('citation'))['status']=='verified']
        return dict(items=items,mode='extractive',verified=True,untrusted=True,contentUnavailable=len(items)!=len(value.get('items',[])),interpretationVerified=False)
    if tool=='source.compose':
        cs=[s['citation'] for s in value.get('sections',[]) if isinstance(s,dict) and 'citation' in s]
        if cs and all(verify_one(db,c)['status']=='verified' for c in cs):return {**value,'verified':True,'untrusted':True}
        return dict(verified=False,contentUnavailable=True,interpretationVerified=False)
    cs=value.get('_citations')
    if isinstance(cs,list) and cs:return {**checks(db,{'citations':cs}),'verified':True}
    return dict(verified=False,contentUnavailable=True,interpretationVerified=False,reason='rerun_verification')
