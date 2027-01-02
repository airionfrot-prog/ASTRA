"""Opt-in fixed project build/test runner using an already approved local container
image. No host project execution, shell, package installation, image pulling,
network, ambient home/profile or host mounts. Refuses when adapter unavailable."""
from __future__ import annotations
import base64,hashlib,json,os,re,shutil,stat,subprocess,tempfile,threading,time
from pathlib import Path
from uuid import UUID,uuid4
from core.application.runtime_entities import stop
from core.application.project_worker import within,safe_stat,hidden
from core.application.library import asset,PART
LOCK=threading.RLock();RUNS={};MAX_BYTES=24*1024*1024;MAX_FILES=900;TIMEOUT=90;MAX_OUTPUT=14*1024*1024;MAX_LOG=1024*1024;MAX_ARTIFACT_TOTAL=8*1024*1024
COMMANDS={
 'python.zipapp':['python','-I','-m','zipapp','/work/src','-o','/work/out/project.pyz'],
 'python.unittest':['python','-B','-m','unittest','discover','-s','tests','-t','.','-v'],
 'python.wheel':['python','-B','-m','build','--no-isolation','--wheel','--outdir','/work/out','/work/src'],
 'node.test':['node','--test'],
 'node.check':['node','--check','index.js']}
SKIP={'.git','.svn','.hg','.venv','venv','node_modules','__pycache__','.idea','.vscode','.env','.ssh','.aws','.config','dist','build','.pytest_cache'}
SECRET=re.compile(r'(^\.|^id_[a-z]+$|^credentials(?:\.|$)|^secrets?(?:\.|$)|^token(?:\.|$)|^auth(?:\.|$)|\.pem$|\.key$|\.pfx$|\.p12$|\.sqlite3?$|\.db$)',re.I)
def key(v):
    try:return str(UUID(str(v)))
    except (ValueError,TypeError):stop('invalid_request_id')
def backend():
    b=os.getenv('ASTRID_PROJECT_BUILD_ENGINE','')
    image=os.getenv('ASTRID_PROJECT_BUILD_IMAGE','')
    if b not in ('docker','podman') or b=='podman' and os.name=='nt' or not re.fullmatch(r'sha256:[a-f0-9]{64}',image):return None
    driver=shutil.which(b)
    if not driver:return None
    return (driver,image)
def cli(ad,config):
    # Never inherit remote Docker contexts/hosts, credentials, proxy config,
    # SSH connections or remote Podman service URLs. This adapter is local.
    b=Path(ad[0]).stem.lower()
    if b=='docker':
        endpoint='npipe:////./pipe/docker_engine' if os.name=='nt' else 'unix:///var/run/docker.sock'
        return [ad[0],'--host',endpoint,'--config',str(config)]
    if b=='podman' and os.name!='nt':return [ad[0],'--remote=false']
    stop('sandbox_local_adapter_required')
def cli_env(ad):
    allowed={'PATH','SYSTEMROOT','WINDIR','TEMP','TMP','TMPDIR','LANG','LC_ALL'}
    if Path(ad[0]).stem.lower()=='podman':allowed|={'HOME','USER','LOGNAME','XDG_RUNTIME_DIR'}
    return {k:v for k,v in os.environ.items() if k.upper() in allowed}
def base(folder):
    p=Path(folder)/'project-build';p.mkdir(mode=0o700,parents=True,exist_ok=True);safe_stat(p);return p
def record_path(folder,i):
    p=base(folder)/key(i);safe_stat(p);return p
def save(p,val):
    with tempfile.NamedTemporaryFile(mode='w',encoding='utf8',dir=p,delete=False) as t:
        temp=t.name;json.dump(val,t,ensure_ascii=True,separators=(',',':'))
    os.replace(temp,p/'receipt.json')
def load(p):
    q=p/'receipt.json';safe_stat(q)
    if q.stat().st_size>MAX_OUTPUT:stop('build_receipt_invalid')
    return json.loads(q.read_text())
def status(p):
    val=load(p)
    with LOCK:
        if val['state'] in ('queued','running') and str(p) not in RUNS:
            val.update(state='interrupted',error='host_restarted_cleanup_required');save(p,val)
    return val
def inspect_adapter(ad):
    if not ad:return False
    try:
        # Exact pre-existing image content ID; never pull or run a discovery image.
        with tempfile.TemporaryDirectory(prefix='astrid-container-cli-') as config:
            r=subprocess.run(cli(ad,config)+['image','inspect','--format','{{.Id}}',ad[1]],stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=8,shell=False,env=cli_env(ad))
        return r.returncode==0 and r.stdout.decode().strip()==ad[1]
    except (OSError,ValueError,subprocess.TimeoutExpired):return False
def snapshot(root,target):
    files=[];total=0
    for parent,dirs,names in os.walk(root,followlinks=False):
        a=Path(parent);rel=a.relative_to(root)
        if len(rel.parts)>12:stop('project_snapshot_depth')
        kept=[]
        for d in sorted(dirs):
            if d in SKIP or SECRET.search(d) or hidden(d):continue
            p=a/d
            if p.is_symlink():continue
            within(root,p);kept.append(d)
        dirs[:]=kept
        for n in sorted(names):
            if n in SKIP or SECRET.search(n) or hidden(n):continue
            p=a/n
            if p.is_symlink():continue
            within(root,p);st=safe_stat(p)
            if not stat.S_ISREG(st.st_mode):continue
            if st.st_size>2*1024*1024:stop('project_snapshot_file_limit')
            total+=st.st_size
            if total>MAX_BYTES or len(files)>=MAX_FILES:stop('project_snapshot_limit')
            # Race-safe regular file and content digest; snapshot consumed read only.
            with p.open('rb') as f:
                start=os.fstat(f.fileno());data=f.read(2*1024*1024+1);end=os.fstat(f.fileno())
            if (start.st_dev,start.st_ino,start.st_size,start.st_mtime_ns)!=(st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns) or (start.st_size,start.st_mtime_ns)!=(end.st_size,end.st_mtime_ns) or len(data)!=st.st_size:stop('project_snapshot_changed')
            path=rel/n;q=target/path;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(data);q.chmod(0o444)
            files.append({'path':path.as_posix(),'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()})
    if not files:stop('project_snapshot_empty')
    return sorted(files,key=lambda x:x['path'])
def signature(files,command,image,cwd):
    return hashlib.sha256(json.dumps({'files':files,'command':command,'image':image,'cwd':cwd},sort_keys=True,separators=(',',':')).encode()).hexdigest()
def verify_snapshot(p,q):
    files=q['files']
    actual=[]
    for parent,dirs,names in os.walk(p/'source',followlinks=False):
        for d in dirs:
            if (Path(parent)/d).is_symlink():stop('project_snapshot_changed')
        for n in names:
            f=Path(parent)/n
            st=safe_stat(f)
            if not stat.S_ISREG(st.st_mode) or st.st_size>MAX_BYTES:stop('project_snapshot_changed')
            actual.append({'path':f.relative_to(p/'source').as_posix(),'bytes':st.st_size,'sha256':hashlib.sha256(f.read_bytes()).hexdigest()})
    if signature(sorted(actual,key=lambda x:x['path']),q['command'],q['image'],q['cwd'])!=q['digest']:stop('project_snapshot_changed')
def mount(path,dst,readonly=False):
    # docker --mount uses comma-delimited fields; reject ambiguous host paths.
    raw=str(path.resolve())
    if ',' in raw or '\n' in raw or '\r' in raw:stop('project_mount_path_invalid')
    return 'type=bind,source='+raw+',target='+dst+(',readonly' if readonly else '')
# Fixed trusted launcher. Project bytes are read-only input; mutable
# work, logs and artifacts live entirely on size-limited container tmpfs.
LAUNCHER = r"""
import base64,hashlib,json,os,re,shutil,stat,subprocess,sys,tempfile
from pathlib import Path
commands = json.loads(sys.argv[1])
command = sys.argv[2]
assert command in commands
src=Path('/work/src');out=Path('/work/out')
shutil.copytree('/project',src);out.mkdir()
for current,dirs,files in os.walk(src):
 for n in files: (Path(current)/n).chmod(0o644)
 for n in dirs: (Path(current)/n).chmod(0o755)
with tempfile.TemporaryFile(dir='/tmp') as f:
 try:
  r=subprocess.run(commands[command],cwd=src,stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,timeout=75,shell=False)
  code=r.returncode
 except subprocess.TimeoutExpired:code=124
 f.seek(0);log=f.read(1024*1024+1)
artifacts=[];total=0
if code==0:
 for p in sorted(out.iterdir()):
  st=p.lstat()
  if not stat.S_ISREG(st.st_mode) or p.is_symlink() or not re.fullmatch(r'[A-Za-z0-9._-]{1,140}\.(?:pyz|whl|tar\.gz)',p.name):continue
  total+=st.st_size
  if total>8*1024*1024 or len(artifacts)>=10:raise ValueError('artifact_limit')
  data=p.read_bytes()
  artifacts.append({'name':p.name,'size':len(data),'sha256':hashlib.sha256(data).hexdigest(),'data':base64.b64encode(data).decode('ascii')})
print(json.dumps({'contract':'astrid-container-result-v1','exitCode':code,'log':log[:1024*1024].decode('utf8','replace'),'truncated':len(log)>1024*1024,'artifacts':artifacts},ensure_ascii=True,separators=(',',':')))
"""
def command_line(ad,p,q,config=None):
    # No writable host mount. No image default entrypoint and no shell.
    return cli(ad,config or p/'cli-config')+['run','--rm','--name','astrid-build-'+q['id'],'--pull=never','--network=none','--read-only','--cap-drop=ALL','--security-opt=no-new-privileges','--pids-limit=64','--memory=768m','--memory-swap=768m','--cpus=1','--ulimit','nofile=128:128','--ulimit','fsize=33554432:33554432',
            *([] if Path(ad[0]).stem.lower()=='docker' else ['--http-proxy=false']),
            '--user','65534:65534','--tmpfs','/tmp:rw,noexec,nosuid,nodev,size=32m,mode=1777','--tmpfs','/work:rw,nosuid,nodev,size=96m,mode=1777','--env','HOME=/tmp','--env','PYTHONPYCACHEPREFIX=/tmp/pycache','--env','PYTHONNOUSERSITE=1','--mount',mount(p/'source','/project',True),'--workdir','/work','--entrypoint','python',ad[1],'-I','-S','-c',LAUNCHER,json.dumps(COMMANDS),q['command']]
def parse_result(p,raw):
    if len(raw)>MAX_OUTPUT:stop('build_output_limit')
    val=json.loads(raw);code=val.get('exitCode');log=val.get('log');items=val.get('artifacts')
    if val.get('contract')!='astrid-container-result-v1' or type(code)!=int or not isinstance(log,str) or len(log)>MAX_LOG or not isinstance(items,list) or len(items)>10:stop('build_result_invalid')
    artifacts=[];total=0;seen=set()
    for a in items:
        name=a.get('name')
        if not isinstance(name,str) or not re.fullmatch(r'[A-Za-z0-9._-]{1,140}\.(?:pyz|whl|tar\.gz)',name) or name in seen:stop('build_artifact_invalid')
        data=base64.b64decode(a.get('data',''),validate=True);total+=len(data);sha=hashlib.sha256(data).hexdigest()
        if total>MAX_ARTIFACT_TOTAL or not data or len(data)!=a.get('size') or sha!=a.get('sha256') or code!=0:stop('build_artifact_invalid')
        seen.add(name);f=p/'out'/name
        with f.open('xb') as out:out.write(data)
        artifacts.append({'name':name,'bytes':len(data),'sha256':sha})
    return code,log,artifacts,bool(val.get('truncated'))
def stop_container(ad,i):
    try:
        with tempfile.TemporaryDirectory(prefix='astrid-container-cli-') as config:
            return subprocess.run(cli(ad,config)+['rm','-f','astrid-build-'+i],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,shell=False,timeout=8,env=cli_env(ad)).returncode==0
    except (OSError,subprocess.TimeoutExpired):return False
def run(p,q,ad,flag):
    proc=None;state='failed'
    try:
        q.update(state='running',startedAt=time.time());save(p,q)
        with tempfile.TemporaryDirectory(prefix='astrid-container-cli-') as config,tempfile.TemporaryFile(dir=p) as output:
            line=command_line(ad,p,q,config)
            proc=subprocess.Popen(line,stdin=subprocess.DEVNULL,stdout=output,stderr=subprocess.STDOUT,shell=False,env=cli_env(ad),creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0) if os.name=='nt' else 0)
            end=time.monotonic()+TIMEOUT
            while proc.poll() is None:
                if flag.wait(.08):state='cancelled';break
                if time.monotonic()>=end:state='timeout';break
                if output.tell()>MAX_OUTPUT:state='output_limit';break
            else:state='completed' if proc.returncode==0 else 'failed'
            if proc.poll() is None:
                removed=stop_container(ad,q['id']);proc.terminate()
                try:proc.wait(3)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
                if not removed:state='cleanup_required'
            output.seek(0);log=output.read(MAX_OUTPUT+1)
        artifacts=[];exitcode=proc.returncode;truncated=len(log)>MAX_OUTPUT
        if state=='completed':
            exitcode,display,artifacts,truncated=parse_result(p,log)
            state='completed' if exitcode==0 else 'timeout' if exitcode==124 else 'failed'
        else:display=log[:MAX_LOG].decode('utf8','replace')
        q.update(state=state,exitCode=exitcode,finishedAt=time.time(),log=display,artifacts=artifacts,outputTruncated=truncated)
    except Exception:
        if proc and proc.poll() is None:
            clean=stop_container(ad,q['id']);proc.kill();proc.wait()
            if not clean:state='cleanup_required'
        q.update(state=state,error='sandbox_execution_unavailable',finishedAt=time.time())
    finally:
        save(p,q)
        with LOCK:RUNS.pop(str(p),None)
def handle(db,folder,root,q):
    a=q.get('action');ad=backend()
    if a=='sandbox_catalog':return {'available':bool(root and inspect_adapter(ad)),'configured':ad is not None,'commands':list(COMMANDS),'image':ad[1] if ad else None,'timeoutSec':TIMEOUT,'maxFiles':MAX_FILES,'maxSnapshot':MAX_BYTES,'network':False}
    if a=='sandbox_list':
        items=[]
        for p in sorted(base(folder).iterdir(),key=lambda z:z.stat().st_mtime,reverse=True)[:30]:
            try:items.append(status(p))
            except (OSError,ValueError):continue
        return {'items':items}
    if a=='sandbox_prepare':
        if q.get('confirm')!='prepare-isolated-project-snapshot':stop('confirmation_required')
        if not root or not inspect_adapter(ad):stop('sandbox_adapter_unavailable')
        cmd=q.get('command');rel=q.get('cwd','.')
        if cmd not in COMMANDS or not isinstance(rel,str) or len(rel)>220 or Path(rel).is_absolute() or any(z=='..' for z in Path(rel).parts) or '\\' in rel or ':' in rel:stop('project_command_not_allowed')
        try:cwd=within(root,root/rel)
        except (OSError,ValueError):stop('cwd_outside_project')
        if not cwd.is_dir():stop('cwd_outside_project')
        normalized=str(cwd.relative_to(root)) or '.'
        i=key(q.get('requestId'));p=base(folder)/i
        with LOCK:
            if p.exists():
                old=status(p)
                if old['cwd']!=normalized or old['command']!=cmd or old['image']!=ad[1] or old.get('rootDigest')!=hashlib.sha256(str(root).encode()).hexdigest():stop('request_conflict')
                return {'job':old}
            if len(list(base(folder).iterdir()))>=100:stop('build_journal_limit')
            p.mkdir(mode=0o700)
            try:
                (p/'source').mkdir(mode=0o755);(p/'out').mkdir(mode=0o700)
                files=snapshot(cwd,p/'source')
                d=signature(files,cmd,ad[1],normalized)
                val={'id':i,'command':cmd,'argv':COMMANDS[cmd],'cwd':normalized,'rootDigest':hashlib.sha256(str(root).encode()).hexdigest(),'image':ad[1],'files':files,'digest':d,'state':'prepared','expiresAt':time.time()+900}
                save(p,val);return {'job':val}
            except Exception:
                shutil.rmtree(p,ignore_errors=True);raise
    p=record_path(folder,q.get('id'));val=status(p)
    if a=='sandbox_get':return {'job':val}
    if a=='sandbox_cancel':
        with LOCK:
            f=RUNS.get(str(p))
            if f:f.set()
            elif val['state'] in ('interrupted','cleanup_required') and ad and ad[1]==val['image']:
                if stop_container(ad,val['id']):val.update(state='cancelled',finishedAt=time.time());save(p,val)
        return {'job':status(p)}
    if a=='sandbox_start':
        if q.get('confirm')!='execute-isolated:'+val['digest']:stop('confirmation_required')
        if val['state']!='prepared':return {'job':val}
        if val['expiresAt']<time.time() or not root or val.get('rootDigest')!=hashlib.sha256(str(root).encode()).hexdigest() or not ad or ad[1]!=val['image'] or not inspect_adapter(ad):stop('sandbox_scope_expired')
        verify_snapshot(p,val)
        with LOCK:
            if RUNS:stop('sandbox_busy')
            flag=threading.Event();RUNS[str(p)]=flag;val['state']='queued';save(p,val)
            threading.Thread(target=run,args=(p,val,ad,flag),daemon=True,name='astrid-isolated-build').start()
        return {'job':val}
    if a=='sandbox_artifact':
        name=q.get('name');art=next((x for x in val.get('artifacts',[]) if x['name']==name),None)
        if q.get('confirm')!='copy-build-artifact' or not art:stop('confirmation_required')
        f=p/'out'/name;st=safe_stat(f)
        if st.st_size!=art['bytes'] or not stat.S_ISREG(st.st_mode):stop('artifact_changed')
        data=f.read_bytes();sha=hashlib.sha256(data).hexdigest()
        if sha!=art['sha256']:stop('artifact_changed')
        ref='doc:build:'+sha
        if not asset(db,{'action':'stat','ref':ref}):
            for i in range(0,len(data),PART):asset(db,{'action':'put','ref':ref,'size':len(data),'digest':sha,'mime':'application/octet-stream','part':i//PART,'data':base64.b64encode(data[i:i+PART]).decode()},private=True)
            asset(db,{'action':'finish','ref':ref,'digest':sha},private=True)
        return {'artifact':{**art,'ref':ref,'parts':(len(data)+PART-1)//PART}}
    stop('unknown_action')
