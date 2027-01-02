"""Read-only local repository inspection. No arbitrary commands, checkout or commit."""
from pathlib import Path
import argparse, os, subprocess, sys
def git(root, *args):
    env={**os.environ,'GIT_CONFIG_NOSYSTEM':'1','GIT_CONFIG_GLOBAL':os.devnull,'GIT_OPTIONAL_LOCKS':'0','TERM':'dumb','GIT_PAGER':'cat'}
    return subprocess.run(['git','-C',str(root),'-c','core.fsmonitor=false','--no-pager',*args],capture_output=True,env=env,timeout=45,check=True).stdout
def bounded(root,name):
    f=(root/name).resolve(strict=False)
    if f==root or root not in f.parents or any(s in ('.git','.env') for s in f.relative_to(root).parts):raise ValueError('path outside project or private')
    return f.relative_to(root).as_posix()
def main(argv=None):
    p=argparse.ArgumentParser(description='Inspect a repository selected by its owner. No commands from files are executed.')
    p.add_argument('--repo',type=Path,required=True);p.add_argument('action',choices=['status','files','diff','history']);p.add_argument('--path');a=p.parse_args(argv)
    root=a.repo.resolve(strict=True)
    if Path(os.fsdecode(git(root,'rev-parse','--show-toplevel')).strip()).resolve()!=root:raise ValueError('choose the root of your Git repository')
    if a.action=='files':out=git(root,'ls-files','--',':!.env',':!**/.env',':!*.pem',':!*.key')
    elif a.action=='status':out=git(root,'status','--porcelain=v2','--untracked-files=no')
    elif a.action=='history':out=git(root,'log','-20','--oneline','--no-decorate')
    else:
        if not a.path:raise ValueError('diff requires a single selected file')
        rel=bounded(root,a.path)
        if rel.lower().endswith(('.pem','.key','.pfx','.kdbx')):raise ValueError('private file excluded')
        out=git(root,'diff','--no-ext-diff','--no-textconv','HEAD','--',rel)
    if len(out)>2_000_000:raise ValueError('result too large; choose a smaller file')
    sys.stdout.buffer.write(out)
if __name__=='__main__':
    try:main()
    except (ValueError,subprocess.SubprocessError,OSError) as exc:raise SystemExit(str(exc))
