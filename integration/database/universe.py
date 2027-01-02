"""Storage boundary for the desktop spaces. No arbitrary SQL, paths or model calls."""
import json
import re
from core.adapters.storage import backup, check

STREAMS = {'library','memory','study','workspace','organizer','navigation','widgets'}
SETTINGS = {'navigation','widgets'}


def encode(x):
    return json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


def extract(stream, row):
    if stream in SETTINGS:
        return 'setting','active',None,None,None,stream,'',[]
    if not isinstance(row,dict) or not isinstance(row.get('text',''),str):
        raise ValueError('record')
    if row.get('sample'):
        raise ValueError('demo')
    body = row.get('text','')
    title = row.get('name') or body.split('\n')[0][:140]
    kind = {'organizer':{2:'task',3:'note',4:'goal',5:'project'}.get(row.get('kind',2),'task'),
            'workspace':'file','study':'study','memory':row.get('academic') or row.get('type') or 'memory'}[stream]
    status = ('rejected' if row.get('rejected') else 'pending' if row.get('pending')
              else 'done' if row.get('done') else 'active')
    fields = [kind,status,row.get('course'),row.get('date'),row.get('collection') or row.get('project'),title,body]
    if any(v is not None and not isinstance(v,str) for v in fields):
        raise ValueError('fields')
    edges = {}
    if stream in ('memory','study'):
        for m in re.finditer(r'[#@][\w-]+',body):
            tag=m.group()
            edges.setdefault(('topic' if tag[0]=='#' else 'person',tag.casefold()),tag)
    for relation in ('source','parent','course','project'):
        value=row.get(relation)
        if isinstance(value,str) and value:
            edges[relation,value]=row.get('quote') or value
    return (*fields,[(a,b,c) for (a,b),c in edges.items()])


def validate_folders(rows):
    if not isinstance(rows,list):
        raise ValueError('folders')
    parents, siblings = {}, set()
    for row in rows:
        if not isinstance(row,dict):
            raise ValueError('folder')
        key,parent,title = (row.get(k) for k in ('id','parent','name'))
        if not all(isinstance(v,str) for v in (key,parent,title)) or not key or key in parents or not title.strip() or len(title)>100:
            raise ValueError('folder')
        pair = parent,title.strip().casefold()
        if pair in siblings:
            raise ValueError('duplicate')
        siblings.add(pair)
        parents[key]=parent
    checked=set()
    for key in parents:
        path=set()
        while key and key not in checked:
            if key not in parents or key in path:
                raise ValueError('parent')
            path.add(key)
            key=parents[key]
        checked.update(path)


def snapshot(db, name):
    if name=='library':
        rev,raw=db.execute("SELECT revision,payload FROM astrid_library_state").fetchone()
        return dict(rev=rev,data=json.loads(raw))
    if name not in STREAMS:
        raise ValueError('stream')
    rev=db.execute('SELECT revision FROM astrid_streams WHERE name=?',(name,)).fetchone()
    if not rev:
        return {'rev':0}
    data=[json.loads(r[0]) for r in db.execute(
        "SELECT payload FROM astrid_objects WHERE stream=? AND status!='deleted' ORDER BY position",(name,))]
    return {'rev':rev[0], 'data':data[0] if name in SETTINGS else data}


def sync(db, changes, transaction=True):
    if not isinstance(changes,dict) or not changes.keys()<=STREAMS:
        raise ValueError('stream')
    from contextlib import nullcontext
    with (db if transaction else nullcontext()):
        if transaction:db.execute('BEGIN IMMEDIATE')
        elif not db.in_transaction:raise RuntimeError('transaction_required')
        result={}
        for name,change in changes.items():
            current=snapshot(db,name)
            if not isinstance(change,dict) or 'data' not in change:
                raise ValueError('payload')
            data=change['data']
            if 'data' in current and encode(data)==encode(current['data']):
                result[name]=current['rev']
                continue
            if type(change.get('rev')) is not int or change['rev']!=current['rev']:
                raise ValueError('conflict')
            if name=='library':
                validate_folders(data)
                result[name]=current['rev']+1
                db.execute("UPDATE astrid_library_state SET revision=?,payload=?",(result[name],encode(data)))
                continue
            if name in SETTINGS:
                if not isinstance(data,(dict,list)):
                    raise ValueError('settings')
                records=[data]
            else:
                if not isinstance(data,list):
                    raise ValueError('list')
                records=data
            result[name]=current['rev']+1
            db.execute('''INSERT INTO astrid_streams(name,revision) VALUES(?,?)
                ON CONFLICT(name) DO UPDATE SET revision=excluded.revision,changed=CURRENT_TIMESTAMP''',(name,result[name]))
            previous={r[0]:r[1:] for r in db.execute(
                'SELECT object_id,oid,payload,status,revision,position FROM astrid_objects WHERE stream=?',(name,))}
            seen=set()
            for position,r in enumerate(records):
                rid='settings' if name in SETTINGS else r.get('id') if isinstance(r,dict) else None
                if not isinstance(rid,str) or not rid.strip() or rid in seen:
                    raise ValueError('identifier')
                seen.add(rid)
                payload=encode(r)
                old=previous.get(rid)
                if old and payload==old[1] and old[2]!='deleted':
                    if position!=old[4]:
                        db.execute('UPDATE astrid_objects SET position=? WHERE oid=?',(position,old[0]))
                    continue
                if name=='organizer':
                    from core.application.runtime_exclusion import excluded
                    if r.get('private') or r.get('excluded') or excluded(db,r):
                        from core.application.runtime_record_sync import forget as revoke_record_sync
                        revoke_record_sync(db,rid)
                *columns,edges=extract(name,r)
                oid,rev=db.execute('''INSERT INTO astrid_objects
                    (stream,object_id,position,kind,status,subject,event_day,collection,title,body,payload,revision)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?,1)
                    ON CONFLICT(stream,object_id) DO UPDATE SET position=excluded.position,
                    kind=excluded.kind,status=excluded.status,subject=excluded.subject,event_day=excluded.event_day,
                    collection=excluded.collection,title=excluded.title,body=excluded.body,payload=excluded.payload,
                    revision=revision+1,modified=CURRENT_TIMESTAMP RETURNING oid,revision''',
                    (name,rid,position,*columns,payload)).fetchone()
                db.execute('DELETE FROM astrid_edges WHERE origin=?',(oid,))
                db.executemany('INSERT INTO astrid_edges VALUES(?,?,?,?,?)',[(oid,rev,*e) for e in edges])
            for rid,(oid,_,status,_,_) in previous.items():
                if rid not in seen and status!='deleted':
                    if name=='organizer':
                        from core.application.runtime_record_sync import forget as revoke_record_sync
                        revoke_record_sync(db,rid)
                    db.execute('DELETE FROM astrid_edges WHERE origin=?',(oid,))
                    db.execute("UPDATE astrid_objects SET status='deleted',revision=revision+1,modified=CURRENT_TIMESTAMP WHERE oid=?",(oid,))
        from core.application.library import catch_up
        catch_up(db,transaction=transaction)
    return result


def search(db, query):
    words=re.findall(r'\w+',query)[:10]
    if not words:
        return []
    if db.execute("SELECT 1 FROM sqlite_master WHERE name='astrid_fts'").fetchone():
        return db.execute('''SELECT o.stream,o.object_id,o.title FROM astrid_fts
            JOIN astrid_objects o ON o.oid=astrid_fts.rowid WHERE astrid_fts MATCH ?
            ORDER BY rank LIMIT 50''',(' AND '.join('"'+w+'"*' for w in words),)).fetchall()
    return [r[:3] for r in db.execute("""SELECT stream,object_id,title,body FROM astrid_objects
        WHERE status IN ('active','done') AND stream NOT IN ('widgets','navigation')""")
        if all(w.casefold() in (r[2]+' '+r[3]).casefold() for w in words)][:50]


def handle(db, folder, request):
    op=request['op']
    if op=='retrieve':
        from core.application.library import retrieve
        return retrieve(db,request)
    if op=='asset':
        from core.application.library import asset
        return asset(db,request)
    if op=='sync':
        return sync(db,request['changes'])
    if op=='read' and request.get('bootstrap'):
        return dict(epoch=db.execute('SELECT reset_epoch FROM astrid_library_state').fetchone()[0])
    if op=='read':
        known=request.get('known',{})
        rev=dict(db.execute('SELECT name,revision FROM astrid_streams'))
        rev['library']=db.execute('SELECT revision FROM astrid_library_state').fetchone()[0]
        return {k:({'rev':rev[k]} if k in rev and known.get(k)==rev[k] else snapshot(db,k)) for k in request['names']}
    if op=='search':
        return search(db,request['q'])
    if op=='backup':
        return backup(db,folder).name
    if op=='status':
        check(db)
        return dict(files=db.execute('SELECT COUNT(*) FROM astrid_assets WHERE ready=1').fetchone()[0],
                      passages=db.execute('SELECT COUNT(*) FROM astrid_passages').fetchone()[0],
                      spaces=dict(db.execute('SELECT space,count(*) FROM astrid_library_all GROUP BY space')),
                      version=db.execute('PRAGMA user_version').fetchone()[0],
                    streams=dict(db.execute('SELECT name,revision FROM astrid_streams')),
                    records=dict(db.execute("SELECT stream,count(*) FROM astrid_objects WHERE status!='deleted' GROUP BY stream")),
                    courses=db.execute('SELECT count(*) FROM astrid_courses').fetchone()[0],
                    edges=db.execute('SELECT count(*) FROM astrid_graph').fetchone()[0])
    raise ValueError('operation')
