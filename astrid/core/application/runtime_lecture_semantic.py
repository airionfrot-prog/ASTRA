"""Owner-selected lecture semantic drafts with exact source packet and citations.
Model claims are not factual proof. No provider is invoked by this Python module;
only the official DSH host can submit the separately reviewed packet.
"""
import hashlib,json,re
from core.application.runtime_entities import stop,txt,integer,native,save,enc,now,event,link,sensitive,uid
from core.application.runtime_evidence import visible,passages,citation,verify_one
MAX=16;MAX_TEXT=10000;PREFIX='semantic:review:'
def h(x):return hashlib.sha256(enc(x).encode()).hexdigest()
def packet(db,q):
    rid=txt(q.get('recordingId'),180,True);r=native(db,rid)
    if not r or r['kind']!='Recording' or sensitive(db,rid):stop('recording_unavailable')
    offset=integer(q.get('offset',0),0,10000)
    rows=db.execute("SELECT id FROM rt_entity WHERE kind='TranscriptSegment' AND deleted=0 AND private=0 AND json_extract(meta,'$.recordingId')=? ORDER BY json_extract(meta,'$.timeMs'),id LIMIT 10001",(rid,)).fetchall()
    all_chunks=[];too_many=len(rows)>10000
    # Build bounded sequential source packets. Each cite is a faithful normalized
    # text fragment, not a model-generated source title or timeline.
    for (sid,) in rows[:10000]:
        d=visible(db,sid)
        if not d:continue
        for loc,s in passages(db,d)[0]:
            if loc['kind']!='time':continue
            start=0
            while start<len(s):
                end=min(len(s),start+600)
                if end<len(s):
                    c=s.rfind(' ',start+400,end)
                    if c>start:end=c
                if end>start:all_chunks.append(citation(d,loc,s,start,end))
                if len(all_chunks)>offset+MAX:too_many=True;break
                start=end
                while start<len(s) and s[start]==' ':start+=1
            if len(all_chunks)>offset+MAX:break
        if len(all_chunks)>offset+MAX:break
    if offset>=len(all_chunks):stop('no_visible_transcript')
    cs=all_chunks[offset:offset+MAX];used=0;selected=[]
    for c in cs:
        if used+len(c['quote'])>MAX_TEXT:break
        selected.append(c);used+=len(c['quote'])
    out=dict(recordingId=rid,recordingRevision=r['revision'],offset=offset,citations=selected,nextOffset=offset+len(selected) if len(all_chunks)>offset+len(selected) or too_many else None,mode='model_review_only',untrusted=True)
    return {**out,'packetDigest':h(out)}
def exact(db,q):
    p=packet(db,q)
    if p['packetDigest']!=q.get('packetDigest'):stop('lecture_packet_changed')
    return p

def current(db,p):
    try:
        checked=packet(db,p)
        return checked['packetDigest']==p['packetDigest']
    except ValueError:return False

def reserve(db,q):
    p=exact(db,q);provider=txt(q.get('provider'),100,True);req=txt(q.get('requestId'),256,True);key='semantic:claim:'+h(req);digest=h([p['packetDigest'],provider]);row=db.execute('SELECT v FROM rt_state WHERE k=?',(key,)).fetchone()
    if row:
        v=json.loads(row[0]);
        if v['digest']!=digest:stop('request_conflict')
        if v.get('state')=='completed':
            draft=db.execute('SELECT v FROM rt_state WHERE k=?',(PREFIX+h(req),)).fetchone()
            if draft:return {'cached':True,'draft':json.loads(draft[0])}
        stop('semantic_attempt_requires_new_request')
    if db.execute("SELECT count(*) FROM rt_state WHERE k LIKE 'semantic:claim:%'").fetchone()[0]>=1000:stop('semantic_draft_limit')
    v=dict(digest=digest,packetDigest=p['packetDigest'],recordingId=p['recordingId'],provider=provider,state='pending',created=now());db.execute('INSERT INTO rt_state VALUES(?,?)',(key,enc(v)));return {'cached':False,'packet':p}
def fail(db,q):
    req=txt(q.get('requestId'),256,True);k='semantic:claim:'+h(req);row=db.execute('SELECT v FROM rt_state WHERE k=?',(k,)).fetchone()
    if not row:return {'recorded':False}
    v=json.loads(row[0]);
    if v.get('state')!='pending':return {'recorded':False}
    v['state']='outcome_unknown_or_failed';v['updated']=now();db.execute('UPDATE rt_state SET v=? WHERE k=?',(enc(v),k));return {'recorded':True}
def store(db,q):
    p=exact(db,q);provider=txt(q.get('provider'),100,True);model=txt(q.get('model'),200,True);req=txt(q.get('requestId'),256,True);key=PREFIX+h(req)
    ck='semantic:claim:'+h(req);claim=db.execute('SELECT v FROM rt_state WHERE k=?',(ck,)).fetchone()
    if not claim:stop('semantic_attempt_not_reserved')
    cv=json.loads(claim[0])
    if cv.get('digest')!=h([p['packetDigest'],provider]) or cv.get('state') not in ('pending','completed'):stop('semantic_attempt_not_reserved')
    raw=q.get('items')
    if not isinstance(raw,list) or not 1<=len(raw)<=16:stop('invalid_semantic_suggestions')
    allowed={c['digest']:c for c in p['citations']};items=[]
    for x in raw:
        if not isinstance(x,dict) or set(x)!={'kind','title','body','citations'} or x['kind'] not in ('Note','Term','Task'):stop('invalid_semantic_suggestions')
        title=txt(x['title'],240,True);body=txt(x['body'],3000,True);refs=x['citations']
        if not isinstance(refs,list) or not 1<=len(refs)<=4 or any(not isinstance(r,str) or r not in allowed for r in refs) or len(set(refs))!=len(refs):stop('invalid_semantic_citations')
        citations=[allowed[i] for i in refs]
        if any(verify_one(db,c)['status']!='verified' for c in citations):stop('lecture_packet_changed')
        items.append(dict(kind=x['kind'],title=title,body=body,citations=citations,id=h([p['packetDigest'],x]),interpretationVerified=False,reviewRequired=True,acceptedEntityId=None))
    if len({x['id'] for x in items})!=len(items):stop('duplicate_semantic_suggestion')
    request=h([p['packetDigest'],provider,model,raw]);old=db.execute('SELECT v FROM rt_state WHERE k=?',(key,)).fetchone()
    if old:
        v=json.loads(old[0]);
        if v['requestDigest']!=request:stop('request_conflict')
        return {'draft':v}
    if db.execute("SELECT count(*) FROM rt_state WHERE k LIKE 'semantic:review:%'").fetchone()[0]>=500:stop('semantic_draft_limit')
    d=dict(id=key.removeprefix(PREFIX),recordingId=p['recordingId'],recordingRevision=p['recordingRevision'],offset=p['offset'],packetDigest=p['packetDigest'],provider=provider,model=model,requestDigest=request,items=items,created=now(),interpretationVerified=False)
    db.execute('INSERT INTO rt_state VALUES(?,?)',(key,enc(d)));cv['state']='completed';cv['updated']=now();db.execute('UPDATE rt_state SET v=? WHERE k=?',(enc(cv),ck));event(db,'recording.semantic.draft',p['recordingId'],{'count':len(items)});return {'draft':d}
def listing(db,q):
    rid=txt(q.get('recordingId'),180,True)
    if not native(db,rid) or sensitive(db,rid):stop('recording_unavailable')
    out=[]
    for (raw,) in db.execute("SELECT v FROM rt_state WHERE k LIKE 'semantic:review:%' AND json_extract(v,'$.recordingId')=? ORDER BY json_extract(v,'$.created') DESC LIMIT 20",(rid,)):
        d=json.loads(raw);ok=current(db,d)
        out.append({**d,'current':True} if ok else {k:d[k] for k in ('id','recordingId','provider','model','created')}|{'current':False,'items':[],'reason':'lecture_source_changed'})
    return {'items':out}
def accept(db,q):
    if q.get('confirm')!='save-reviewed-semantic-candidate':stop('confirmation_required')
    rid=txt(q.get('recordingId'),180,True);did=txt(q.get('draftId'),64,True);iid=txt(q.get('itemId'),64,True);row=db.execute('SELECT v FROM rt_state WHERE k=?',(PREFIX+did,)).fetchone()
    if not row:stop('semantic_draft_not_found')
    d=json.loads(row[0]);x=next((x for x in d['items'] if x['id']==iid),None)
    if d['recordingId']!=rid or not x or not current(db,d) or any(verify_one(db,c)['status']!='verified' for c in x['citations']):stop('lecture_packet_changed')
    if x['acceptedEntityId']:
        existing=native(db,x['acceptedEntityId'],True)
        if existing:return {'entity':existing,'reused':True}
        stop('semantic_suggestion_already_deleted')
    r=native(db,rid);ids=list(dict.fromkeys([rid]+[c['sourceId'] for c in x['citations']]))
    m=dict(recordingId=rid,subjectId=r['meta'].get('subjectId'),eventId=r['meta'].get('eventId'),evidenceSourceIds=ids,citations=x['citations'],provider=d['provider'],model=d['model'],reviewed=True,interpretationVerified=False,status='open' if x['kind']=='Task' else 'reviewed',semanticDraftId=did)
    e=save(db,dict(kind=x['kind'],title=txt(q.get('title',x['title']),300,True),body=txt(q.get('body',x['body']),3000,True),meta=m));link(db,dict(fromId=rid,toId=e['id'],kind='semantic-review'))
    x['acceptedEntityId']=e['id'];db.execute('UPDATE rt_state SET v=? WHERE k=?',(enc(d),PREFIX+did));event(db,'recording.semantic.accepted',e['id']);return {'entity':e,'reused':False}
