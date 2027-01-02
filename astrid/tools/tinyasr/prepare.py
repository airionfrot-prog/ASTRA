"""Install ONLY when explicitly run by an owner. No administrator access, shell
scripts, automatic first-run downloads, user files, or update of existing installs.
Target parent needs ~0.6 GB. Dependencies: git, stable Rust 2024 edition, C linker,
ffmpeg. Windows: Developer Command Prompt (cl + x86_64-pc-windows-msvc Rust).
"""
import argparse,gzip,hashlib,os,shutil,subprocess,tempfile
from pathlib import Path
COMMIT='82df8aaa266baacd80f54f80459028dd24e55b31'
MODELS={'en-ru-uk.tzf':'78ab8bfdf294829dcc804ec9403283bb9ce4e69483ea59812c49ea5934b7ee69','silero_vad.onnx':'f6f4407b41e05e277e7f5cfd9b9ae957b1dfe763c6076a934734c0b448e09b31','tinypar.tpar':'0a1d94dd4580a67ba3a38946ff66681e2640bf02e411604410a12b6103896ac9'}
def prepare(target):
    target=target.resolve()
    if target.exists():raise SystemExit('Choose a new, empty target path (nothing was overwritten).')
    cc='cl' if os.name=='nt' else 'cc'
    for tool in ('git','cargo',cc,'ffmpeg'):
        if not shutil.which(tool):raise SystemExit('Missing prerequisite: '+tool)
    target.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.astrid-asr-',dir=target.parent) as tmp:
        temp=Path(tmp);src=temp/'upstream'
        def run(*cmd):subprocess.run(cmd,cwd=src,check=True)
        subprocess.run(['git','clone','--filter=blob:none','--no-checkout','https://github.com/dkaraush/tinyasr.git',str(src)],check=True)
        run('git','sparse-checkout','init','--cone');run('git','sparse-checkout','set','include','src');run('git','checkout','--detach',COMMIT)
        got=subprocess.check_output(['git','rev-parse','HEAD'],cwd=src,text=True).strip()
        if got!=COMMIT:raise RuntimeError('source_revision_mismatch')
        run('cargo','build','--release','--offline','--features','c-api')
        dist=temp/'install';models=dist/'models';models.mkdir(parents=True)
        for name,expected in MODELS.items():
            checksum=hashlib.sha256();size=0
            with subprocess.Popen(['git','show','HEAD:models/'+name+'.gz'],cwd=src,stdout=subprocess.PIPE) as p:
                with gzip.GzipFile(fileobj=p.stdout) as z, (models/name).open('wb') as out:
                    while chunk:=z.read(1024*1024):
                        size+=len(chunk)
                        if size>128_000_000:raise RuntimeError('model_size_limit')
                        out.write(chunk);checksum.update(chunk)
                if p.wait()!=0 or checksum.hexdigest()!=expected:raise RuntimeError('model_integrity:'+name)
        exe=dist/'target/release';exe.mkdir(parents=True)
        shim=str(Path(__file__).with_name('astrid_transcribe.c').resolve())
        if os.name=='nt':
            run(cc,'/nologo','/O2','/std:c11','/I'+str(src/'include'),shim,str(src/'target/release/tinyasr.lib'),'/Fe:'+str(exe/'astrid_transcribe.exe'),'/link','ws2_32.lib','advapi32.lib','userenv.lib','bcrypt.lib','ntdll.lib')
        else:
            args=[cc,'-O2','-Wall','-I'+str(src/'include'),shim,str(src/'target/release/libtinyasr.a'),'-lpthread','-lm']
            if os.uname().sysname=='Linux':args+=['-ldl']
            run(*args,'-o',str(exe/'astrid_transcribe'))
        shutil.copyfile(src/'LICENSE',dist/'LICENSE-TinyASR.txt');(dist/'UPSTREAM.txt').write_text(COMMIT+'\n',encoding='utf8')
        dist.rename(target)
    print('Set ASTRID_TINYASR_ROOT to:',target)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('new_target',type=Path);prepare(p.parse_args().new_target)
