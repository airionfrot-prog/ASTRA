"""Optional local Russian/English speech synthesis from explicitly selected source.
Never invokes a website or a shell; no impersonation, training or voice cloning.
"""
import base64,ctypes,hashlib,io,os,shutil,subprocess,tempfile,wave
from pathlib import Path
from importlib.util import find_spec
from threading import Lock
from core.application.runtime_entities import stop,txt,get,save,link,integer
from core.application.library import asset,PART
LOCK=Lock()
def ready():return bool(shutil.which('espeak-ng') or find_spec('espeakng_loader'))
def wav(text,language,speed):
    cli=shutil.which('espeak-ng')
    if cli:
        with tempfile.TemporaryDirectory(prefix='astrid-tts-') as tmp:
            dst=Path(tmp)/'speech.wav'
            try:r=subprocess.run([cli,'-b','1','-v',language,'-s',str(speed),'-w',str(dst),'--stdin'],input=text.encode(),capture_output=True,timeout=45)
            except (OSError,subprocess.SubprocessError):stop('speech_synthesis_error')
            if r.returncode or not dst.is_file() or dst.stat().st_size>30_000_000:stop('speech_synthesis_error')
            return dst.read_bytes()
    try:
        import espeakng_loader as loader
    except ImportError:stop('adapter_required:espeak-ng')
    b=text.encode()+b'\0'
    with LOCK:
        lib=ctypes.CDLL(loader.get_library_path())
        datadir=Path(loader.get_data_path()).parent
        rate=lib.espeak_Initialize(2,0,os.fsencode(datadir),0)
        if rate<=0:stop('speech_synthesis_error')
        chunks=[];size=0;limit=30_000_000
        callbacktype=ctypes.CFUNCTYPE(ctypes.c_int,ctypes.POINTER(ctypes.c_short),ctypes.c_int,ctypes.c_void_p)
        @callbacktype
        def cb(data,n,events):
            nonlocal size
            if data:
                size+=2*n
                if size>limit:return 1
                chunks.append(ctypes.string_at(data,2*n))
            return 0
        try:
            if lib.espeak_SetVoiceByName(language.encode())!=0:stop('speech_voice_missing')
            lib.espeak_SetParameter(1,speed,0);lib.espeak_SetSynthCallback(cb)
            if lib.espeak_Synth(ctypes.c_char_p(b),len(b),0,1,0,1,None,None)!=0:stop('speech_synthesis_error')
            lib.espeak_Synchronize()
        finally:lib.espeak_Terminate()
    if not chunks or size>limit:stop('speech_synthesis_error')
    out=io.BytesIO()
    with wave.open(out,'wb') as w:w.setparams((1,2,rate,0,'NONE','NONE'));w.writeframes(b''.join(chunks))
    return out.getvalue()
def synthesize(db,q):
    d=get(db,q.get('id'));language=q.get('language','ru');speed=integer(q.get('speed',160),90,300)
    if language not in ('ru','en'):stop('unsupported_language')
    if d['kind'] not in ('Note','Source','Memory','TranscriptSegment','Term','Task'):stop('invalid_kind')
    text=txt(d['body'],12000,True);raw=wav(text,language,speed);sha=hashlib.sha256(raw).hexdigest();ref='media:tts:'+sha
    if not asset(db,dict(action='stat',ref=ref)):
        for pos in range(0,len(raw),PART):
            asset(db,dict(action='put',ref=ref,digest=sha,size=len(raw),mime='audio/wav',part=pos//PART,data=base64.b64encode(raw[pos:pos+PART]).decode()))
        asset(db,dict(action='finish',ref=ref,digest=sha))
    with wave.open(io.BytesIO(raw)) as w:duration=round(1000*w.getnframes()/w.getframerate())
    aud=save(db,dict(kind='Artifact',title=d['title']+' · озвучено',meta={'sourceId':d['id'],'sourceRevision':d['revision'],'assetRef':ref,'mime':'audio/wav','durationMs':duration,'provider':'eSpeak NG','synthetic':True,'language':language}))
    if not d.get('origin'):link(db,dict(fromId=d['id'],toId=aud['id'],kind='narration'))
    return {'artifactId':aud['id'],'sourceId':d['id'],'durationMs':duration,'mime':'audio/wav','provider':'eSpeak NG','synthetic':True}
