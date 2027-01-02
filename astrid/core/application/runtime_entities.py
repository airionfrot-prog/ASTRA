"""ASTRID's typed objects, human-owned context and source-grounded retrieval.
The legacy read-through projection does not copy files. New private items never
enter either FTS index or a model-facing reply. User-visible local snapshots can
be inspected separately; agents cannot opt themselves into private content.
"""
import hashlib, json, math, re, sqlite3, struct
from datetime import datetime, timezone
from uuid import uuid4

KINDS = {n.lower():n for n in ('Event Task Project Goal Subject Topic Recording Transcript TranscriptSegment Note Artifact File FileVersion Term Source Person Conversation AgentRun Proposal Automation Device Memory Relation Permission Exam Grade Photo Bookmark Annotation Question Review Schedule').split()}
MEMORIES=set('episodic semantic procedural associative personal prospective working archival'.split())
SPACES={'companion','memory','organizer','study','workspace','system'}
class RuntimeProblem(ValueError): pass
def stop(code): raise RuntimeProblem(code)
def now(): return datetime.now(timezone.utc).isoformat(timespec='milliseconds')
def enc(v): return json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
def uid(): return str(uuid4())
def txt(v,n=200,required=False):
    if not isinstance(v,str) or len(v)>n or (required and not v.strip()):stop('invalid')
    return v
def integer(v,lo,hi):
    if type(v) is not int or not lo<=v<=hi:stop('invalid')
    return v
def flag(v):
    if type(v) is not bool: stop('invalid')
    return v
def obj(x,limit=32768):
    if not isinstance(x,dict) or len(enc(x).encode())>limit:stop('invalid')
    return x
def kind(x):
    y=KINDS.get(txt(x,40).lower())
    if not y:stop('unknown_kind')
    return y
def event(db,topic,entity=None,data=None):
    db.execute('INSERT INTO rt_event(topic,entity,at,data) VALUES(?,?,?,?)',(topic,entity,now(),enc(data or {})))
def dto(row):
    return {'id':row[0],'kind':row[1],'title':row[2],'body':row[3],'meta':json.loads(row[4]),'private':bool(row[5]),'revision':row[6],'created':row[7],'updated':row[8]}
COL='id,kind,title,body,meta,private,revision,created,updated'
def native(db,i,owner=False):
    from core.application.runtime_exclusion import criteria
    c='1' if owner else criteria(db,'meta')
    r=db.execute('SELECT '+COL+' FROM rt_entity WHERE id=? AND deleted=0 AND (private=0 OR ?) AND '+c,(i,int(owner))).fetchone()
    return dto(r) if r else None
def legacy(db,i):
    if i.startswith('study-'):
        r=db.execute('SELECT id,title FROM astrid_courses WHERE id=? AND NOT archived',(i,)).fetchone()
        if r: return dict(id=r[0],kind='Subject',title=r[1],body='',meta={},private=False,revision=1,origin='study')
    from core.application.runtime_exclusion import criteria
    rows=db.execute("""SELECT object_id,kind,title,body,payload,revision,stream,subject FROM astrid_objects 
     WHERE object_id=? AND status IN ('active','done') AND stream NOT IN ('widgets','navigation')
     AND COALESCE(json_extract(payload,'$.private'),0)=0 AND COALESCE(json_extract(payload,'$.excluded'),0)=0 AND """+criteria(db,'payload')+' LIMIT 2',(i,)).fetchall()
    if len(rows)>1:stop('ambiguous_id')
    if rows:
        a,k,t,b,p,r,s,sub=rows[0];return dict(id=a,kind=KINDS.get(k.lower(),'Artifact'),title=t,body=b,meta={'subjectId':sub},private=False,revision=r,origin=s)
    r=db.execute("""SELECT id,subject,revision,start_local,end_local FROM occurrences WHERE id=? AND deleted_at IS NULL LIMIT 1""",(i,)).fetchone()
    return dict(id=r[0],kind='Event',title=r[1],body='',revision=r[2],meta={'start':r[3],'end':r[4]},private=False,origin='calendar') if r else None
def get(db,i,owner=False):
    i=txt(i,180,True)
    return native(db,i,owner) or legacy(db,i) or stop('not_found')
# Content ancestry, not arbitrary graph edges: linking a private contact or
# project must not silently privatise unrelated documents.
CONTENT_PARENT_FIELDS=('sourceId','recordingId','conversationId','transcriptId','fileId')
def inherited_privacy(db,m):
    many=m.get('evidenceSourceIds',[])
    return any(sensitive(db,i) for i in [m.get(k) for k in CONTENT_PARENT_FIELDS]+(many if isinstance(many,list) else []) if isinstance(i,str) and i)
def seal_descendants(db,parent):
    from core.application.runtime_record_sync import forget as revoke_record_sync
    revoke_record_sync(db,parent)
    branches=' UNION '.join("SELECT e.id FROM rt_entity e JOIN descendants d ON json_extract(e.meta,'$."+k+"')=d.id" for k in CONTENT_PARENT_FIELDS)
    branches+=" UNION SELECT e.id FROM rt_entity e JOIN json_each(e.meta,'$.evidenceSourceIds') j JOIN descendants d ON j.value=d.id WHERE json_type(e.meta,'$.evidenceSourceIds')='array'"
    rows=db.execute("WITH RECURSIVE descendants(id) AS (SELECT ? UNION "+branches+") SELECT e.id FROM descendants d JOIN rt_entity e ON e.id=d.id WHERE e.id<>? AND NOT e.deleted AND NOT e.private",(parent,parent)).fetchall()
    for (i,) in rows:
        revoke_record_sync(db,i)
        db.execute('UPDATE rt_entity SET private=1,revision=revision+1,updated=? WHERE id=?',(now(),i))
        db.execute('DELETE FROM rt_vec WHERE id=?',(i,));db.execute('DELETE FROM rt_fts WHERE id=?',(i,))
        d=native(db,i,True)
        if d['kind']=='Conversation':
            from core.application.runtime_conversation import revoke
            revoke(db,i,all_turns=True)
        db.execute('INSERT INTO rt_version VALUES(?,?,?)',(i,d['revision'],enc(d)))
    return len(rows)
def update_privacy_index(db):
    # v12 development profiles may predate the inheritance rule. This is a
    # local, idempotent data repair on open, not destructive migration.
    if db.execute("SELECT COUNT(*) FROM rt_state WHERE k IN ('maintenance:content-privacy-1','maintenance:content-privacy-2')").fetchone()[0]==2:return
    with db:
        for field in CONTENT_PARENT_FIELDS:
            db.execute("CREATE INDEX IF NOT EXISTS rt_ancestry_"+field+" ON rt_entity(json_extract(meta,'$."+field+"'))")
        for (i,) in db.execute("SELECT id FROM rt_entity WHERE NOT private AND NOT deleted AND json_extract(meta,'$.excluded')=1").fetchall():
            d=native(db,i,True);d['private']=True;save(db,d)
        for (i,) in db.execute("SELECT id FROM rt_entity WHERE private OR deleted").fetchall():seal_descendants(db,i)
        # Repair bounded multi-source references already stored by a compatible
        # producer. A source may be hidden by folder policy or forgotten marker.
        for (i,) in db.execute("SELECT id FROM rt_entity WHERE NOT private AND NOT deleted AND json_type(meta,'$.evidenceSourceIds')='array'").fetchall():
            d=native(db,i,True)
            if inherited_privacy(db,d['meta']):
                # Older metadata may not conform to the new bounded list
                # schema. Preserve its bytes and seal locally; don't block
                # opening an existing profile merely for data repair.
                db.execute('UPDATE rt_entity SET private=1,revision=revision+1,updated=? WHERE id=?',(now(),i))
                db.execute('DELETE FROM rt_fts WHERE id=?',(i,));db.execute('DELETE FROM rt_vec WHERE id=?',(i,))
                current=native(db,i,True)
                if current['kind']=='Conversation':
                    from core.application.runtime_conversation import revoke
                    revoke(db,i,all_turns=True)
                db.execute('INSERT INTO rt_version VALUES(?,?,?)',(i,current['revision'],enc(current)));seal_descendants(db,i)
        db.execute("INSERT OR REPLACE INTO rt_state VALUES('maintenance:content-privacy-1','true')")
        db.execute("INSERT OR REPLACE INTO rt_state VALUES('maintenance:content-privacy-2','true')")
def save(db,e):
    e=obj(e,170000);k=kind(e.get('kind'));title=txt(e.get('title'),300,True);body=txt(e.get('body',''),120000);m=obj(e.get('meta',{}));private=flag(e.get('private',False))
    if 'excluded' in m:flag(m['excluded'])
    if 'evidenceSourceIds' in m:
        many=m['evidenceSourceIds']
        if not isinstance(many,list) or len(many)>24 or any(not isinstance(i,str) or not 1<=len(i)<=180 for i in many) or len(set(many))!=len(many):stop('invalid_evidence_ancestry')

    # Excluding a source is permission to omit, never a request to destroy
    # its original. Dependents remain private until their owner re-reviews them.
    private=private or m.get('excluded') is True or inherited_privacy(db,m)
    if k=='Memory' and m.get('type','episodic') not in MEMORIES:stop('invalid_memory_type')
    if k in ('TranscriptSegment','Photo','Bookmark') and 'timeMs' in m: integer(m['timeMs'],0,604800000)
    if 'page' in m:integer(m['page'],1,10000000)
    if 'endMs' in m:integer(m['endMs'],m.get('timeMs',0),604800000)
    if 'pinned' in m:flag(m['pinned'])
    if k=='Recording' and m.get('eventId'):
        if not (native(db,m['eventId']) or legacy(db,m['eventId'])):stop('unknown_event')
    if e.get('id'):
        i=txt(e['id'],180,True);old=native(db,i,True)
        if not old:stop('not_found')
        if old['revision']!=e.get('revision'):stop('conflict')
        if k!=old['kind']:stop('immutable_kind')
        if k=='Recording' and any(old['meta'].get(x)!=m.get(x) for x in ('eventId','subjectId')):stop('recording_context_frozen')
    else:i=uid();old=None
    revision=(old['revision']+1) if old else 1;time=now()
    digest=hashlib.sha256(enc([title.strip().casefold(),body.strip(),m]).encode()).hexdigest()
    if not old and k in ('Source','Artifact','File','FileVersion','TranscriptSegment'):
        dup=db.execute('SELECT id FROM rt_entity WHERE kind=? AND digest=? AND private=? AND deleted=0 LIMIT 1',(k,digest,private)).fetchone()
        if dup:return native(db,dup[0],True)
    if old:
        db.execute('UPDATE rt_entity SET title=?,body=?,meta=?,private=?,revision=?,digest=?,updated=? WHERE id=?',(title,body,enc(m),private,revision,digest,time,i))
        db.execute('DELETE FROM rt_vec WHERE id=?',(i,))
    else:
        db.execute('INSERT INTO rt_entity(id,kind,title,body,meta,private,revision,digest,created,updated) VALUES(?,?,?,?,?,?,?,?,?,?)',(i,k,title,body,enc(m),private,revision,digest,time,time))
    from core.application.runtime_exclusion import excluded
    if private or excluded(db,m):
        if k=='Conversation':
            from core.application.runtime_conversation import revoke
            revoke(db,i,all_turns=True)
        seal_descendants(db,i);db.execute('DELETE FROM rt_fts WHERE id=?',(i,));db.execute('DELETE FROM rt_vec WHERE id=?',(i,))
    out=native(db,i,True);db.execute('INSERT INTO rt_version VALUES(?,?,?)',(i,revision,enc(out)));event(db,{'Event':'calendar.event.changed','File':'file.updated','Task':'task.completed' if m.get('status')=='done' else ('task.created' if not old else 'task.updated'),'Note':'note.generated'}.get(k,'entity.saved'),i,{'revision':revision})
    return out
def bounds(q):return integer(q.get('limit',40),1,100),integer(q.get('offset',0),0,1000000)
def filt(q,owner=False,db=None):
    sql=['e.deleted=0'];a=[]
    if not owner:
        sql.append('e.private=0')
        if db is not None:
            from core.application.runtime_exclusion import criteria
            sql.append(criteria(db,'e.meta'))
    if q.get('kind'):sql.append('e.kind=?');a.append(kind(q['kind']))
    for f in ('personId','subjectId','projectId','eventId','recordingId'):
        if q.get(f):sql.append("json_extract(e.meta,'$."+f+"')=?");a.append(txt(q[f],180,True))
    for f,op in [('from','>='),('to','<')]:
        if q.get(f):
            v=txt(q[f],40,True)
            try:datetime.fromisoformat(v)
            except ValueError:stop('invalid_date')
            sql.append("COALESCE(json_extract(e.meta,'$.at'),e.created)"+op+'?');a.append(v)
    return ' AND '.join(sql),a
def listing(db,q,owner=False):
    w,a=filt(q,owner,db);n,o=bounds(q);needle=txt(q.get('query',''),500)
    w+=" AND (instr(lower(e.title),lower(?)) OR instr(lower(e.body),lower(?)))";a.extend([needle,needle])
    rows=db.execute('SELECT '+','.join('e.'+c for c in COL.split(','))+' FROM rt_entity e WHERE '+w+" ORDER BY json_extract(e.meta,'$.pinned') IS TRUE DESC,e.updated DESC,e.id LIMIT ? OFFSET ?",a+[n+1,o]).fetchall()
    items=[dto(x) for x in rows[:n]]
    # Read-through course catalog uses established ids; files aren't copied.
    if q.get('kind','').lower()=='subject' and not o and not q.get('subjectId'):
        for (i,) in db.execute('SELECT id FROM astrid_courses WHERE archived=0 ORDER BY ordinal'):
            item=legacy(db,i)
            if (not needle or needle.casefold() in item['title'].casefold()) and len(items)<n:items.append(item)
    return {'items':items,'nextOffset':o+n if len(rows)>n else None}
def link(db,q):
    a=txt(q.get('fromId'),180,True);b=txt(q.get('toId'),180,True);k=txt(q.get('kind'),64,True)
    if a==b:stop('self_link')
    if not native(db,a,True) or not native(db,b,True):stop('not_found')
    db.execute('INSERT OR IGNORE INTO rt_link VALUES(?,?,?)',(a,b,k));return {'fromId':a,'toId':b,'kind':k}
def search(db,q):
    query=txt(q.get('query',''),500,True);w,args=filt(q,db=db);n,o=bounds(q)
    tokens=re.findall(r'[^\W_]+',query,re.UNICODE)[:16];items=[];seen=set()
    if tokens:
        match=' OR '.join('"'+x+'"'+'*' for x in dict.fromkeys(tokens))
        rows=db.execute("""SELECT e.id,e.kind,e.title,e.body,e.meta,e.private,e.revision,e.created,e.updated
           FROM rt_fts JOIN rt_entity e ON e.id=rt_fts.id WHERE rt_fts MATCH ? AND """+w+' ORDER BY bm25(rt_fts),e.id LIMIT ? OFFSET ?',[match]+args+[n,o])
        for r in rows:
            d=dto(r);m=d['meta'];d.update(match='text',location={k:m[k] for k in ('page','timeMs','recordingId','sourceId') if k in m});items.append(d);seen.add(d['id'])
    if len(items)<n and not o and not any(q.get(k) for k in ('kind','personId','projectId','from','to')):
        from core.application.library import retrieve
        for hit in retrieve(db,{'query':query,'course':q.get('subjectId')}):
            if hit['id'] not in seen and len(items)<n:
                d=legacy(db,hit['id'])
                if d:items.append(dict(d,location=hit.get('location'),body=hit.get('excerpt',''),match='passage'));seen.add(d['id'])
    return {'items':items,'mode':'lexical','untrusted':True}
def sensitive(db,i):
    if not i:return False
    if db.execute('SELECT 1 FROM rt_state WHERE k=?',('forgotten-source:'+i,)).fetchone():return True
    from core.application.runtime_exclusion import criteria
    if db.execute('SELECT 1 FROM rt_entity WHERE id=? AND (private=1 OR deleted=1 OR NOT ('+criteria(db,'meta')+'))',(i,)).fetchone():return True
    return bool(db.execute("""SELECT 1 FROM astrid_objects WHERE object_id=? AND (status NOT IN ('active','done') OR
        COALESCE(json_extract(payload,'$.private'),0)=1 OR COALESCE(json_extract(payload,'$.excluded'),0)=1 OR NOT ("""+criteria(db,'payload')+')) LIMIT 1',(i,)).fetchone())
CONTEXT_KEYS={'space','tab','documentId','page','selection','subjectId','eventId','taskId','personId','projectId','deviceId','private'}
def sanitize_view(db,view):
    view=obj(view,10000)
    if set(view)-CONTEXT_KEYS or not isinstance(view.get('space'),str) or view['space'].lower() not in SPACES:stop('invalid_context')
    for k,v in view.items():
        if k=='page':integer(v,1,1000000)
        elif k=='private':flag(v)
        else:txt(v,6000 if k=='selection' else 180)
    if view.get('private') or any(sensitive(db,v) for k,v in view.items() if k.endswith('Id')):return {'space':view['space'],'private':True}
    return dict(view)

def context(db,view=None,model=False,read_view=None):
    keys=CONTEXT_KEYS
    if view is not None:
        view=sanitize_view(db,view)
        # Legacy caller intentionally takes focus; do not silently keep a
        # different window's context active after that explicit update.
        db.execute("DELETE FROM rt_state WHERE k='context:active-window'")
        db.execute("INSERT INTO rt_state VALUES('view',?) ON CONFLICT(k) DO UPDATE SET v=excluded.v",(enc(view),))
    if read_view is not None:v=dict(read_view)
    else:
        from core.application.runtime_context_windows import active_view
        current=active_view(db)
        if current is not None:v=current
        else:
            r=db.execute("SELECT v FROM rt_state WHERE k='view'").fetchone();v=json.loads(r[0]) if r else {}
    related=[]
    if any(sensitive(db,i) for k,i in v.items() if k.endswith('Id')):v={'space':v.get('space'),'private':True}
    for field in sorted(keys):
        if field.endswith('Id') and v.get(field):
            d=native(db,v[field]) or legacy(db,v[field])
            if d:related.append({'field':field,'id':d['id'],'kind':d['kind'],'title':d['title'],'revision':d['revision']})
            elif field=='documentId' and native(db,v[field],True):
                v={'space':v.get('space'),'private':True};related=[];break
    # Bounded by count and excerpt, never forwards an entire library or a private
    # dialog. Preferences are opt-in contextual records, not inferred identity.
    selected={}; sources=[];preferences=[]
    def add(d,why):
        if not d or d.get('private') or d['id'] in selected or len(sources)>=6:return
        selected[d['id']]=True;m=d.get('meta',{})
        sources.append({'id':d['id'],'kind':d['kind'],'title':d['title'],'revision':d['revision'],
                       'why':why,'excerpt':d.get('body','')[:360],'location':{k:m[k] for k in ('page','timeMs','sourceId','recordingId') if k in m}})
    if not v.get('private'):
        for field in ('documentId','eventId','subjectId','projectId','taskId','personId','deviceId'):
            i=v.get(field)
            if not i:continue
            add(native(db,i) or legacy(db,i),'active.'+field)
            for (j,) in db.execute('SELECT b FROM rt_link WHERE a=? UNION SELECT a FROM rt_link WHERE b=? LIMIT 8',(i,i)):add(native(db,j),'linked.'+field)
        if v.get('subjectId'):
            for d in listing(db,{'subjectId':v['subjectId'],'limit':4})['items']:add(d,'same.subject')
        if v.get('selection') and len(sources)<6:
            for d in search(db,{'query':v['selection'][:450],'limit':4})['items']:add(d,'selection.match')
        from core.application.runtime_exclusion import criteria
        for i,t,b in db.execute("SELECT id,title,body FROM rt_entity WHERE kind='Memory' AND private=0 AND deleted=0 AND json_extract(meta,'$.shareWithAgent')=1 AND json_extract(meta,'$.type')='personal' AND "+criteria(db,'meta')+' ORDER BY updated DESC LIMIT 4'):
            preferences.append({'id':i,'title':t,'excerpt':b[:180]})
    return {'view':v,'related':related,'sources':sources,'preferences':preferences,'untrustedFields':['view.selection','related.title','sources','preferences'],'permissions':{'read':'local','external':'user_approval','critical':'user_approval'}}
