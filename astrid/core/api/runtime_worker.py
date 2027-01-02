"""One worker per explicitly selected profile, independent of chat/renderer.
A separate advisory SQLite gate prevents concurrent workers. Heartbeat contains
no paths, model text or credentials; it proves recent execution, not service reachability.
"""
import argparse,json,os,sqlite3,sys,time,tempfile
from contextlib import closing
from pathlib import Path
from core.adapters.storage import profile
from core.application.runtime import tick

_last={}
def heartbeat(folder,mode,phase,force=False):
    now=time.time();key=(str(folder),mode)
    if not force and now-_last.get(key,0)<10:return
    started=None
    try:
        import psutil
        started=psutil.Process(os.getpid()).create_time()
    except (ImportError,OSError,RuntimeError):pass
    data={'epoch':now,'mode':mode,'phase':phase,'pid':os.getpid(),'started':started}
    try:
        with tempfile.NamedTemporaryFile(mode='w',encoding='utf8',dir=folder,prefix='worker-health-',delete=False) as f:
            name=f.name;json.dump(data,f,separators=(',',':'))
        try:os.replace(name,Path(folder)/'worker-health.json')
        finally:
            try:os.unlink(name)
            except FileNotFoundError:pass
        _last[key]=now
    except OSError:pass

def iteration(folder,mode='test-worker'):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    with closing(sqlite3.connect(folder/'runtime-worker.sqlite',timeout=0)) as gate:
        try:gate.execute('BEGIN EXCLUSIVE')
        except sqlite3.OperationalError:return {'worked':False,'busy':True}
        heartbeat(folder,mode,'checking')
        calendar=folder/'calendar.sqlite'
        if not calendar.is_file():
            with profile(folder):pass
        with closing(sqlite3.connect(calendar,timeout=4)) as db:
            db.execute('PRAGMA foreign_keys=ON')
            if db.execute('PRAGMA user_version').fetchone()[0]!=12:return {'worked':False,'migrationPending':True}
            with db:
                result=tick(db,folder)
                heartbeat(folder,mode,'completed' if result.get('worked') else 'idle',force=bool(result.get('worked')))
                return result

def requested_restart(folder):
    # The owning host names exactly its own child. A restart is cooperative
    # between iterations; no signals or termination of a running mutation.
    p=Path(folder)/'worker-restart.json'
    try:
        info=p.lstat()
        if p.is_symlink() or getattr(info,'st_file_attributes',0)&0x400 or info.st_size>4096:return False
        x=json.loads(p.read_text(encoding='utf8'))
        if x.get('pid')!=os.getpid() or not 0<=time.time()-float(x.get('at',0))<3600:return False
        p.unlink();return True
    except (OSError,ValueError,TypeError,AttributeError):return False

def main(argv=None):
    p=argparse.ArgumentParser(description='ASTRID local profile worker (no network listener; no implicit selection)')
    p.add_argument('--profile',help='Absolute explicitly selected ASTRID data directory')
    group=p.add_mutually_exclusive_group();group.add_argument('--once',action='store_true');group.add_argument('--status',action='store_true')
    args=p.parse_args(argv);raw=args.profile or os.environ.get('ASTRID_DATA_DIR','')
    if not raw or not Path(raw).expanduser().is_absolute():p.error('select an absolute --profile or ASTRID_DATA_DIR; no default profile opened')
    folder=Path(raw).expanduser().resolve()
    if args.status:
        from core.application.runtime_setup import worker_status
        print(json.dumps(worker_status(folder),ensure_ascii=False),flush=True);return 0
    os.environ['ASTRID_DATA_DIR']=str(folder)
    mode='dsh-worker' if os.getenv('ASTRID_HOST_KIND')=='dsh' else 'standalone-worker'
    while True:
        if not args.once and requested_restart(folder):
            heartbeat(folder,mode,'restarting',force=True);return 0
        result={}
        try:
            result=iteration(folder,mode)
            if result.get('worked') and not args.once:print('updated',flush=True)
        except (sqlite3.Error,OSError,RuntimeError,ValueError):
            # Never log model text, tokens or local paths.
            if args.once:print(json.dumps({'worked':False,'error':'worker_iteration_failed'}),flush=True);return 1
        if args.once:
            print(json.dumps({k:bool(result.get(k)) for k in ('worked','busy','migrationPending')}),flush=True);return 0
        time.sleep(0.3 if result.get('worked') else 2)
if __name__=='__main__':raise SystemExit(main())
