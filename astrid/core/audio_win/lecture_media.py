"""Turn a local media upload into seekable Opus and timed TinyASR blocks."""
import json, os, sys, subprocess, shutil, math, array
from pathlib import Path

directory=Path(sys.argv[1])
# LFS may leave a pointer instead of the bundled Windows binary.
bundled=Path(__file__).with_name('ffmpeg.exe')
is_binary=bundled.is_file() and bundled.stat().st_size>10000
ffmpeg=os.environ.get('ASTRID_FFMPEG') or (str(bundled) if os.name=='nt' and is_binary else shutil.which('ffmpeg') or str(bundled))
runtime=Path(os.environ.get('ASTRID_TINYASR_ROOT') or Path.home()/'.dsh/dsh-runtimes/tinyasr/src-repo')
models=runtime/'models'
tiny=runtime/'target'/'release'/('tinyasr_transcribe.exe' if os.name=='nt' else 'tinyasr_transcribe')
if not tiny.is_file():tiny=runtime/'target'/'release'/('astrid_transcribe.exe' if os.name=='nt' else 'astrid_transcribe')
# App callers bind the exact pre-verified executable name; no silent legacy fallback.
verified=os.environ.get('ASTRID_VERIFIED_TINYASR_BINARY')
if verified:
    names={('tinyasr_transcribe.exe' if os.name=='nt' else 'tinyasr_transcribe'),('astrid_transcribe.exe' if os.name=='nt' else 'astrid_transcribe')}
    if verified not in names:raise ValueError('verified_runtime_mismatch')
    tiny=runtime/'target'/'release'/verified
pcm=directory/'block.f32'
output=directory/'stream.webm'
flags=getattr(subprocess,'CREATE_NO_WINDOW',0)
def report(**data):
    print(json.dumps(data,ensure_ascii=True),flush=True)

def transcribe(chunk,t):
    pcm.write_bytes(chunk)
    task=subprocess.run([tiny,models/'en-ru-uk.tzf',models/'silero_vad.onnx',models/'tinypar.tpar','ru',pcm,'4'],
            stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=flags,timeout=140,check=True)
    ans=json.loads(task.stdout.decode('utf8'))
    if 'wordGroups' in ans:
        for group in ans['wordGroups']:
            if not isinstance(group,list):raise ValueError('invalid_asr_output')
            times=[w for w in group if isinstance(w,dict) and isinstance(w.get('text'),str) and w['text'].strip()]
            if not times:continue
            words=''.join(('' if not i or w.get('join') else ' ')+w['text'] for i,w in enumerate(times)).strip()
            a=max(0,min(float(times[0]['start']),len(chunk)/64000));b=max(a,min(float(times[-1]['end']),len(chunk)/64000))
            if words:report(start=round(t+a,3),end=round(t+b,3),text=words[:9000])
    else:
        words=ans['text'].strip()
        if words:report(start=round(t,2),text=words[:9000])

def main():
    args=[ffmpeg,'-nostdin','-v','error','-y','-protocol_whitelist','file,pipe',
          '-format_whitelist','mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,ogg,wav,mp3,flac,aac,asf,avi,mpeg,mpegts,flv,amr,aiff,ac3',
          '-i',directory/'input','-map','0:a:0','-vn','-sn','-dn','-ac','1','-ar','16000','-f','f32le','pipe:1']
    if sys.argv[2]=='import':
        args.extend(['-map','0:a:0','-vn','-sn','-dn','-map_metadata','-1','-ac','1','-ar','48000','-c:a','libopus','-b:a','80k',output])
    with subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=flags) as stream:
        samples=bytearray()
        peaks=[]
        length=0
        try:
            while True:
                block=stream.stdout.read(6400)
                if not block:break
                samples.extend(block)
                volume=rms(block)
                peaks.append(min(100,int(100*(volume/11000)**.5)))
                length+=len(block)
                if length>64000*14400 or output.exists() and output.stat().st_size>134217728:raise ValueError('limit')
                if len(samples)>=64000*26 or len(samples)>=64000*12 and volume<240:
                    if sys.argv[2]!='peaks':transcribe(samples,(length-len(samples))/64000)
                    samples.clear()
                    report(time=length/64000)
            if stream.wait()!=0 or not length:raise ValueError('no_audio')
            if samples and sys.argv[2]!='peaks':transcribe(samples,(length-len(samples))/64000)
            stride=max(1,(len(peaks)+1199)//1200)
            report(finished=True,duration=length/64000,peaks=[max(peaks[i:i+stride]) for i in range(0,len(peaks),stride)])
        finally:
            if stream.poll() is None:stream.kill()

def rms(block):
    # ffmpeg emits little-endian float32. Avoid removed audioop dependency (Python >= 3.13).
    samples=array.array('f')
    samples.frombytes(block)
    if sys.byteorder!='little':
        samples.byteswap()
    if not samples:
        return 0
    return math.isqrt(sum(int(max(-1,min(1,x))*32767)**2 for x in samples)//len(samples))

try:
    main()
except ValueError as exc:
    report(error='limit' if str(exc)=='limit' else 'no_audio')
except Exception:
    report(error='transcription')

