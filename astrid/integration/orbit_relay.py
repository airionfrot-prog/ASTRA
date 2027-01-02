"""Owner-run, short-lived recording INBOX over TLS. No browser/session/agent bridge.
Default listen loopback, no discovery/publication, no outbound requests. No account credentials.
Run with ASTRID Python environment and an operator controlled HTTPS certificate."""
from __future__ import annotations
import argparse, base64, hashlib, hmac, ipaddress, json, os, re, secrets, ssl, sys, tempfile, time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from uuid import UUID
from typing import Optional
from core.adapters.storage import profile
from core.api.desktop import dispatch
from core.application.runtime_entities import RuntimeProblem
CHUNK=768*1024;MAX=128*1024*1024; TOTAL=256*1024*1024
MIMES={'audio/mp4','audio/mpeg','audio/wav','audio/webm','image/png','image/jpeg','image/webp'}
class Relay:
    def __init__(self,folder,tmp,token,lifetime=1200,share=None,conversation=None,voice_only=False,records_grant=None,records_only=False):
        self.folder=Path(folder);self.tmp=Path(tmp);self.token=token;self.end=time.monotonic()+lifetime
        self.staged={};self.total=0;self.share=None;self.incremental_plans={}
        self.conversation=str(UUID(conversation)) if conversation else None;self.voice_only=voice_only
        self.records_grant=str(UUID(records_grant)) if records_grant else None;self.records_only=records_only
        if bool(self.records_grant)!=bool(records_only) or records_only and (voice_only or conversation or share):raise ValueError('records-only requires one selected grant and no other scope')
        if self.records_grant:
            from core.application.runtime_record_sync import grant
            with profile(self.folder) as db:grant(db,self.records_grant)
        if voice_only and (not self.conversation or share):raise ValueError('voice-only requires one shared conversation and no file')
        if self.conversation:
            from core.application.runtime_conversation import session
            with profile(self.folder) as db:session(db,self.conversation,True)
        if share:
            chosen=Path(share).resolve(strict=True)
            if not chosen.is_file():raise ValueError('invalid share file')
            with chosen.open('rb') as src, tempfile.NamedTemporaryFile(dir=self.tmp,delete=False) as dst:
                f=Path(dst.name);before=os.fstat(src.fileno());left=before.st_size
                try:
                    if not 0<=left<=MAX:raise ValueError('invalid share size')
                    while left:
                        b=src.read(min(left,CHUNK))
                        if not b:raise ValueError('share changed')
                        dst.write(b);left-=len(b)
                    after=os.fstat(src.fileno())
                    if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):raise ValueError('share changed')
                except BaseException:f.unlink(missing_ok=True);raise
            self.share=f
    def talk(self,request=None):
        self.check_time()
        if not self.conversation:raise ValueError('no conversation published')
        from core.application.runtime_conversation import remote
        with profile(self.folder) as db:return remote(db,self.conversation,request)
    def runs(self,request=None):
        self.check_time()
        if not self.conversation:raise ValueError('no conversation published')
        from core.application.runtime_conversation import remote_runs
        with profile(self.folder) as db:return remote_runs(db,self.conversation,request)
    def records(self,request=None):
        self.check_time()
        if not self.records_only or not self.records_grant:raise ValueError('record sync scope denied')
        from core.application.runtime_record_sync import remote_state,submit
        with profile(self.folder) as db:
            with db:
                db.execute('BEGIN IMMEDIATE')
                return remote_state(db,self.records_grant) if request is None else submit(db,self.records_grant,request)
    def check_time(self):
        if time.monotonic()>self.end:raise ValueError('session expired')
    def put(self,digest,mime,size,stream):
        self.check_time()
        if not re.fullmatch('[a-f0-9]{64}',digest) or mime not in MIMES or not 1<=size<=MAX or self.total+size>TOTAL or len(self.staged)>256:raise ValueError('input or session limit')
        with tempfile.NamedTemporaryFile(dir=self.tmp,delete=False) as out:
            f=Path(out.name);h=hashlib.sha256();left=size
            try:
                while left:
                    self.check_time();b=stream.read(min(left,CHUNK))
                    if not b:raise ValueError('incomplete')
                    out.write(b);h.update(b);left-=len(b)
                if h.hexdigest()!=digest:raise ValueError('content mismatch')
            except BaseException:f.unlink(missing_ok=True);raise
        old=self.staged.get(digest)
        if old:
            f.unlink()
            if old[1:]!=(size,mime):raise ValueError('conflicting blob')
            return
        self.staged[digest]=(f,size,mime);self.total+=size
    def commit(self,q):
        self.check_time()
        if not isinstance(q,dict) or set(q)-{'id','title','audio','durationMs','marks','recordedAt'}:raise ValueError('unexpected fields')
        rawid=str(UUID(q['id']));title=q['title'].strip();duration=q['durationMs'];marks=q['marks'];stamp=q.get('recordedAt')
        if not isinstance(title,str) or not 1<=len(title)<=250 or type(duration)!=int or not 0<duration<=604800000 or type(stamp)!=int or not 0<stamp<10**13 or not isinstance(marks,list) or len(marks)>500:raise ValueError('recording fields')
        aud=q['audio'];needed={aud}
        if aud not in self.staged or not self.staged[aud][2].startswith('audio/'):raise ValueError('audio not supplied to this session')
        seen=set();normal=[]
        for m in marks:
            if not isinstance(m,dict) or set(m)-{'id','timeMs','text','photo'}:raise ValueError('mark fields')
            mid=str(UUID(m['id']))
            if mid in seen:raise ValueError('duplicate mark')
            seen.add(mid)
            if type(m['timeMs'])!=int or not 0<=m['timeMs']<=duration or not isinstance(m.get('text',''),str) or len(m.get('text',''))>2000:raise ValueError('mark')
            if m.get('photo'):
                v=m['photo']
                if v not in self.staged or not self.staged[v][2].startswith('image/'):raise ValueError('photo not supplied to this session')
                needed.add(v)
            normal.append({'id':mid,'timeMs':m['timeMs'],'text':m.get('text',''),'photo':m.get('photo')})
        marks=normal
        digest=hashlib.sha256(json.dumps([title,aud,duration,stamp,marks],ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
        with profile(self.folder) as db:
            key='orbit:manifest:'+rawid
            from orbit_incremental import load,normalize,valid_completed,original_stat,receipt_entity
            from core.application.runtime_entities import native,sensitive
            old=db.execute('SELECT v FROM rt_state WHERE k=?',(key,)).fetchone()
            state=load(db,rawid)
            if state:
                if not state.get('recordingId') or state.get('manifestDigest')!=digest:raise ValueError('recording review required; use incremental protocol')
                n,_,header=normalize(q);valid_completed(db,state,n,header)
                if any(not original_stat(db,'media:'+h,h) for h in needed):raise ValueError('stored source requires review')
                return state['receipt']
            if old:
                if old[0]!=digest:raise ValueError('recording manifest conflict')
                previous=receipt_entity(db,'orbit-upload:'+rawid+':start')
                live=native(db,previous['id']) if previous else None
                if not live or sensitive(db,live['id']) or live['title']!=title:raise ValueError('recording review required')
                # A legacy retry can never recreate a removed or changed mark.
                for m in marks:
                    prev=receipt_entity(db,'orbit-upload:'+rawid+':mark:'+m['id'])
                    if not prev:raise ValueError('recording review required')
                    marker=native(db,prev['id']);photo='media:'+m['photo'] if m.get('photo') else None
                    if not marker or sensitive(db,marker['id']) or marker['body']!=m['text'] or marker['meta'].get('timeMs')!=m['timeMs'] or marker['meta'].get('photoRef')!=photo:raise ValueError('recording review required')
            if not old:
                with db:db.execute('INSERT INTO rt_state VALUES(?,?)',(key,digest))

            def call(op,action,**kw):return dispatch(db,self.folder,dict(op=op,action=action,**kw))
            for dg in sorted(needed):
                self.check_time()
                path,size,mime=self.staged[dg];ref='media:'+dg
                existing=call('asset','stat',ref=ref)
                if not existing or existing.get('digest')!=dg:
                    with path.open('rb') as f:
                        part=0
                        while b:=f.read(CHUNK):
                            self.check_time();call('asset','put',ref=ref,digest=dg,size=size,mime=mime,part=part,data=base64.b64encode(b).decode());part+=1
                    call('asset','finish',ref=ref,digest=dg)
                s=call('asset','stat',ref=ref)
                if not s or s['size']!=size or s['digest']!=dg:raise ValueError('original not verified')
            # Stable logical source ID. Duplicate retry resolves to the same stored object.
            prefix='orbit-upload:'+rawid+':'
            r=call('runtime','recording.begin',requestId=prefix+'start',title=title,audioRef='media:'+aud,offline=True)['recording'];rid=r['id']
            for m in marks:
                call('runtime','recording.mark',requestId=prefix+'mark:'+m['id'],recordingId=rid,timeMs=m['timeMs'],text=m.get('text',''),**({'photoRef':'media:'+m['photo']} if m.get('photo') else {}))
            r=call('runtime','recording.finish',requestId=prefix+'finish',recordingId=rid,durationMs=duration)['recording']
            # Never export entity/revision bodies. Only IDs for the just-submitted recording.
            snap=call('runtime','entity.get',id=rid)['entity']
            if snap['meta'].get('capturedAtMs') is None:
                call('runtime','entity.save',requestId=prefix+'capture-date',entity={**snap,'meta':{**snap['meta'],'capturedAtMs':stamp,'device':'Android ORBIT'}})
        return {'id':rid,'sha256':aud,'size':self.staged[aud][1],'marks':len(marks)}
def handler(relay):
    class Inbox(BaseHTTPRequestHandler):
        server_version='ASTRID';sys_version='';timeout=20
        def log_message(self,*a):pass
        def reply(self,status,data):
            b=json.dumps(data,ensure_ascii=False).encode();self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Content-Length',str(len(b)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(b)
        def auth(self):
            if time.monotonic()>relay.end:self.reply(410,{'error':'session_expired'});return False
            if self.headers.get('Origin') or len(self.headers.get_all('Authorization') or [])!=1 or not hmac.compare_digest(self.headers.get('Authorization','').encode(),('Bearer '+relay.token).encode()):self.reply(403,{'error':'not_authorized'});return False
            return True
        def do_GET(self):
            if not self.auth():return
            if relay.records_only:
                if self.path!='/v1/records':return self.reply(403,{'error':'scope_denied'})
                try:return self.reply(200,relay.records())
                except (RuntimeProblem,ValueError):return self.reply(403,{'error':'record_sync_grant_unavailable'})
                except (OSError,RuntimeError):return self.reply(503,{'error':'storage_unavailable'})
            if self.path=='/v1/conversation/runs':
                try:return self.reply(200,relay.runs())
                except (RuntimeProblem,ValueError):return self.reply(403,{'error':'conversation_not_shared'})
                except (OSError,RuntimeError):return self.reply(503,{'error':'storage_unavailable'})
            if self.path=='/v1/conversation':
                try:return self.reply(200,relay.talk())
                except (RuntimeProblem,ValueError):return self.reply(403,{'error':'conversation_not_shared'})
                except (OSError,RuntimeError):return self.reply(503,{'error':'storage_unavailable'})
            if relay.voice_only or self.path!='/v1/shared' or not relay.share:return self.reply(404,{'error':'no_file_published'})
            with relay.share.open('rb') as f:
                self.send_response(200);self.send_header('Content-Type','application/octet-stream');self.send_header('Content-Length',str(os.fstat(f.fileno()).st_size));self.send_header('Cache-Control','no-store');self.end_headers()
                while b:=f.read(CHUNK):
                    relay.check_time();self.wfile.write(b)
        def do_POST(self):
            if not self.auth():return
            try:
                if self.headers.get('Transfer-Encoding') or len(self.headers.get_all('Content-Length') or [])!=1:raise ValueError('length required')
                n=int(self.headers['Content-Length'])
                if relay.records_only:
                    if self.path!='/v1/records/propose':return self.reply(403,{'error':'scope_denied'})
                    if not 0<n<=32000 or self.headers.get_content_type()!='application/json':return self.reply(400,{'error':'record_sync_invalid_proposal'})
                    try:return self.reply(200,relay.records(json.loads(self.rfile.read(n))))
                    except (ValueError,TypeError,KeyError,AttributeError,RuntimeProblem,OverflowError):return self.reply(409,{'error':'record_sync_review_required'})
                if self.path=='/v1/conversation/run':
                    if not 0<n<=4000 or self.headers.get_content_type()!='application/json':return self.reply(400,{'error':'run_not_accepted'})
                    try:return self.reply(200,relay.runs(json.loads(self.rfile.read(n))))
                    except (ValueError,TypeError,KeyError,AttributeError,RuntimeProblem,OverflowError):return self.reply(403,{'error':'run_scope_denied'})
                if self.path=='/v1/conversation/turn':
                    if not 0<n<=60000 or self.headers.get_content_type()!='application/json':return self.reply(400,{'error':'turn_not_accepted'})
                    try:
                        body=json.loads(self.rfile.read(n))
                        if not isinstance(body,dict):raise ValueError('invalid turn')
                        return self.reply(200,relay.talk(body))
                    except (ValueError,TypeError,KeyError,AttributeError,RuntimeProblem,OverflowError):return self.reply(400,{'error':'turn_not_accepted'})
                if relay.voice_only:return self.reply(403,{'error':'scope_denied'})
                if self.path=='/v1/recording/plan' and 0<n<=150000 and self.headers.get_content_type()=='application/json':
                    from orbit_incremental import negotiate
                    try:return self.reply(200,negotiate(relay,json.loads(self.rfile.read(n))))
                    except (ValueError,TypeError,KeyError,AttributeError,RuntimeProblem,OverflowError):return self.reply(409,{'error':'recording_review_required'})
                if self.path=='/v1/recording/apply' and 0<n<=4000 and self.headers.get_content_type()=='application/json':
                    from orbit_incremental import apply
                    try:return self.reply(200,apply(relay,json.loads(self.rfile.read(n))))
                    except (ValueError,TypeError,KeyError,AttributeError,RuntimeProblem,OverflowError):return self.reply(409,{'error':'recording_review_required'})
                if self.path.startswith('/v1/blob/'):
                    relay.put(self.path.removeprefix('/v1/blob/'),self.headers.get_content_type(),n,self.rfile)
                    return self.reply(200,{'staged':True})
                if self.path=='/v1/recording' and 0<n<=150000 and self.headers.get_content_type()=='application/json':return self.reply(200,relay.commit(json.loads(self.rfile.read(n))))
                return self.reply(404,{'error':'unknown_action'})
            except (ValueError,TypeError,KeyError,AttributeError,RuntimeProblem,OverflowError):return self.reply(400,{'error':'recording_not_accepted'})
            except (OSError,RuntimeError):return self.reply(503,{'error':'storage_unavailable'})
    return Inbox
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--profile',required=True,type=Path);p.add_argument('--cert',required=True);p.add_argument('--key',required=True);p.add_argument('--bind',default='127.0.0.1');p.add_argument('--port',type=int,default=9448);p.add_argument('--share',type=Path,help='One file specifically chosen by the owner for downloading by the paired phone');p.add_argument('--conversation',help='Only one explicit owner-shared voice session UUID');p.add_argument('--voice-only',action='store_true',help='Do not authorize recording uploads or file downloads');p.add_argument('--records-grant',help='Explicit owner-approved selected record grant UUID');p.add_argument('--records-only',action='store_true',help='Only selected record snapshots and owner-review candidates, no media/voice/files');a=p.parse_args(argv)
    ip=ipaddress.ip_address(a.bind)
    if ip.version!=4 or ip.is_unspecified or not (ip.is_loopback or ip in ipaddress.ip_network('10.0.0.0/8') or ip in ipaddress.ip_network('172.16.0.0/12') or ip in ipaddress.ip_network('192.168.0.0/16') or ip in ipaddress.ip_network('100.64.0.0/10')):p.error('choose an explicit loopback, LAN or tailnet interface; not a public IP')
    if not a.profile.is_dir():p.error('existing profile directory required')
    with tempfile.TemporaryDirectory(prefix='astrid-orbit-') as tmp:
        token=secrets.token_urlsafe(32);r=Relay(a.profile,tmp,token,share=a.share,conversation=a.conversation,voice_only=a.voice_only,records_grant=a.records_grant,records_only=a.records_only)
        context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);context.minimum_version=ssl.TLSVersion.TLSv1_2;context.load_cert_chain(a.cert,a.key)
        with HTTPServer((a.bind,a.port),handler(r)) as srv:
            srv.socket=context.wrap_socket(srv.socket,server_side=True);srv.timeout=1
            if not sys.stdout.isatty():p.error('print the short-lived pairing secret only in your interactive terminal')
            print('Сеанс одного профиля ASTRID на 20 минут.'+(' Только выбранные записи и предложения правок.' if a.records_only else ' Только выбранный голосовой диалог.' if a.voice_only else ' Связанный телефон вправе загрузить записи.')+(' Доступен вручную выбранный файл.' if a.share else ' Никакие файлы ПК не выдаются.')+(' Доступен только один выбранный диалог.' if a.conversation else ''));print('Код сопряжения:',token,flush=True)
            while time.monotonic()<r.end:srv.handle_request()
if __name__=='__main__':main()
