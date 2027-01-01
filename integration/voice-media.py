"""Turn a local media upload into seekable Opus and timed TinyASR blocks."""
import json, os, sys, subprocess, audioop
from pathlib import Path

directory=Path(sys.argv[1])
ffmpeg=Path(__file__).with_name('ffmpeg.exe')
models=Path.home()/'.dsh/dsh-runtimes/tinyasr/src-repo/models'
tiny=models.parent/'target/release/tinyasr_transcribe.exe'
pcm=directory/'block.f32'
output=directory/'stream.webm'
flags=subprocess.CREATE_NO_WINDOW
def report(**data):
    print(json.dumps(data,ensure_ascii=True),flush=True)

def transcribe(chunk,t):
    pcm.write_bytes(chunk)
    task=subprocess.run([tiny,models/'en-ru-uk.tzf',models/'silero_vad.onnx',models/'tinypar.tpar','ru',pcm,'4'],
            stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=flags,timeout=140,check=True)
    words=json.loads(task.stdout.decode('utf8'))['text'].strip()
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
                volume=audioop.rms(convert(block),2)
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

def convert(block):
    import array
    return array.array('h',(int(max(-1,min(1,x))*32767) for x in array.array('f',block))).tobytes()

try:
    main()
except ValueError as exc:
    report(error='limit' if str(exc)=='limit' else 'no_audio')
except Exception:
    report(error='transcription')

