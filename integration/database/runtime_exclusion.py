"""Owner-defined visibility rules for existing virtual folders and known import paths.
No filesystem scanning, symlink resolution, or automatic import. Logical path
metadata is used only when the importer explicitly knows it.
"""
import json,re,sqlite3,posixpath,ntpath
from core.application.runtime_entities import stop,txt,enc,event
KEY='privacy:folders'
def rules(db):
    try:r=db.execute("SELECT v FROM rt_state WHERE k=?",(KEY,)).fetchone()
    except sqlite3.OperationalError:
        # Legacy migration/test fixture predating the runtime schema.
        r=None
    return json.loads(r[0]) if r else {'libraryIds':[],'paths':[],'explicitImportOnly':True}
def path(s):
    s=txt(s,1000,True).replace('\\','/')
    if re.match(r'^[A-Za-z]:/',s) or s.startswith('//'):
        value=ntpath.normpath(s).replace('\\','/').lower()
        if not (re.match(r'^[a-z]:/',value) or value.startswith('//')):stop('absolute_path_required')
    elif s.startswith('/'):value=posixpath.normpath(s).lower()
    else:stop('absolute_path_required')
    if '\x00' in value:stop('invalid_path')
    return value
def criteria(db,expr):
    # expr is always an internal SQL column expression, never user input.
    cfg=rules(db);parts=[];cfg_sql="(SELECT v FROM rt_state WHERE k='privacy:folders')"
    if cfg['libraryIds']:
        parts.append(f"""NOT EXISTS (WITH RECURSIVE blocked(folderid) AS (
        SELECT value FROM json_each({cfg_sql},'$.libraryIds') UNION
        SELECT json_extract(f.value,'$.id') FROM blocked b JOIN json_each((SELECT payload FROM astrid_library_state LIMIT 1)) f ON json_extract(f.value,'$.parent')=b.folderid)
        SELECT 1 FROM blocked WHERE folderid=json_extract({expr},'$.folderId'))""")
    if cfg['paths']:
        norm=f"lower(replace(coalesce(json_extract({expr},'$.sourcePath'),''),char(92),'/'))"
        # Noncanonical known paths are conservatively withheld while any path
        # exclusion is active. Unavailable sourcePath is not a filesystem scan.
        parts.append(f"""({norm}='' OR (instr({norm},'/../')=0 AND instr({norm},'/./')=0 AND NOT EXISTS
        (SELECT 1 FROM json_each({cfg_sql},'$.paths') p WHERE {norm}=p.value OR substr({norm},1,length(rtrim(p.value,'/'))+1)=rtrim(p.value,'/')||'/')))""")
    return ' AND '.join(parts) or '1'
def excluded(db,meta):
    sql=criteria(db,'j.payload')
    return not bool(db.execute('SELECT '+sql+' FROM (SELECT ? AS payload) j',(enc(meta),)).fetchone()[0])
def list_hidden(db):
    if not any(rules(db).get(k) for k in ('libraryIds','paths')):return set(),set()
    native={r[0] for r in db.execute('SELECT id FROM rt_entity WHERE NOT ('+criteria(db,'meta')+')')}
    legacy={r[0] for r in db.execute('SELECT oid FROM astrid_objects WHERE NOT ('+criteria(db,'payload')+')')}
    return native,legacy
def configure(db,q):
    from core.application.library import folder_paths,index_record
    from core.application.runtime_entities import seal_descendants
    ids=q.get('libraryIds');paths=q.get('paths')
    if not isinstance(ids,list) or not isinstance(paths,list) or len(ids)>100 or len(paths)>100:stop('invalid_rules')
    catalog=folder_paths(db)
    if any(not isinstance(i,str) or i not in catalog for i in ids):stop('unknown_folder')
    before_n,before_l=list_hidden(db)
    cfg={'libraryIds':sorted(set(ids)),'paths':sorted(set(path(p) for p in paths)),'explicitImportOnly':True}
    db.execute('INSERT INTO rt_state VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v',(KEY,enc(cfg)))
    after_n,after_l=list_hidden(db)
    for i in after_n:
        from core.application.runtime_conversation import revoke
        revoke(db,i,all_turns=True)
        db.execute('DELETE FROM rt_fts WHERE id=?',(i,));db.execute('DELETE FROM rt_vec WHERE id=?',(i,));seal_descendants(db,i)
    for i in before_n-after_n:
        db.execute('DELETE FROM rt_fts WHERE id=?',(i,))
        db.execute('INSERT INTO rt_fts SELECT id,title,body FROM rt_entity WHERE id=? AND NOT private AND NOT deleted',(i,))
    for oid in after_l:
        db.execute('DELETE FROM astrid_passages WHERE origin=?',('obj:'+str(oid),))
        r=db.execute('SELECT object_id FROM astrid_objects WHERE oid=?',(oid,)).fetchone()
        if r:seal_descendants(db,r[0])
    for oid in before_l-after_l:
        r=db.execute('SELECT oid,revision,payload,status FROM astrid_objects WHERE oid=?',(oid,)).fetchone()
        if r:index_record(db,*r)
    event(db,'privacy.folders.changed',data={'libraryCount':len(cfg['libraryIds']),'pathCount':len(cfg['paths'])})
    return cfg
