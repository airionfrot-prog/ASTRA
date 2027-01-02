"""Approved local OCR and archive-STT jobs. Source bytes remain untouched.
No URLs, model downloads, executables or files supplied by untrusted content.
"""
import base64, hashlib, io, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path
from core.application.runtime_entities import stop,txt,integer,get,save,link,event
def load_asset(db,ref,limit):
    r=db.execute('SELECT digest,size,mime,ready FROM astrid_assets WHERE ref=?',(txt(ref,180,True),)).fetchone()
    if not r or not r[3]:stop('asset_not_ready')
    if r[1]>limit:stop('asset_too_large')
    b=b''.join(x[0] for x in db.execute('SELECT bytes FROM astrid_asset_parts WHERE ref=? ORDER BY part',(ref,)))
    if len(b)!=r[1] or hashlib.sha256(b).hexdigest()!=r[0]:stop('asset_changed')
    return b,r[2]
def tiny_root():return Path(os.environ.get('ASTRID_TINYASR_ROOT','') or Path.home()/'.dsh/dsh-runtimes/tinyasr/src-repo')
def ffmpeg_path():
    # Same precedence as the worker, but reject missing/LFS pointer instead of
    # advertising a working archive adapter. No caller-supplied path.
    raw=os.getenv('ASTRID_FFMPEG');bundled=Path(__file__).resolve().parents[1]/'audio_win'/'ffmpeg.exe'
    if raw:
        p=Path(raw).expanduser();name=str(p) if p.is_absolute() else shutil.which(raw)
    else:
        name=str(bundled) if os.name=='nt' and bundled.is_file() and bundled.stat().st_size>10000 else shutil.which('ffmpeg')
    try:
        p=Path(name) if name else None
        if p and p.is_file() and p.stat().st_size>10000 and (os.name=='nt' or os.access(p,os.X_OK)):return str(p)
    except (OSError,ValueError):pass
    return None
def tiny_ready(db=None):
    from core.application.runtime_assets import ready,candidate
    return bool(ffmpeg_path()) and (candidate('tinyasr-batch') if db is None else ready(db,'tinyasr-batch'))
def ocr(db,q):
    d=get(db,q.get('id'));ref=d['meta'].get('photoRef') or d['meta'].get('assetRef')
    if not ref:stop('asset_not_ready')
    raw,mime=load_asset(db,ref,10*1024*1024);lang=q.get('lang','rus+eng')
    if lang not in ('rus','eng','rus+eng'):stop('unsupported_language')
    executable=shutil.which('tesseract')
    if not executable:stop('adapter_required:tesseract')
    try:
        from PIL import Image
        im=Image.open(io.BytesIO(raw))
        if im.format not in ('PNG','JPEG','WEBP') or im.width*im.height>20000000:stop('unsupported_image')
        img=io.BytesIO();im.convert('RGB').save(img,'PNG')
        langs=subprocess.run([executable,'--list-langs'],capture_output=True,timeout=10).stdout.decode(errors='replace').splitlines()
        if not all(s in langs for s in lang.split('+')):stop('ocr_language_not_installed')
        r=subprocess.run([executable,'stdin','stdout','-l',lang,'--psm','6'],input=img.getvalue(),capture_output=True,timeout=45)
        if r.returncode:stop('ocr_failed')
        text=r.stdout.decode()[:60000].strip()
    except (OSError,ValueError,subprocess.TimeoutExpired):
        from core.application.runtime_entities import RuntimeProblem
        if isinstance(sys.exc_info()[1],RuntimeProblem):raise
        stop('ocr_failed')
    return {'sourceId':d['id'],'revision':d['revision'],'timeMs':d['meta'].get('timeMs'),'page':d['meta'].get('page'),'text':text,'review':True,'provider':'tesseract','language':lang}
def transcribe(db,q):
    d=get(db,q.get('recordingId'))
    if d['kind']!='Recording':stop('invalid_kind')
    ffmpeg=ffmpeg_path()
    if not ffmpeg:stop('adapter_required:ffmpeg')
    if not tiny_ready(db):stop('adapter_required:verified_tinyasr')
    from core.application.runtime_assets import admitted
    _,manifest=admitted(db,'tinyasr-batch',keep=False)
    raw,_=load_asset(db,d['meta'].get('audioRef'),60*1024*1024)
    script=Path(__file__).resolve().parents[1]/'audio_win'/'lecture_media.py'
    if not script.is_file():stop('adapter_required:media-worker')
    with tempfile.TemporaryDirectory(prefix='astrid-transcript-') as tmp:
        folder=Path(tmp);(folder/'input').write_bytes(raw)
        try:r=subprocess.run([sys.executable,'-E','-s',str(script),tmp,'transcribe'],capture_output=True,timeout=300,env={**os.environ,'ASTRID_VERIFIED_TINYASR_BINARY':manifest['filenames']['binary'],'ASTRID_FFMPEG':ffmpeg})
        except subprocess.TimeoutExpired:stop('transcription_timeout')
    if r.returncode or len(r.stdout)>4000000:stop('transcription_failed')
    try:rows=[json.loads(line) for line in r.stdout.decode().splitlines() if line.strip()]
    except ValueError:stop('transcription_failed')
    if not rows or any(x.get('error') for x in rows) or not rows[-1].get('finished'):stop('transcription_failed')
    segments=[x for x in rows if 'text' in x];dur=round(rows[-1]['duration']*1000);ids=[]
    for j,x in enumerate(segments):
        a=integer(round(x['start']*1000),0,dur);b=integer(round(x['end']*1000) if 'end' in x else (round(segments[j+1]['start']*1000) if j+1<len(segments) else dur),a,dur)
        s=save(db,{'kind':'TranscriptSegment','title':d['title'],'body':txt(x['text'],20000,True),'meta':{'recordingId':d['id'],'subjectId':d['meta'].get('subjectId'),'timeMs':a,'endMs':b,'provider':'TinyASR/en-ru-uk','source':'audio','uncertain':True}})
        link(db,{'fromId':d['id'],'toId':s['id'],'kind':'contains'});ids.append(s['id'])
    event(db,'transcript.completed',d['id'],{'segments':len(ids),'durationMs':dur})
    return {'recordingId':d['id'],'segments':ids,'durationMs':dur,'provider':'TinyASR/en-ru-uk','originalPreserved':True}
