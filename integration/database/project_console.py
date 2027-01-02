"""Local owner-only, allowlisted diagnostics with bounded cwd, cancellation and durable journal."""
from __future__ import annotations
import json
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from uuid import UUID
from core.application.runtime_entities import stop
from core.application.project_worker import within, safe_stat, COMMANDS

RUNS={}
LOCK=threading.RLock()
TTL=18
CONFIRM='run-local-project-diagnostic'
def root_path():
    value=os.environ.get('ASTRID_PROJECT_ROOT')
    if not value:return None
    try:
        p=Path(value).expanduser().resolve(strict=True)
        if not p.is_dir() or p in (Path.home().resolve(),Path(p.anchor)) or len(p.parts)<2:return None
        return p
    except (OSError,ValueError):return None
def journal(folder):
    p=Path(folder)/'project-console'
    p.mkdir(mode=0o700,parents=True,exist_ok=True)
    safe_stat(p)
    return p
def key(v):
    try:return str(UUID(str(v)))
    except (ValueError,TypeError):stop('invalid_request_id')
def file(folder,i):
    p=journal(folder)/(key(i)+'.json')
    if p.exists():safe_stat(p)
    return p
def write(p,d):
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=p.parent,delete=False) as f:
        name=f.name;json.dump(d,f,ensure_ascii=True,separators=(',',':'))
    os.replace(name,p)
def read(p):
    if not p.is_file():stop('not_found')
    safe_stat(p)
    if p.stat().st_size>1048576:stop('journal_invalid')
    with p.open(encoding='utf-8') as f:return json.load(f)
def stamp():return int(time.time()*1000)
def worker(path,root,rel,command,cancel):
    def record(state,**kw):
        q=read(path);q.update(state=state,updatedAt=stamp(),**kw);write(path,q)
    output=None;proc=None
    try:
        record('running')
        # Trusted worker, not a file from the selected project. No shell, no project imports.
        env={k:os.environ[k] for k in ('SystemRoot','WINDIR','TEMP','TMP','LANG','LC_ALL') if k in os.environ}
        with tempfile.TemporaryFile(dir=path.parent) as output:
            proc=subprocess.Popen([sys.executable,'-I','-S',str(Path(__file__).with_name('project_worker.py')),str(root),rel,command],
              cwd=str(root/rel),env=env,stdin=subprocess.DEVNULL,stdout=output,stderr=subprocess.DEVNULL,
              shell=False,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0) if os.name=='nt' else 0,
              start_new_session=os.name!='nt')
            end=time.monotonic()+TTL
            state='cancelled' if cancel.is_set() else 'running'
            while proc.poll() is None and state=='running':
                if cancel.wait(.04):state='cancelled'
                elif time.monotonic()>=end:state='timeout'
            if state!='running':
                if proc.poll() is None:
                    proc.terminate()
                    try:proc.wait(1)
                    except subprocess.TimeoutExpired:proc.kill();proc.wait()
                record(state);return
            output.seek(0)
            raw=output.read(524289)
            if proc.returncode or len(raw)>524288:record('failed',error='diagnostic_failed');return
            result=json.loads(raw)
            record('completed',result=result)
    except (ValueError,OSError,RuntimeError,KeyError):
        if proc and proc.poll() is None:proc.kill();proc.wait()
        record('failed',error='diagnostic_unavailable')
    finally:
        with LOCK:RUNS.pop(str(path),None)
def status(folder,i):
    p=file(folder,i);q=read(p)
    with LOCK:
        if q['state'] in ('queued','running') and str(p) not in RUNS:
            q.update(state='interrupted',updatedAt=stamp(),error='host_restarted');write(p,q)
    return q
def handle(folder,q,db=None):
    action=q.get('action');root=root_path()
    if isinstance(action,str) and action.startswith('sandbox_'):
        from core.application.project_sandbox import handle as isolated
        return isolated(db,folder,root,q)
    if action=='catalog':return {'available':root is not None,'root':str(root) if root else None,'commands':list(sorted(COMMANDS)),'scope':'readonly fixed diagnostics only','timeoutSec':TTL}
    if action=='list':
        rows=sorted(journal(folder).glob('*.json'),key=lambda p:p.stat().st_mtime,reverse=True)[:50]
        return {'items':[status(folder,p.stem) for p in rows if re.fullmatch('[a-f0-9-]{36}',p.stem)]}
    if action=='get':return {'job':status(folder,q.get('id'))}
    if action=='cancel':
        p=file(folder,q.get('id'))
        with LOCK:
            flag=RUNS.get(str(p))
            if flag:flag.set()
        return {'job':status(folder,q.get('id'))}
    if action!='start':stop('unknown_action')
    if set(q)-{'op','action','requestId','command','cwd','confirm'} or q.get('confirm')!=CONFIRM:stop('confirmation_required')
    if not root:stop('project_root_not_configured')
    cmd=q.get('command');rel=q.get('cwd','.')
    if cmd not in COMMANDS or not isinstance(rel,str) or len(rel)>220 or '\\' in rel or ':' in rel or Path(rel).is_absolute() or any(bit=='..' for bit in Path(rel).parts):stop('project_command_not_allowed')
    try:
        base=within(root,root/rel)
        if not base.is_dir():raise ValueError
        normalized=str(base.relative_to(root)) or '.'
    except (OSError,ValueError):stop('cwd_outside_project')
    i=key(q.get('requestId'));p=file(folder,i)
    with LOCK:
        if p.exists():
            old=status(folder,i)
            if old['command']!=cmd or old['cwd']!=normalized or old.get('scopeDigest')!=hashlib.sha256(str(root).encode()).hexdigest():stop('request_conflict')
            return {'job':old}
        if RUNS:stop('project_console_busy')
        if len(list(journal(folder).glob('*.json')))>=500:stop('project_journal_limit')
        d=dict(id=i,command=cmd,cwd=normalized,scopeDigest=hashlib.sha256(str(root).encode()).hexdigest(),state='queued',createdAt=stamp(),updatedAt=stamp())
        write(p,d);flag=threading.Event();RUNS[str(p)]=flag
        threading.Thread(target=worker,args=(p,root,normalized,cmd,flag),daemon=True,name='astrid-project-diagnostic').start()
    return {'job':d}
