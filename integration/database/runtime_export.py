"""Owner-only consistent profile export; models never receive file parts."""
import base64,hashlib,json,math,os,shutil,sqlite3
from pathlib import Path
from contextlib import closing
from uuid import UUID
from core.application.runtime_entities import stop,txt,integer
from core.adapters.storage import check
CHUNK=384*1024;MAX=4*1024*1024*1024
def ident(x):
    try:return str(UUID(txt(x,36,True)))
    except (ValueError,TypeError):stop('invalid_export_id')
def paths(folder,i):
    g=Path(folder)/'owner-exports';g.mkdir(mode=0o700,parents=True,exist_ok=True)
    if g.is_symlink():stop('export_folder_invalid')
    data=g/(i+'.sqlite');desc=g/(i+'.json')
    if data.is_symlink() or desc.is_symlink():stop('export_file_invalid')
    return data,desc
def descriptor(folder,i):
    data,desc=paths(folder,i)
    if not data.is_file() or not desc.is_file():stop('export_not_found')
    try:r=json.loads(desc.read_text(encoding='utf8'))
    except (OSError,ValueError):stop('export_not_found')
    if not isinstance(r,dict) or r.get('exportId')!=i or r.get('size')!=data.stat().st_size:stop('export_changed')
    return data,r
def begin(db,folder,q):
    if q.get('includePrivate') is not True or q.get('confirm')!='export-profile-with-private':stop('confirmation_required')
    i=ident(q.get('requestId'));data,desc=paths(folder,i)
    if data.exists() and desc.exists():return descriptor(folder,i)[1]
    if data.exists() or desc.exists():stop('export_incomplete_start_new_id')
    size=db.execute('PRAGMA page_size').fetchone()[0]*db.execute('PRAGMA page_count').fetchone()[0]
    if size>MAX:stop('profile_too_large')
    if shutil.disk_usage(data.parent).free<size+16*1024*1024:stop('insufficient_disk')
    if db.in_transaction:stop('export_transaction_busy')
    try:
        fd=os.open(str(data),os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
        with closing(sqlite3.connect(data)) as copy:
            db.backup(copy);check(copy);schema=copy.execute('PRAGMA user_version').fetchone()[0]
        h=hashlib.sha256()
        with data.open('rb') as f:
            while b:=f.read(1024*1024):h.update(b)
        size=data.stat().st_size
        r={'exportId':i,'size':size,'sha256':h.hexdigest(),'parts':math.ceil(size/CHUNK),'chunkSize':CHUNK,'schema':schema,
           'format':'sqlite','name':'ASTRID-profile-'+i[:8]+'.sqlite','includesPrivate':True,'encrypted':False}
        fd=os.open(str(desc),os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
        with os.fdopen(fd,'w',encoding='utf8') as f:json.dump(r,f,ensure_ascii=False)
        return r
    except Exception:
        data.unlink(missing_ok=True);desc.unlink(missing_ok=True);raise
def query(folder,q):
    i=ident(q.get('exportId'));data,desc=paths(folder,i);action=q.get('action')
    if action=='profile.export.drop':
        if q.get('confirmId')!=i:stop('confirmation_required')
        data.unlink(missing_ok=True);desc.unlink(missing_ok=True);return {'removed':True}
    data,r=descriptor(folder,i)
    if action=='profile.export.stat':return r
    p=integer(q.get('part'),0,r['parts']-1)
    with data.open('rb') as f:f.seek(p*CHUNK);raw=f.read(CHUNK)
    if len(raw)!=min(CHUNK,r['size']-p*CHUNK):stop('export_changed')
    return {'exportId':i,'part':p,'data':base64.b64encode(raw).decode('ascii'),'size':len(raw)}
