"""Owner-armed, bounded local study drafts from current exact source revisions.

Only explicit selected targets. No LLM, audio synthesis, network, automatic task
or material mutation. Persistent draft rows contain source pointers and digests,
not copied transcript/lecture text. Review reconstructs exact current citations.
"""
import hashlib,json,re
from datetime import datetime,timezone,date
from core.application.runtime_entities import stop,txt,integer,flag,native,legacy,save,enc,now,event,link,sensitive,RuntimeProblem,uid
from core.application.runtime_evidence import visible,passages,citation,verify_one

TRACK='study-auto:track:'
DRAFT='study-auto:draft:'
REVIEW='study-auto:review:'
MAX_TRACK=24
MAX_REFS=240
PAGE_SIZE=12
MATERIAL={'File','Source','Artifact','Note','Photo'}
TERMS=re.compile(r'\b(?:термин|понятие|называется|определение|определяется|представляет собой|definition|defined as)\b',re.I)
TASK=re.compile(r'\b(?:домашне[её]\s+задани[ея]|задание|необходимо|нужно)\s+(?:подготовить|сдать|выучить|прочитать|выполнить)|\b(?:домашне[её]\s+задани[ея]|homework|assignment due|к следующему занятию)\b',re.I)
HIGHLIGHT=re.compile(r'\b(?:важно|главное|запомните|обратите внимание|ключевой|important|remember)\b',re.I)
EVENT=re.compile(r'\b(?:консультаци[яию]|экзамен|семинар|зач[её]т|конференци[яию]|встреча)\b',re.I)
PAGE=re.compile(r'\b(?:стр(?:аниц[аеуы]?)?\.?|с\.)\s*(\d{1,5})(?!\d)',re.I)
QUEST=re.compile(r'\?|\b(?:вопрос|объясните|почему|сравните)\b',re.I)
STOPWORDS={'учебная','учебный','общая','общий','основы','практическая','нормальная','прикладная','медицинская','медицина','курс','методы','тема','часть','предмет','научный','лекция','задание','физическая'}

def h(v):return hashlib.sha256(enc(v).encode()).hexdigest()
def getstate(db,key):
    r=db.execute('SELECT v FROM rt_state WHERE k=?',(key,)).fetchone()
    return json.loads(r[0]) if r else None
def putstate(db,key,v):db.execute('INSERT OR REPLACE INTO rt_state VALUES(?,?)',(key,enc(v)))
def target(db,i):
    d=native(db,i) or legacy(db,i)
    return d if d and (d['kind']=='Recording' or d['kind'] in MATERIAL) and not sensitive(db,i) else None

def subject(db,i):
    d=native(db,i) or legacy(db,i)
    return d if d and d['kind']=='Subject' and not sensitive(db,i) else None

def topic(db,i,sid=None):
    if not i:return None
    d=native(db,i) or legacy(db,i)
    return d if d and d['kind']=='Topic' and not sensitive(db,i) and (sid is None or d['meta'].get('subjectId')==sid) else None

def config(db,q):
    i=txt(q.get('targetId'),180,True);d=target(db,i)
    if not d:stop('study_auto_source_unavailable')
    old=getstate(db,TRACK+i);enabled=flag(q.get('enabled',True))
    if q.get('confirm')!='configure-local-study-drafts':stop('confirmation_required')
    ids=q.get('candidateSubjectIds',[])
    if not isinstance(ids,list) or len(ids)>16 or any(not isinstance(x,str) or not subject(db,x) for x in ids) or len(set(ids))!=len(ids):stop('study_auto_subject_invalid')
    if not old and db.execute("SELECT count(*) FROM rt_state WHERE k LIKE 'study-auto:track:%'").fetchone()[0]>=MAX_TRACK:stop('study_auto_track_limit')
    x=dict(targetId=i,mode='recording' if d['kind']=='Recording' else 'material',enabled=enabled,candidateSubjectIds=ids,created=(old or {}).get('created',now()),updated=now(),nextScan=0,lastScan=(old or {}).get('lastScan'),localOnly=True,providerUsed=False)
    putstate(db,TRACK+i,x)
    if not enabled:db.execute('DELETE FROM rt_state WHERE k=?',(DRAFT+i,))
    event(db,'study.auto.configured',i,{'enabled':enabled})
    return {'config':x}

def tags(s):
    out=[]
    for k,rx in [('term',TERMS),('task',TASK),('highlight',HIGHLIGHT),('event',EVENT),('question',QUEST)]:
        if rx.search(s):out.append(k)
    pages=list(dict.fromkeys(int(m.group(1)) for m in PAGE.finditer(s) if int(m.group(1))>0))[:12]
    if pages:out.append('page_mention')
    return out or ['excerpt'],pages

def chunks(s):
    start=0
    while start<len(s):
        end=min(len(s),start+600)
        if end<len(s):
            cut=s.rfind(' ',start+360,end)
            if cut>start:end=cut
        if end>start:yield start,end
        start=end
        while start<len(s) and s[start]==' ':start+=1

def source_rows(db,d):
    if d['kind']=='Recording':
        ids=db.execute("SELECT id FROM rt_entity WHERE kind IN ('TranscriptSegment','Photo') AND deleted=0 AND private=0 AND json_extract(meta,'$.recordingId')=? ORDER BY json_extract(meta,'$.timeMs'),id LIMIT 1001",(d['id'],)).fetchall()
        return [s for (i,) in ids[:1000] if (s:=visible(db,i))],len(ids)>1000
    source=visible(db,d['id'])
    return ([source] if source else []),False

def actual_passages(db,d):
    rows,clipped=passages(db,d)
    # OCR photo is an actual source body with explicit recording/timestamp
    # metadata; citation itself remains a body location to preserve ABI.
    return rows,clipped

def snapshot(db,t):
    d=target(db,t['targetId'])
    if not d:return dict(targetId=t['targetId'],status='source_unavailable',refs=[],truncated=False,localOnly=True)
    sources,clipped=source_rows(db,d);refs=[];class_hits={};subject_words={}
    for sid in t.get('candidateSubjectIds',[]):
        sub=subject(db,sid)
        if sub:subject_words[sid]=set(re.findall(r'[\w-]{4,}',sub['title'].casefold()))-STOPWORDS
    seen=set()
    for s in sources:
        rows,clip=actual_passages(db,s);clipped|=clip
        for loc,body in rows:
            # Transcript and photograph annotations can be time-related, but
            # no page number mentioned in speech is considered a verified page.
            for start,end in chunks(body):
                c=citation(s,loc,body,start,end);rid=c['digest']
                if rid in seen:continue
                if len(refs)>=MAX_REFS:clipped=True;break
                seen.add(rid)
                labels,pages=tags(c['quote'])
                time=s['meta'].get('timeMs') if s['kind'] in ('Photo','TranscriptSegment') and type(s['meta'].get('timeMs')) is int else loc.get('timeMs')
                r={k:v for k,v in c.items() if k!='quote'}
                record=dict(refId=rid,pointer=r,labels=labels,mentionedPages=pages,uncertain=bool(s['meta'].get('uncertain')),timeMs=time,kind=s['kind'])
                refs.append(record)
                if d['kind']!='Recording':
                    words=set(re.findall(r'[\w-]{4,}',c['quote'].casefold()))
                    for sid,terms in subject_words.items():
                        matches=sorted(words&terms)
                        if matches:
                            # no raw text stored; recompute matched words at review
                            z=class_hits.setdefault(sid,{'score':0,'refIds':[]})
                            z['score']+=len(matches)
                            if len(z['refIds'])<4:z['refIds'].append(rid)
            if len(refs)>=MAX_REFS:break
        if len(refs)>=MAX_REFS:break
    if len(refs)>=MAX_REFS:clipped=True
    hits=[{'subjectId':sid,**values} for sid,values in sorted(class_hits.items(),key=lambda x:(-x[1]['score'],x[0]))]
    status='ready' if refs else 'waiting_for_text'
    result=dict(targetId=d['id'],targetRevision=d['revision'],mode=t['mode'],status=status,recordingStatus=d['meta'].get('status') if d['kind']=='Recording' else None,subjectId=d['meta'].get('subjectId'),eventId=d['meta'].get('eventId'),refs=refs,classification=hits,truncated=clipped,localOnly=True,providerUsed=False,interpretationVerified=False)
    result['draftDigest']=h(result)
    return result

def refresh(db,t):
    s=snapshot(db,t);old=getstate(db,DRAFT+t['targetId'])
    if s['status']=='source_unavailable':
        # Revoking visibility stops background processing and clears old draft
        # pointers; accepted objects retain their separate privacy ancestry.
        t.update(enabled=False,lastScan=now(),nextScan=0,lastError='study_auto_source_unavailable');putstate(db,TRACK+t['targetId'],t)
        db.execute('DELETE FROM rt_state WHERE k=?',(DRAFT+t['targetId'],))
        s['draftDigest']=h(s)
        return s,bool(old)
    if 'draftDigest' not in s:s['draftDigest']=h(s)
    changed=not old or old['draftDigest']!=s['draftDigest']
    if changed:
        s['preparedAt']=now();putstate(db,DRAFT+t['targetId'],s)
        if s['status']=='ready':
            event(db,'study.auto.draft',t['targetId'],{'count':len(s['refs']),'truncated':s['truncated']})
    else:s=old
    active=s.get('recordingStatus') in ('capturing','recording','paused')
    t.update(lastScan=now(),nextScan=int(datetime.now(timezone.utc).timestamp())+(5 if active else 30))
    putstate(db,TRACK+t['targetId'],t)
    return s,changed

def evaluate(db):
    due=int(datetime.now(timezone.utc).timestamp())
    query="SELECT v FROM rt_state WHERE k LIKE 'study-auto:track:%' AND json_extract(v,'$.enabled')=1 AND json_extract(v,'$.nextScan')<=? ORDER BY json_extract(v,'$.nextScan'),k LIMIT 1"
    row=db.execute(query,(due,)).fetchone()
    if not row:return None
    if not db.in_transaction:db.execute('BEGIN IMMEDIATE');row=db.execute(query,(due,)).fetchone()
    if not row:return None
    t=json.loads(row[0]);db.execute('SAVEPOINT study_auto_scan')
    try:
        s,change=refresh(db,t);db.execute('RELEASE study_auto_scan')
        return {'targetId':t['targetId'],'status':s['status'],'changed':change} if change else None
    except (RuntimeProblem,ValueError,TypeError):
        db.execute('ROLLBACK TO study_auto_scan');db.execute('RELEASE study_auto_scan')
        t.update(lastScan=now(),nextScan=due+60,lastError='study_auto_scan_failed');putstate(db,TRACK+t['targetId'],t);return None

def restore_citation(db,r):
    p=r['pointer'];d=visible(db,p['sourceId'])
    if not d or d['revision']!=p['revision']:return None
    for loc,body in passages(db,d,p['location'].get('page') if p['location']['kind']=='page' else None)[0]:
        if loc!=p['location']:continue
        start,end=p['start'],p['end']
        if end>len(body):continue
        c=citation(d,loc,body,start,end)
        if c['digest']==p['digest'] and verify_one(db,c)['status']=='verified':return c
    return None

def listing(db,q):
    items=[]
    for (raw,) in db.execute("SELECT v FROM rt_state WHERE k LIKE 'study-auto:track:%' ORDER BY json_extract(v,'$.updated') DESC LIMIT ?",(MAX_TRACK,)):
        t=json.loads(raw);d=target(db,t['targetId'])
        if not d:continue
        if q.get('subjectId') and d['meta'].get('subjectId')!=q['subjectId'] and q['subjectId'] not in t.get('candidateSubjectIds',[]):continue
        s=getstate(db,DRAFT+t['targetId']) or {}
        # A recorded child can be hidden or edited without changing its
        # recording parent. Don't display old reference counts as current.
        stale=bool(s and s.get('targetRevision')!=d['revision'])
        if not stale:
            for r in s.get('refs',[]):
                p=r['pointer'];v=visible(db,p['sourceId'])
                if not v or v['revision']!=p['revision']:
                    stale=True;break
        state='disabled' if not t['enabled'] else 'stale' if stale else s.get('status','not_scanned')
        items.append({**t,'title':d['title'],'kind':d['kind'],'status':state,'preparedAt':s.get('preparedAt'),'count':None if stale else len(s.get('refs',[])),'subjectId':d['meta'].get('subjectId'),'eventId':d['meta'].get('eventId')})
    return {'items':items,'localOnly':True}

def load_current(db,i):
    t=getstate(db,TRACK+i)
    if not t or not t['enabled'] or not target(db,i):stop('study_auto_source_unavailable')
    d=getstate(db,DRAFT+i)
    if not d:stop('study_auto_not_prepared')
    current=snapshot(db,t)
    if current.get('draftDigest')!=d.get('draftDigest'):stop('study_auto_stale_refresh')
    return t,d

def reviewed(db,i,rid):
    row=getstate(db,REVIEW+h([i,rid])) or {}
    return {k:(v if k=='ignored' or native(db,v) else True) for k,v in row.items()}

def preview(db,q):
    i=txt(q.get('targetId'),180,True);t,d=load_current(db,i)
    offset=integer(q.get('offset',0),0,MAX_REFS)
    refs=[]
    for r in d['refs'][offset:offset+PAGE_SIZE]:
        c=restore_citation(db,r)
        if not c:stop('study_auto_stale_refresh')
        refs.append({**{k:v for k,v in r.items() if k!='pointer'},'citation':c,'reviewed':reviewed(db,i,r['refId'])})
    choices=[]
    for x in d.get('classification',[]):
        s=subject(db,x['subjectId'])
        if s:choices.append({**x,'title':s['title'],'heuristic':True})
    base={k:v for k,v in d.items() if k not in ('refs','classification')}
    return {**base,'items':refs,'classification':choices,'total':len(d['refs']),'nextOffset':offset+PAGE_SIZE if offset+PAGE_SIZE<len(d['refs']) else None,'reviewRequired':True}

def review(db,q):
    if q.get('confirm')!='commit-reviewed-study-draft':stop('confirmation_required')
    i=txt(q.get('targetId'),180,True)
    req=txt(q.get('requestId'),256,True);receipt_key='study-auto:receipt:'+h(req);intent=h({k:v for k,v in q.items() if k not in ('op','requestId')});prior=getstate(db,receipt_key)
    if prior:
        if prior['intent']!=intent:stop('request_conflict')
        if not target(db,i):stop('study_auto_source_unavailable')
        if prior.get('entityId'):
            e=native(db,prior['entityId'])
            if not e or prior.get('entityRevision')!=e['revision']:stop('study_auto_already_reviewed')
            return {'entity':e,'reviewed':True,'reused':True,'officialGrade':False}
        return {'ignored':True,'reused':True,'count':prior.get('count',0)}
    t,d=load_current(db,i)
    if q.get('draftDigest')!=d['draftDigest']:stop('study_auto_stale_refresh')
    if db.execute("SELECT count(*) FROM rt_state WHERE k LIKE 'study-auto:receipt:%'").fetchone()[0]>=3000:stop('study_auto_review_limit')
    mode=q.get('choice');refids=q.get('refIds')
    if mode not in ('note','task','term','question','event','classify','ignore') or not isinstance(refids,list) or not 1<=len(refids)<=20 or len(set(refids))!=len(refids):stop('study_auto_selection_invalid')
    idx={r['refId']:r for r in d['refs']};selected=[]
    for rid in refids:
        r=idx.get(rid)
        if not r or not (c:=restore_citation(db,r)):stop('study_auto_stale_refresh')
        v=reviewed(db,i,rid)
        if v.get('ignored') or mode in v:stop('study_auto_already_reviewed')
        selected.append((r,c))
    refrows=[r for r,c in selected];cs=[c for r,c in selected]
    subject_id=q.get('subjectId') or d.get('subjectId')
    if subject_id is not None and not subject(db,subject_id):stop('study_auto_subject_invalid')
    topic_id=q.get('topicId')
    if topic_id is not None and not topic(db,topic_id,subject_id):stop('study_auto_topic_invalid')
    src=target(db,i)
    if mode=='ignore':
        for rid in refids:putstate(db,REVIEW+h([i,rid]),{'ignored':True})
        event(db,'study.auto.dismissed',i,{'count':len(refids)})
        putstate(db,receipt_key,{'intent':intent,'count':len(refids)})
        return {'ignored':True,'count':len(refids)}
    if mode=='classify':
        if t['mode']!='material' or not subject_id or not native(db,i):stop('study_auto_classification_invalid')
        # A human explicitly chooses a subject/topic. No automatic metadata
        # writes, and no fabricated relationship or inferred page.
        m=dict(src['meta'],subjectId=subject_id,studyClassification={'rule':'owner_reviewed_local_excerpt','priorRevision':src['revision'],'citationDigests':[c['digest'] for c in cs],'reviewedAt':now()})
        if topic_id:m['topicId']=topic_id
        title=txt(q.get('title',src['title']),300,True)
        tags_value=q.get('tags')
        if tags_value is not None:
            if not isinstance(tags_value,list) or len(tags_value)>12 or any(not isinstance(v,str) or not 1<=len(v)<=40 for v in tags_value):stop('study_auto_tags_invalid')
            m['tags']=list(dict.fromkeys(tags_value))
        entity=save(db,{**src,'title':title,'meta':m})
        # New source revision deliberately invalidates existing draft.
    else:
        if mode!='note' and (len(cs)!=1 or mode not in refrows[0]['labels']):stop('study_auto_candidate_kind_invalid')
        title=txt(q.get('title'),300,True)
        body='\n\n'.join(c['quote'] for c in cs)
        ids=list(dict.fromkeys([i]+[c['sourceId'] for c in cs]))
        if len(ids)>24:stop('study_auto_selection_invalid')
        m=dict(subjectId=subject_id,topicId=topic_id,eventId=d.get('eventId'),recordingId=i if t['mode']=='recording' else None,sourceId=cs[0]['sourceId'],evidenceSourceIds=ids,citations=cs,autoDraftDigest=d['draftDigest'],reviewed=True,interpretationVerified=False,localOnly=True,status='reviewed')
        if mode=='task':
            m.update(status='open',done=False)
            if q.get('dueDate'):
                try:due=date.fromisoformat(q['dueDate']).isoformat()
                except (TypeError,ValueError):stop('study_auto_deadline_invalid')
                m.update(date=due,due=due)
        if mode=='term':
            phrase=txt(q.get('reference'),350,True)
            if phrase not in cs[0]['quote']:stop('study_auto_reference_not_in_quote')
            m['definition']=phrase
        if mode=='question':
            phrase=txt(q.get('reference'),350,True)
            if phrase not in cs[0]['quote']:stop('study_auto_reference_not_in_quote')
            m.update(answer=phrase,sourceLabel='Точный проверенный отрывок',assessment={'mode':'cloze','reference':phrase,'citation':cs[0]})
        if mode=='event':
            # Real calendar occurrence, explicit human-input fields only. Raw
            # lecture content stays in an independently privacy-sealed Note.
            from core.application.calendar_api import calendar_event_fields
            title,location,description,start,end,a,b,zone,all_day=calendar_event_fields(dict(title=title,start=q.get('start'),end=q.get('end'),timezone=txt(q.get('timezone'),100,True),location=txt(q.get('location',''),200),description='Подтверждённое учебное событие ASTRID'))
            if (datetime.fromisoformat(b)-datetime.fromisoformat(a)).total_seconds()>7*86400:stop('study_auto_event_time_invalid')
            eid=uid();stamp=now()
            db.execute("""INSERT INTO occurrences
                (space_id,id,origin,external_key,recurrence_key,cohort,subject,room,description,start_local,end_local,starts_at,ends_at,tz,all_day,created_at,updated_at,created_by)
                VALUES('demo',?,'manual',?,?,?,?,?,?,?,?,?,?,?,?,?,?,'demo')""",(eid,eid,start+'@'+zone,'',title,location,description,start,end,a,b,zone,all_day,stamp,stamp))
            m.update(calendarOccurrenceId=eid,sourceEventId=d.get('eventId'),eventId=eid,start=start,end=end,timezone=zone,date=start[:10],status='scheduled')
            event(db,'calendar.event.changed',eid,{'source':'owner-reviewed-study-draft'})
        k={'note':'Note','task':'Task','term':'Term','question':'Question','event':'Note'}[mode]
        entity=save(db,dict(kind=k,title=title,body=body,meta=m))
        for sid in ids:
            if native(db,sid):link(db,dict(fromId=sid,toId=entity['id'],kind='study-review'))
    for rid in refids:
        key=REVIEW+h([i,rid]);v=getstate(db,key) or {};v[mode]=entity['id'];putstate(db,key,v)
    putstate(db,receipt_key,{'intent':intent,'entityId':entity['id'],'entityRevision':entity['revision']})
    event(db,'study.auto.reviewed',entity['id'],{'choice':mode,'count':len(cs)})
    return {'entity':entity,'reviewed':True,'officialGrade':False}

def owner(db,q):
    a=q.get('action')
    if a=='study.auto.list':return listing(db,q)
    if a=='study.auto.track':return config(db,q)
    i=txt(q.get('targetId'),180,True)
    if a=='study.auto.untrack':
        if q.get('confirm')!='disable-local-study-drafts':stop('confirmation_required')
        db.execute('DELETE FROM rt_state WHERE k IN (?,?)',(TRACK+i,DRAFT+i));return {'removed':True}
    if a=='study.auto.refresh':
        t=getstate(db,TRACK+i)
        if not t or not t['enabled'] or not target(db,i):stop('study_auto_source_unavailable')
        s,_=refresh(db,t);return {'status':s['status'],'total':len(s['refs']),'draftDigest':s['draftDigest']}
    if a=='study.auto.preview':return preview(db,q)
    if a=='study.auto.review':return review(db,q)
    stop('unknown_action')
