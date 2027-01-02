"""Owner-only side-by-side profile restore. Never overwrites an existing profile.

Transfers the SQLite export and verifies every ready asset. Imported profiles
start without inherited authorization to execute pending remote/local work.
No vault, model weights, OS/TDLib session or WebView credentials are copied.
"""
import base64, hashlib, json, math, os, re, shutil, sqlite3, stat, tempfile
from contextlib import closing
from pathlib import Path
from uuid import UUID, uuid4
from core.application.runtime_entities import stop, txt, integer, enc, now, save
from core.adapters.storage import check
from core.application.runtime_export import CHUNK, MAX
NOT_TRANSFERRED=['OS vault credentials','model files and verification receipts','TDLib/account sessions','WebView local drafts and browser sessions','external files','native Office working copies and archives (save/export the reviewed version separately)','worker leases','active context, selected DSH history copies and remote sharing','release monitor authorization (disabled; observed metadata retained)']

def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        while b:=f.read(1024*1024):h.update(b)
    return h.hexdigest()
def ident(value):
    try:return str(UUID(txt(value,36,True)))
    except (ValueError,TypeError):stop('invalid_restore_id')
def path_ok(path):
    # Reject symbolic links and Windows junction/reparse points in each existing component.
    for p in (path,*path.parents):
        try:s=p.lstat()
        except FileNotFoundError:continue
        if stat.S_ISLNK(s.st_mode) or getattr(s,'st_file_attributes',0)&0x400:stop('unsafe_restore_path')
def target_path(folder,value,new=True):
    raw=Path(txt(value,1024,True)).expanduser()
    if not raw.is_absolute() or '..' in raw.parts or raw.anchor.startswith('\\\\'):stop('absolute_local_target_required')
    path_ok(raw);target=raw.resolve();source=Path(folder).resolve()
    if target==source or target in source.parents or source in target.parents:stop('restore_target_must_be_separate')
    if not target.parent.is_dir():stop('restore_parent_missing')
    if new and target.exists():stop('restore_target_exists')
    return target

def area(folder,i,create=False):
    g=Path(folder)/'owner-restores';g.mkdir(mode=0o700,parents=True,exist_ok=True);path_ok(g)
    p=g/i;path_ok(p)
    if create:p.mkdir(mode=0o700,exist_ok=True)
    if not p.is_dir():stop('restore_not_found')
    return p

def desc(p):
    d=p/'restore.json';path_ok(d)
    try:r=json.loads(d.read_text(encoding='utf8'))
    except (OSError,ValueError):stop('restore_not_found')
    if not isinstance(r,dict) or r.get('restoreId')!=p.name:stop('restore_not_found')
    return r

def write_desc(p,r):
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf8',dir=p,prefix='desc-',delete=False) as f:
        name=f.name;json.dump(r,f,ensure_ascii=False,separators=(',',':'));f.flush();os.fsync(f.fileno())
    try:os.replace(name,p/'restore.json')
    finally:Path(name).unlink(missing_ok=True)

def begin(folder,q):
    if q.get('confirm')!='inspect-private-profile':stop('confirmation_required')
    i=ident(q.get('requestId'));target=target_path(folder,q.get('target'));size=integer(q.get('size'),100,MAX)
    digest=txt(q.get('sha256'),64,True)
    if not re.fullmatch('[a-f0-9]{64}',digest):stop('invalid_digest')
    p=area(folder,i,True);parts=math.ceil(size/CHUNK)
    r=dict(restoreId=i,target=str(target),size=size,sourceSha256=digest,parts=parts,chunkSize=CHUNK,stage='uploading',created=now())
    if (p/'restore.json').exists():
        old=desc(p)
        if any(old[k]!=r[k] for k in ('target','size','sourceSha256')):stop('request_conflict')
        return {k:old[k] for k in ('restoreId','parts','chunkSize','stage')}
    if shutil.disk_usage(p).free<size*2+32*1024*1024:stop('insufficient_disk')
    write_desc(p,r);return {k:r[k] for k in ('restoreId','parts','chunkSize','stage')}

def put(p,r,q):
    if r['stage']!='uploading':stop('restore_already_planned')
    n=integer(q.get('part'),0,r['parts']-1)
    try:b=base64.b64decode(q.get('data',''),validate=True)
    except (ValueError,TypeError):stop('invalid_part')
    if len(b)!=min(CHUNK,r['size']-n*CHUNK):stop('invalid_part_size')
    f=p/f'part-{n:06d}';path_ok(f)
    try:
        fd=os.open(str(f),os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,'wb') as out:out.write(b);out.flush();os.fsync(out.fileno())
    except FileExistsError:
        if f.read_bytes()!=b:stop('restore_part_conflict')
    return {'received':n,'sha256':hashlib.sha256(b).hexdigest()}

def schema(db):
    return list(db.execute("SELECT type,name,tbl_name,sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_stat%' ORDER BY type,name"))

def inspect(source,reference):
    path_ok(source)
    with source.open('rb') as f:
        if f.read(16)!=b'SQLite format 3\x00':stop('invalid_sqlite')
    uri=source.resolve().as_uri()+'?mode=ro&immutable=1'
    try:
        with closing(sqlite3.connect(uri,uri=True)) as db:
            db.execute('PRAGMA trusted_schema=OFF');db.execute('PRAGMA query_only=ON')
            v=db.execute('PRAGMA user_version').fetchone()[0]
            # Exact known schema, including triggers/views. Older DBs must first
            # be opened and migrated by their matching trusted release.
            if v!=12 or schema(db)!=schema(reference):stop('incompatible_restore_schema')
            check(db)
            counts={t:db.execute('SELECT count(*) FROM '+t).fetchone()[0] for t in ('rt_entity','occurrences','astrid_objects','astrid_assets','rt_run')}
            asset_count=0;total=0
            for ref,digest,size,parts in db.execute('SELECT ref,digest,size,parts FROM astrid_assets WHERE ready=1'):
                h=hashlib.sha256();n=length=0
                for idx,b in db.execute('SELECT part,bytes FROM astrid_asset_parts WHERE ref=? ORDER BY part',(ref,)):
                    if idx!=n:stop('asset_integrity_failed')
                    h.update(b);n+=1;length+=len(b)
                if n!=parts or length!=size or h.hexdigest()!=digest:stop('asset_integrity_failed')
                asset_count+=1;total+=size
            counts.update(verifiedAssets=asset_count,verifiedAssetBytes=total)
            paused=db.execute("SELECT count(*) FROM rt_run WHERE state NOT IN ('completed','cancelled','error')").fetchone()[0]
            paused+=db.execute("SELECT count(*) FROM rt_state WHERE k LIKE 'plan:%' AND json_extract(v,'$.state') NOT IN ('completed','cancelled','error')").fetchone()[0]
            return v,counts,paused
    except sqlite3.Error:stop('invalid_sqlite_integrity')

def plan(db,folder,p,r):
    if r['stage']=='restored':stop('restore_already_committed')
    target_path(folder,r['target'])
    source=p/'source.sqlite';path_ok(source)
    if r['stage']=='planned':
        if not source.is_file() or sha(source)!=r['sourceSha256']:stop('restore_source_changed')
        return r['plan']
    # Assemble bounded parts, do not trust claimed digest or length.
    if any(not (p/f'part-{i:06d}').is_file() for i in range(r['parts'])):stop('restore_incomplete')
    tmp=p/'assembling.sqlite';path_ok(tmp);tmp.unlink(missing_ok=True)
    try:
        with tmp.open('xb') as f:
            for i in range(r['parts']):
                part=p/f'part-{i:06d}';path_ok(part);b=part.read_bytes()
                if len(b)!=min(CHUNK,r['size']-i*CHUNK):stop('restore_part_changed')
                f.write(b)
            f.flush();os.fsync(f.fileno())
        if tmp.stat().st_size!=r['size'] or sha(tmp)!=r['sourceSha256']:stop('restore_digest_mismatch')
        v,counts,paused=inspect(tmp,db)
        os.replace(tmp,source)
        plan=dict(target=r['target'],sourceSha256=r['sourceSha256'],schema=v,counts=counts,notTransferred=NOT_TRANSFERRED,pausedWork=paused,privateIncluded=True,encrypted=False,willNotOverwrite=True)
        plan['planId']=hashlib.sha256(enc(plan).encode()).hexdigest()
        r.update(stage='planned',plan=plan);write_desc(p,r)
        # Remove only verified staging parts; original source remains intact.
        for i in range(r['parts']):(p/f'part-{i:06d}').unlink(missing_ok=True)
        return plan
    finally:tmp.unlink(missing_ok=True)

def disable_inherited(db):
    """Restore data, not unsent actions or host authorization."""
    with db:
        # Pending work stays in audit history, not resumable under inherited approval.
        db.execute("UPDATE rt_run SET state='cancelled',error='restored_pending_review' WHERE state IN ('queued','paused')")
        db.execute("UPDATE rt_run SET state='error',error='mutation_status_unknown' WHERE state IN ('context','planning','running','checking')")
        db.execute("UPDATE rt_run SET state='cancelled',error='restored_pending_review' WHERE state='waiting_approval'")
        db.execute("UPDATE rt_proposal SET status='cancelled',revision=revision+1 WHERE status='pending'")
        db.execute("UPDATE rt_state SET v=json_set(v,'$.state','cancelled','$.error','restored_pending_review') WHERE k LIKE 'plan:%' AND json_extract(v,'$.state') IN ('queued','running','paused')")
        db.execute("UPDATE rt_state SET v=json_set(v,'$.shared',json('false'),'$.planMode',json('false'),'$.remoteRunControl',json('false')) WHERE k LIKE 'voice:session:%'")
        db.execute("UPDATE rt_state SET v=json_remove(json_set(v,'$.status','error','$.error','restored_pending_review'),'$.lease','$.leaseUntil','$.retryAt') WHERE k LIKE 'voice:turn:%' AND json_extract(v,'$.status') IN ('queued','running')")
        db.execute("DELETE FROM rt_state WHERE k LIKE 'model-assets:%' OR k LIKE 'context:%' OR k LIKE 'voice:context:%' OR k LIKE 'voice:share:%' OR k LIKE 'voice:plan-mode:%' OR k LIKE 'voice:run-grant:%' OR k LIKE 'voice:run-control:%' OR k LIKE 'credential:%' OR k LIKE 'study-series:%' OR k LIKE 'study-auto:%' OR k LIKE 'session-grant:%' OR k LIKE 'office-read-grant:%'")
        db.execute("DELETE FROM rt_state WHERE k LIKE 'dsh-history:%' OR k LIKE 'record-sync:%'")
        db.execute("DELETE FROM rt_state WHERE k='release-monitor:config'")
        db.execute("UPDATE rt_state SET v=json_set(v,'$.claim',NULL) WHERE k LIKE 'release-monitor:state:%' AND json_valid(v)")
        for service in ('moodle','telegram-bot'):
            db.execute('INSERT OR REPLACE INTO rt_state VALUES(?,?)',('credential:'+service,enc({'source':'disabled'})))
        # Disable automation through the versioned entity writer.
        from core.application.runtime_entities import native
        for i, in db.execute("SELECT id FROM rt_entity WHERE kind='Automation' AND deleted=0").fetchall():
            d=native(db,i,True)
            if d and d['meta'].get('enabled'):
                d['meta']['enabled']=False;save(db,d)
        db.execute("INSERT OR REPLACE INTO rt_state VALUES('restore:externals-disabled','true')")
    check(db)

def commit(db,folder,p,r,q):
    if q.get('confirm')!='restore-to-new-profile' or not r.get('plan') or q.get('planId')!=r['plan']['planId']:stop('confirmation_required')
    if r['stage']=='restored':return r['result']
    if r['stage']!='planned':stop('restore_not_planned')
    source=p/'source.sqlite';path_ok(source)
    if sha(source)!=r['sourceSha256']:stop('restore_source_changed')
    inspect(source,db);target=target_path(folder,r['target'])
    if shutil.disk_usage(target.parent).free<r['size']+32*1024*1024:stop('insufficient_disk')
    # mkdir O_EXCL semantics: no rename-over-existing or backup of live DB.
    target.mkdir(mode=0o700);temp=target/'incoming.sqlite';final=target/'calendar.sqlite'
    try:
        with temp.open('xb') as out,source.open('rb') as inp:
            shutil.copyfileobj(inp,out,1024*1024);out.flush();os.fsync(out.fileno())
        if sha(temp)!=r['sourceSha256']:stop('restore_source_changed')
        with closing(sqlite3.connect(temp)) as dst:
            dst.execute('PRAGMA foreign_keys=ON');disable_inherited(dst)
        path_ok(target);os.replace(temp,final)
        result=dict(target=str(target),sourceSha256=r['sourceSha256'],restoredSha256=sha(final),requiresRestart=True,rollbackId=str(uuid4()),notTransferred=NOT_TRANSFERRED,restored=True,externalActionsDisabled=True)
        r.update(stage='restored',result=result);write_desc(p,r);return result
    except Exception:
        # Only clean the newly created target, and only known files (no recursive deletion).
        for f in (temp,final,target/'incoming.sqlite-journal'):
            try:path_ok(f);f.unlink(missing_ok=True)
            except OSError:pass
        try:target.rmdir()
        except OSError:pass
        raise

def rollback(folder,p,r,q):
    result=r.get('result',{})
    if q.get('confirm')!='quarantine-unchanged-restore' or q.get('rollbackId')!=result.get('rollbackId'):stop('confirmation_required')
    if r['stage']=='quarantined':return {'quarantined':True,'target':r['quarantine']}
    if r['stage']!='restored':stop('not_restored')
    target=target_path(folder,r['target'],False);path_ok(target)
    if not target.is_dir() or sorted(x.name for x in target.iterdir())!=['calendar.sqlite'] or sha(target/'calendar.sqlite')!=result['restoredSha256']:stop('restored_profile_changed_no_rollback')
    destination=target.parent/(target.name+'-quarantined-'+result['rollbackId'][:12]);path_ok(destination)
    if destination.exists():stop('quarantine_exists')
    # Never delete the restored data. On operator request move to quarantine.
    target.rename(destination);r.update(stage='quarantined',quarantine=str(destination));write_desc(p,r)
    return {'quarantined':True,'target':str(destination)}

def handle(db,folder,q):
    a=q.get('action')
    if a=='begin':return begin(folder,q)
    p=area(folder,ident(q.get('restoreId')));r=desc(p)
    if a=='put':return put(p,r,q)
    if a=='plan':return plan(db,folder,p,r)
    if a=='commit':return commit(db,folder,p,r,q)
    if a=='rollback':return rollback(folder,p,r,q)
    if a=='status':return {k:r[k] for k in ('restoreId','stage','target','size','sourceSha256','parts','chunkSize','plan','result') if k in r}
    if a=='drop':
        if q.get('confirmId')!=r['restoreId']:stop('confirmation_required')
        # Clear only staged upload/source files, not any target.
        for f in p.iterdir():
            if not (re.fullmatch(r'part-\d{6}',f.name) or f.name in ('restore.json','source.sqlite','assembling.sqlite')):stop('unexpected_restore_file')
            path_ok(f)
        for f in p.iterdir():f.unlink()
        p.rmdir();return {'removed':True}
    stop('unknown_action')
