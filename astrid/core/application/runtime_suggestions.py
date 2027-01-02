"""Local extractive lecture suggestions and bounded, private-safe notifications.
A phrase marked as a task/term is only a candidate, never a factual definition,
a confirmed deadline, an appointment or an external action. Every saved item
retains its exact timestamped source citation, checked again at acceptance.
"""
import hashlib,json,re
from datetime import datetime,timezone
from core.application.runtime_entities import stop,txt,integer,native,save,link,enc,now,event,sensitive
from core.application.runtime_evidence import visible,passages,citation,verify_one
MAX=60;PREFIX='notification:'
TASK=re.compile(r'\b(?:домашне[её]\s+задани[ея]|к следующему (?:занятию|уроку)|необходимо (?:подготовить|сдать|выучить|прочитать)|(?:подготовить|сдать|выучить|прочитать|выполнить) (?:к |до |задани[ея]|главу|доклад|презентаци)|homework|assignment due|prepare for next)\b',re.I)
TERM=re.compile(r'\b(?:термин|понятие|называется|определение|definition|is defined as)\b',re.I)
IMPORTANT=re.compile(r'\b(?:важно|обратите внимание|главное|запомните|ключевой|итак|подвед[её]м итог|important|remember)\b',re.I)
def digest(x):return hashlib.sha256(enc(x).encode()).hexdigest()
def preview(db,q):
    i=txt(q.get('recordingId'),180,True);r=native(db,i)
    if not r or r['kind']!='Recording' or sensitive(db,i):stop('recording_unavailable')
    rows=db.execute("SELECT id FROM rt_entity WHERE kind='TranscriptSegment' AND deleted=0 AND private=0 AND json_extract(meta,'$.recordingId')=? ORDER BY json_extract(meta,'$.timeMs'),id LIMIT 1001",(i,)).fetchall()
    items=[]; seen=set();truncated=len(rows)>1000;block_anchor=None
    for sid, in rows[:1000]:
        d=visible(db,sid)
        if not d:continue
        for loc,s in passages(db,d)[0]:
            if loc['kind']!='time':continue
            # Determine a quote around explicit markers; one additional block
            # candidate per 5 minutes (source opening, no generated summary).
            choices=[]
            for k,rx,label in [('Task',TASK,'Возможное задание'),('Term',TERM,'Термин из лекции'),('Note',IMPORTANT,'Важный фрагмент')]:
                hit=rx.search(s)
                if hit:choices.append((k,label,hit.start()))
            if block_anchor is None or loc['timeMs']-block_anchor>=300000:
                choices.append(('Note','Начало смыслового блока (приближённо)',0));block_anchor=loc['timeMs']
            for k,label,pos in choices:
                start=max(0,pos-85)
                if start:
                    cut=s.find(' ',start,min(start+50,len(s)))
                    if cut>=0:start=cut+1
                end=min(len(s),start+600)
                if end<len(s):
                    cut=s.rfind(' ',max(start+200,end-80),end)
                    if cut>start:end=cut
                if end<=start:continue
                c=citation(d,loc,s,start,end);key=digest([i,k,label,c['digest']])
                if key in seen:continue
                seen.add(key)
                if len(items)>=MAX:truncated=True;break
                prior=db.execute('SELECT v FROM rt_state WHERE k=?',('suggestion-accepted:'+key,)).fetchone()
                items.append(dict(id=key,kind=k,title=label,body=c['quote'],citation=c,reviewRequired=True,acceptedEntityId=json.loads(prior[0]) if prior else None,uncertain=bool(d['meta'].get('uncertain'))))
    return dict(recordingId=i,revision=r['revision'],items=items,truncated=truncated,mode='extractive',interpretationVerified=False)

def accept(db,q):
    if q.get('confirm')!='save-reviewed-suggestion':stop('confirmation_required')
    p=preview(db,q);i=txt(q.get('id'),64,True);x=next((x for x in p['items'] if x['id']==i),None)
    if not x or verify_one(db,x['citation'])['status']!='verified':stop('stale_suggestion')
    if x['acceptedEntityId']:
        old=native(db,x['acceptedEntityId'],True)
        if old:return {'entity':old,'reused':True}
        stop('suggestion_already_deleted')
    c=x['citation'];d=native(db,c['sourceId']);r=native(db,p['recordingId'])
    if not d or not r:stop('stale_suggestion')
    # Term is quoted, not a medical definition. A task has no inferred due date.
    m=dict(recordingId=r['id'],subjectId=r['meta'].get('subjectId'),eventId=r['meta'].get('eventId'),sourceId=d['id'],evidenceSourceIds=[d['id'],r['id']],citation=c,interpretationVerified=False,reviewed=True,status='open' if x['kind']=='Task' else 'reviewed',suggestionId=i)
    body=x['body'];title=txt((q.get('title') or x['title']),300,True)
    entity=save(db,dict(kind=x['kind'],title=title,body=body,meta=m))
    link(db,dict(fromId=r['id'],toId=entity['id'],kind='suggested-from'));link(db,dict(fromId=d['id'],toId=entity['id'],kind='evidence'))
    db.execute('INSERT INTO rt_state VALUES(?,?)',('suggestion-accepted:'+i,enc(entity['id'])));event(db,'recording.suggestion.accepted',entity['id']);return {'entity':entity,'reused':False}

def notify(db,kind,i,source):
    if not native(db,i) or sensitive(db,i):return False
    key=digest([kind,i,source]);k=PREFIX+key
    if db.execute('SELECT 1 FROM rt_state WHERE k=?',(k,)).fetchone():return False
    v=dict(id=key,kind=kind,entityId=i,created=now(),read=False)
    db.execute('INSERT INTO rt_state VALUES(?,?)',(k,enc(v)));event(db,'notification.created',i,{'kind':kind});return True

def evaluate(db):
    # Latest local event cursor advances even when content is private. Reading
    # actual transcript and accepting suggestions remain explicit owner actions.
    key='notification:cursor';row=db.execute('SELECT v FROM rt_state WHERE k=?',(key,)).fetchone();cursor=int(json.loads(row[0])) if row else 0
    rows=db.execute("""SELECT seq,topic,entity FROM rt_event WHERE seq>? AND (topic IN ('recording.completed','study.series.review') OR
      (topic='entity.saved' AND EXISTS(SELECT 1 FROM rt_entity WHERE id=rt_event.entity AND kind='TranscriptSegment'))) ORDER BY seq LIMIT 50""",(cursor,)).fetchall()
    created=0
    for seq,topic,i in rows:
        cursor=seq
        if topic=='study.series.review' and i:created+=notify(db,'series_review',i,seq);continue
        if not i:continue
        if topic=='entity.saved':
            d=native(db,i)
            if not d or sensitive(db,i):continue
            i=d['meta'].get('recordingId')
        r=native(db,i) if i else None
        if r and r['kind']=='Recording' and r['meta'].get('status')=='stopped' and db.execute("SELECT 1 FROM rt_entity WHERE kind='TranscriptSegment' AND private=0 AND deleted=0 AND json_extract(meta,'$.recordingId')=? LIMIT 1",(i,)).fetchone():
            created+=notify(db,'lecture_review',i,'first-transcript-ready')
    if rows:db.execute('INSERT OR REPLACE INTO rt_state VALUES(?,?)',(key,enc(cursor)))
    return created

def listing(db,q):
    n=integer(q.get('limit',40),1,100);items=[]
    for (raw,) in db.execute("SELECT v FROM rt_state WHERE k LIKE 'notification:%' AND k<>'notification:cursor' ORDER BY json_extract(v,'$.created') DESC LIMIT 300"):
        v=json.loads(raw)
        if native(db,v['entityId']) and not sensitive(db,v['entityId']):items.append(v)
        if len(items)>=n:break
    return {'items':items}

def read(db,q):
    i=txt(q.get('id'),64,True);row=db.execute('SELECT v FROM rt_state WHERE k=?',(PREFIX+i,)).fetchone()
    if not row:stop('notification_not_found')
    v=json.loads(row[0]);v['read']=True;db.execute('UPDATE rt_state SET v=? WHERE k=?',(enc(v),PREFIX+i));return {'item':v}
