"""Owner UI through production desktop with actual selected-record HTTPS relay.
The phone peer uses the same protocol as PhoneRecords, not an Android emulator.
"""
import functools,http.client,json,os,secrets,ssl,subprocess,sys,tempfile,threading,time
from pathlib import Path
from uuid import uuid4
from http.server import HTTPServer,ThreadingHTTPServer,SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright,expect
here=Path(__file__).resolve().parents[1]
core=Path(os.environ.get('ASTRID_QA_CORE',here.parents[1]))
sys.path[:0]=[str(core),str(core/'integration')]
from orbit_relay import Relay,handler
out=Path(os.environ.get('ASTRID_QA_OUT','/tmp/ast-orbit-selected'));out.mkdir(parents=True,exist_ok=True)
csp=json.loads((here/'src-tauri/tauri.conf.json').read_text())['app']['security']['csp']
class H(SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
 def end_headers(self):self.send_header('Content-Security-Policy',csp);return super().end_headers()
with tempfile.TemporaryDirectory() as tmp:
 t=Path(tmp);folder=t/'profile';folder.mkdir();blobs=t/'blobs';blobs.mkdir()
 proc=subprocess.Popen([os.getenv('ASTRID_QA_PYTHON',sys.executable),'-c',"from pathlib import Path;import sys;from core.api.desktop import serve;serve(Path(sys.argv[1]))",str(folder)],cwd=core,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,encoding='utf8')
 lock=threading.Lock()
 def call(q):
  with lock:
   proc.stdin.write(json.dumps(q,ensure_ascii=False)+'\n');proc.stdin.flush();s=proc.stdout.readline()
   if not s:raise RuntimeError('core died '+proc.stderr.read())
   return json.loads(s)
 def rpc(action,**q):return call({'op':'runtime','action':action,'requestId':str(uuid4()),**q})
 def save(kind,title,body='',meta=None,**kw):return rpc('entity.save',entity=dict(kind=kind,title=title,body=body,meta=meta or {},**kw))['entity']
 def entity(id):return rpc('entity.get',id=id)['entity']
 n=save('Note','ORBIT QA note','Original note');task=save('Task','ORBIT QA task','Task original',{'status':'open'});hidden=save('Note','QA HIDDEN PRIVATE','Private fixture',private=True);unselected=save('Note','QA UNSELECTED','Not part of grant')
 server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(H,directory=str(here/'dist')));threading.Thread(target=server.serve_forever,daemon=True).start();relayserver=None
 def relay_request(path,data=None,token_override=None):
  c=http.client.HTTPSConnection('localhost',relayserver.server_port,context=trust,timeout=12);c.request('GET' if data is None else 'POST',path,json.dumps(data).encode() if data is not None else None,headers={'Authorization':'Bearer '+(token if token_override is None else token_override),'Content-Type':'application/json'});r=c.getresponse();b=r.read();c.close();return r.status,json.loads(b)
 try:
  with sync_playwright() as pw:
   br=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_EXECUTABLE','/tmp/chromium'),args=['--no-sandbox','--disable-dev-shm-usage']);p=br.new_page(viewport={'width':1440,'height':1000},locale='ru-RU');p.set_default_timeout(25000);errors=[];external=[];p.on('pageerror',lambda e:errors.append(str(e)));address='http://127.0.0.1:'+str(server.server_port)
   p.route('**/*',lambda r:r.continue_() if r.request.url.startswith((address+'/','data:','blob:')) else (external.append(r.request.url),r.abort()));p.expose_binding('__astridInvoke',lambda source,cmd,args:call(args['request']) if source['frame']==p.main_frame else {'error':'not_parent'});p.add_init_script("if(window===window.top)window.__TAURI_INTERNALS__={invoke:(c,a)=>window.__astridInvoke(c,a)}")
   p.goto(address,wait_until='networkidle');p.get_by_role('button',name='Полевой журнал',exact=True).click();f=p.locator('astrid-field');f.get_by_role('button',name='Органайзер',exact=True).click();f.get_by_text('ORBIT · выбранные записи ПК',exact=True).click();area=f.get_by_label('ORBIT выбранные записи',exact=True)
   def get(name):return area.get_by_role('button',name=name,exact=True)
   def approve(name):p.once('dialog',lambda a:a.accept());get(name).click()
   def observe(check,timeout=15):
    until=time.monotonic()+timeout
    while time.monotonic()<until:
     x=check()
     if x:return x
     p.wait_for_timeout(150)
    raise AssertionError('Expected core result not reached')
   for e in (n,task):area.get_by_label('Выбрать ORBIT '+e['title']+' · native '+e['id'][:8]).check()
   assert not area.get_by_label('Выбрать ORBIT '+hidden['title']+' · native '+hidden['id'][:8]).count()
   get('Проверить выбранные записи ORBIT').click();get('Разрешить выбранные записи ORBIT на 20 минут').wait_for();approve('Разрешить выбранные записи ORBIT на 20 минут');grant=observe(lambda:next((g for g in rpc('record.sync.list',limit=8,offset=0)['grants'] if g['active']),None));gid=grant['grantId']
   token=secrets.token_urlsafe(32);relay=Relay(folder,blobs,token,records_grant=gid,records_only=True);cert=t/'cert';key=t/'key';subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-sha256','-nodes','-days','1','-subj','/CN=localhost','-addext','subjectAltName=DNS:localhost','-keyout',str(key),'-out',str(cert)],check=True,capture_output=True)
   relayserver=HTTPServer(('127.0.0.1',0),handler(relay));cs=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);cs.minimum_version=ssl.TLSVersion.TLSv1_2;cs.load_cert_chain(cert,key);relayserver.socket=cs.wrap_socket(relayserver.socket,server_side=True);trust=ssl.create_default_context(cafile=str(cert));threading.Thread(target=relayserver.serve_forever,daemon=True).start()
   status,state=relay_request('/v1/records');assert status==200 and {i['id'] for i in state['items']}=={n['id'],task['id']};assert 'QA HIDDEN' not in json.dumps(state) and 'QA UNSELECTED' not in json.dumps(state);assert relay_request('/v1/records',token_override='invalid')[0]==403;assert relay_request('/v1/conversation')[0]==403
   def propose(id,fields):
    item=next(i for i in relay_request('/v1/records')[1]['items'] if i['id']==id);data=dict(requestId=str(uuid4()),kind=item['kind'],id=id,baseRevision=item['revision'],baseDigest=item['digest'],fields=fields);s,r=relay_request('/v1/records/propose',data);assert s==200,(s,r);assert r['reviewRequired'];assert relay_request('/v1/records/propose',data)==(200,r);return r
   proposal=propose(n['id'],{'body':'Remote reviewed note'});assert entity(n['id'])['body']=='Original note';get('Обновить разрешения и предложения ORBIT').click();accept='Принять изменение ORBIT '+proposal['proposalId'][:8];get(accept).wait_for();get(accept).scroll_into_view_if_needed();p.screenshot(path=str(out/'01-owner-exact-review.png'));approve(accept);observe(lambda:entity(n['id'])['body']=='Remote reviewed note');assert next(i for i in relay_request('/v1/records')[1]['items'] if i['id']==n['id'])['fields']['body']=='Remote reviewed note'
   stale=propose(task['id'],{'body':'Never overwrite'});rpc('entity.save',entity={**entity(task['id']),'body':'Owner changed since proposal'});get('Обновить разрешения и предложения ORBIT').click();reject='Отклонить изменение ORBIT '+stale['proposalId'][:8];get(reject).wait_for();assert not get('Принять изменение ORBIT '+stale['proposalId'][:8]).count();area.get_by_text('Исходная редакция уже изменена.',exact=False).wait_for();get(reject).scroll_into_view_if_needed();p.screenshot(path=str(out/'02-owner-conflict.png'));approve(reject);observe(lambda:next((q for q in rpc('record.sync.list',limit=8,offset=0)['proposals'] if q['proposalId']==stale['proposalId'] and q['status']=='rejected'),None));assert entity(task['id'])['body']=='Owner changed since proposal'
   approve('Отозвать доступ ORBIT '+gid[:8]);observe(lambda:next((g for g in rpc('record.sync.list',limit=8,offset=0)['grants'] if g['grantId']==gid and not g['active']),None));assert relay_request('/v1/records')[0]==403;assert not errors and not external,(errors,external);print('PASS actual owner UI, actual HTTPS certificate validation and selected-note/task proposal, idempotency, exact CAS acceptance, conflict rejection, immediate revocation, unselected/private scope blocked; zero UI errors/external requests',flush=True);br.close()
 finally:
  if relayserver:relayserver.shutdown();relayserver.server_close()
  proc.stdin.close();proc.wait(timeout=20);server.shutdown()
