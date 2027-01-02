"""Fixed project diagnostics. Do not execute, import, or shell source code.
This process receives only an operator-configured root and a checked relative directory.
Run through project_console, with an isolated Python interpreter."""
import ast
import json
import os
import re
import stat
import sys
from pathlib import Path

SKIP={'.git','.svn','.hg','node_modules','vendor','dist','build','target','__pycache__','venv','env','credentials','secrets','private','.venv','.astrid','.ssh','.aws'}
LIMIT=1500
READ=512*1024
COMMANDS={'tree','python.syntax','json.syntax','manifests'}

def hidden(name):
    low=name.lower()
    return (low.startswith('.') or low in SKIP or low.startswith(('secret','credential','token','password','private_key')) or low.endswith(('.pem','.key','.pfx','.p12','.sqlite','.db','.jks','.kdbx','.env')))

def safe_stat(p):
    s=p.lstat()
    if stat.S_ISLNK(s.st_mode) or getattr(s,'st_file_attributes',0)&getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',0):raise ValueError('link')
    return s

def within(root,p):
    rel=p.relative_to(root)
    cur=root
    for bit in rel.parts:
        if hidden(bit):raise ValueError('excluded')
        cur/=bit
        safe_stat(cur)
    if p.resolve(strict=True)!=p:raise ValueError('link')
    return p

def read(root,p):
    within(root,p);s=safe_stat(p)
    if not stat.S_ISREG(s.st_mode) or s.st_size>READ:raise ValueError('file_limit')
    fd=os.open(str(p),os.O_RDONLY|getattr(os,'O_NOFOLLOW',0))
    with os.fdopen(fd,'rb') as f:
        before=os.fstat(f.fileno())
        if not stat.S_ISREG(before.st_mode) or (before.st_dev,before.st_ino)!=(s.st_dev,s.st_ino):raise ValueError('changed')
        data=f.read(READ+1)
        if len(data)>READ:raise ValueError('file_limit')
    return data.decode('utf-8-sig')

def unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError('duplicate key')
        out[k]=v
    return out

def run(root,base,cmd):
    if cmd not in COMMANDS:raise ValueError('invalid command')
    lines=[];processed=errors=skipped=visited=walked=0;truncated=False
    def add(text):
        nonlocal truncated
        if len(lines)<500 and len(text)<=500:lines.append(text)
        else:truncated=True
    for current,dirs,files in os.walk(base,topdown=True,followlinks=False):
        folder=Path(current)
        try:within(root,folder)
        except (OSError,ValueError):dirs[:]=[];continue
        walked+=1
        if walked>1000:truncated=True;break
        dirs[:]=sorted(x for x in dirs if not hidden(x))[:500]
        for name in sorted(files):
            if hidden(name):continue
            visited+=1
            if visited>LIMIT:truncated=True;break
            p=folder/name;rel=str(p.relative_to(root)).replace(os.sep,'/')
            # A filename can contain terminal control characters. Keep the output inert.
            rel=''.join(c if c.isprintable() else '?' for c in rel)[:300]
            try:
                s=safe_stat(p);within(root,p)
                if not stat.S_ISREG(s.st_mode):continue
                suffix=p.suffix.lower()
                if cmd=='tree':
                    processed+=1;add(rel+' · '+str(s.st_size)+' bytes');continue
                if cmd=='python.syntax' and suffix!='.py' or cmd=='json.syntax' and suffix!='.json' or cmd=='manifests' and name not in ('package.json','pyproject.toml','Cargo.toml'):continue
                text=read(root,p)
                if cmd=='python.syntax':ast.parse(text,filename='project.py',mode='exec')
                elif name=='package.json' or cmd=='json.syntax':
                    body=json.loads(text,object_pairs_hook=unique,parse_constant=lambda *_:(_ for _ in ()).throw(ValueError('constant')))
                    if cmd=='manifests':
                        if not isinstance(body,dict):raise ValueError('manifest object')
                        scripts=body.get('scripts',{})
                        if not isinstance(scripts,dict):raise ValueError('scripts type')
                        # Never print script values or execute package scripts.
                        add(rel+' · '+str(len(scripts))+' script names (not executed)')
                elif cmd=='manifests':
                    import tomllib
                    tomllib.loads(text)
                processed+=1
                if cmd!='manifests':add('OK '+rel)
            except SyntaxError as e:
                errors+=1;add('SYNTAX '+rel+':'+str(e.lineno or 0)+':'+str(e.offset or 0))
            except json.JSONDecodeError as e:
                errors+=1;add('JSON '+rel+':'+str(e.lineno)+':'+str(e.colno))
            except (UnicodeError,ValueError,RecursionError,OSError) as exc:
                if isinstance(exc,ValueError) and str(exc) in ('link','excluded','file_limit','changed') or isinstance(exc,OSError):
                    skipped+=1;add('SKIP '+rel)
                else:errors+=1;add('INVALID '+rel)
        if visited>LIMIT:break
    return dict(command=cmd,processed=processed,errors=errors,skipped=skipped,visited=visited,truncated=truncated,lines=lines,complete=not truncated)
if __name__=='__main__':
    root=Path(sys.argv[1]).resolve(strict=True);base=within(root,(root/sys.argv[2]).resolve(strict=True))
    result=run(root,base,sys.argv[3])
    sys.stdout.write(json.dumps(result,ensure_ascii=True,separators=(',',':')))
