"""Owner-only embedded ONLYOFFICE Docs Community, isolated loopback origin.

Official editor is an independently installed local service. No generic proxy,
remote destinations, arbitrary URLs, model tool, automatic edits or uploads.
Browser and callback tokens are purpose-specific. Original/working/candidate
copies are confined to the selected profile, with exact sha and passive OOXML
checks before admission. An actual final save callback is mandatory.
"""
import base64, hashlib, hmac, http.client, http.server, json, math, os, re, secrets, threading, time
from pathlib import Path
from urllib.parse import urlsplit, parse_qsl, unquote
from core.application.runtime_entities import RuntimeProblem, stop, now
from core.application import office_handoff as handoff
ORIGIN='http://127.0.0.1:8766'
DOCS='http://127.0.0.1:8083'
VERSION='10.0.0.169'
MAX=handoff.MAX
TTL=6*3600
TYPES={'docx':'word','pptx':'slide','xlsx':'cell'}
MIME={'docx':'application/vnd.openxmlformats-officedocument.wordprocessingml.document','pptx':'application/vnd.openxmlformats-officedocument.presentationml.presentation','xlsx':'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'}
_LOCK=threading.RLock()
_SERVER=None
_ACTIVE=None

def b64(b):return base64.urlsafe_b64encode(b).rstrip(b'=').decode('ascii')
def un64(s):
 if not isinstance(s,str) or not re.fullmatch('[A-Za-z0-9_-]+',s):stop('office_web_bad_signature')
 return base64.urlsafe_b64decode(s+'='*(-len(s)%4))
def sign(secret,body,ttl=300):
 h=b64(b'{"alg":"HS256","typ":"JWT"}');p=b64(json.dumps({**body,'iat':int(time.time()),'exp':int(time.time())+ttl},ensure_ascii=False,separators=(',',':'),allow_nan=False).encode());msg=h+'.'+p
 return msg+'.'+b64(hmac.new(secret,msg.encode(),hashlib.sha256).digest())
def verify(secret,token,operation):
 if not isinstance(token,str) or not token.startswith('Bearer ') or len(token)>64*1024:stop('office_web_bad_signature')
 try:
  h,p,s=token[7:].split('.');expected=b64(hmac.new(secret,(h+'.'+p).encode(),hashlib.sha256).digest())
  if not hmac.compare_digest(s,expected):stop('office_web_bad_signature')
  header=json.loads(un64(h));claims=json.loads(un64(p));t=time.time()
  if header.get('alg')!='HS256' or claims.get('operation')!=operation or not isinstance(claims.get('payload'),dict) or type(claims.get('iat')) is not int or type(claims.get('exp')) is not int or not t-660<=claims['iat']<=t+60 or not t-60<=claims['exp']<=claims['iat']+600:stop('office_web_bad_signature')
  return claims['payload']
 except (ValueError,TypeError,KeyError,AttributeError):stop('office_web_bad_signature')

def origin(v):
 if not isinstance(v,str) or len(v)>220:stop('office_web_invalid_parent')
 try:
  p=urlsplit(v);host=p.hostname;port=p.port
  if p.username or p.password or p.query or p.fragment or p.path or host not in ('127.0.0.1','localhost','tauri.localhost') or p.scheme not in ('http','https','tauri','dsh-app') or p.scheme in ('tauri','dsh-app') and (host!='localhost' or port is not None):stop('office_web_invalid_parent')
  if v!=p.scheme+'://'+host+((':'+str(port)) if port else ''):stop('office_web_invalid_parent')
  return v
 except ValueError:stop('office_web_invalid_parent')

def request(path,method='GET',body=None,maximum=4096):
 # Fixed DNS-free loopback host; HTTPConnection never follows redirects or uses
 # a system proxy. No generic fetch for caller-supplied URLs.
 c=http.client.HTTPConnection('127.0.0.1',8083,timeout=10)
 try:
  headers={'Connection':'close','Accept':'application/json, application/octet-stream, */*'};data=None
  if body is not None:data=json.dumps(body,separators=(',',':')).encode();headers['Content-Type']='application/json'
  c.request(method,path,body=data,headers=headers);r=c.getresponse()
  if r.status!=200:stop('office_web_service_rejected')
  if r.getheader('Content-Length') and int(r.getheader('Content-Length'))>maximum:stop('office_web_response_limit')
  raw=r.read(maximum+1)
  if len(raw)>maximum:stop('office_web_response_limit')
  return raw
 except (OSError,http.client.HTTPException,ValueError) as e:
  if isinstance(e,RuntimeProblem):raise
  stop('office_web_service_unavailable')
 finally:c.close()

def secret_config():
 if os.getenv('ASTRID_OFFICE_WEB_ENABLE')!='1':stop('office_web_not_configured')
 raw=os.getenv('ASTRID_OFFICE_WEB_JWT_FILE','');p=Path(raw)
 if not raw or not p.is_absolute() or '..' in p.parts or p.anchor.startswith('\\\\'):stop('office_web_secret_file_required')
 handoff.safe(p)
 try:
  s=p.stat()
  if os.name!='nt' and (s.st_uid!=os.geteuid() or s.st_mode&0o077):stop('office_web_secret_file_permissions')
  secret=handoff.stable(p,256).strip()
 except OSError:stop('office_web_secret_file_required')
 if not re.fullmatch(rb'[A-Za-z0-9_-]{32,160}',secret):stop('office_web_invalid_secret')
 return secret

def configured():
 secret=secret_config();expected=os.getenv('ASTRID_OFFICE_WEB_VERSION',VERSION)
 if not re.fullmatch(r'10\.[0-9]+\.[0-9]+\.[0-9]+',expected):stop('office_web_version_required')
 if request('/healthcheck')!=b'true':stop('office_web_service_unavailable')
 # Positive and negative real command probes distinguish a signed owner service
 # from an unsigned web front page. No content/credentials in command payload.
 ok=json.loads(request('/command','POST',{'c':'version','token':sign(secret,{'c':'version'})}));bad=json.loads(request('/command','POST',{'c':'version','token':'invalid'}))
 if not isinstance(ok,dict) or not isinstance(bad,dict) or ok.get('error')!=0 or ok.get('version')!=expected or bad.get('error')!=6:stop('office_web_signed_service_mismatch')
 return secret,expected

def catalog():
 base=dict(provider='onlyoffice',title='ONLYOFFICE Docs Community',origin=ORIGIN,docsOrigin=DOCS,license='AGPL-3.0',brandPreserved=True,formats=list(TYPES),embedded=True,privateLaunchAllowed=False,source='https://github.com/ONLYOFFICE/DocumentServer',note='Operator-installed loopback service; protocol verified, OS/network isolation not independently certified.')
 try:_,version=configured();return dict(base,status='ready',version=version,authVerified=True)
 except (RuntimeProblem,ValueError) as e:return dict(base,status='missing' if str(e)=='office_web_not_configured' else 'unavailable',reason=str(e) if isinstance(e,RuntimeProblem) else 'office_web_service_invalid')

def scope(folder):
 p=Path(folder)/'web-office';handoff.safe(p);return p

def webstate(p,r):
 w=r.get('web')
 if not w:return None
 a=_ACTIVE
 if a and a['path']==p and a['key']==w.get('documentKey') and time.time()<a['until'] and not a.get('revoked'):
  return dict(state=w['state'],origin=ORIGIN,editorUrl=ORIGIN+'/office/'+a['nonce']+'/editor',nonce=a['nonce'],lastStatus=w.get('lastStatus'),lastSaveSha256=w.get('lastSaveSha256'),final=w['state']=='closed',version=a['version'],expiresAt=a['until'])
 return dict(state=w['state'] if w['state'] in ('closed','revoked','error') else 'interrupted',origin=ORIGIN,final=w['state'] in ('closed','revoked'),lastStatus=w.get('lastStatus'),lastSaveSha256=w.get('lastSaveSha256'),version=w.get('version'))

def public(p,r):
 out={k:v for k,v in r.items() if k not in ('workingPath','web','launch','nonprivateReview')};w=webstate(p,r)
 if w:out['web']=w
 return out

def saved_url(raw,key,kind):
 if not isinstance(raw,str) or len(raw)>4096:stop('office_web_invalid_save_url')
 p=urlsplit(raw)
 if p.scheme!='http' or p.netloc!='127.0.0.1:8083' or p.fragment or p.username or p.password or not p.path.startswith('/cache/files/') or not re.fullmatch(r'/cache/files/[A-Za-z0-9_.\-/]+',p.path) or '..' in p.path.split('/') or '//' in p.path:stop('office_web_invalid_save_url')
 if kind not in TYPES or not re.fullmatch('[a-f0-9]{48}',key) or not re.fullmatch('/cache/files/data/'+key+r'(?:_[0-9]+)?/output\.'+kind+r'/output\.'+kind,p.path):stop('office_web_invalid_save_url')
 args=parse_qsl(p.query,strict_parsing=True);params=dict(args)
 if len(args)!=len(params) or set(params)!={'md5','expires','filename','shardkey'} or params['shardkey']!=key or params['filename']!='output.'+kind or not re.fullmatch('[A-Za-z0-9_-]{22}',params['md5']) or not re.fullmatch('[0-9]{1,14}',params['expires']):stop('office_web_invalid_save_url')
 return p.path+'?'+p.query

def session_config(a,r):
 cfg=dict(type='desktop',width='100%',height='100%',documentType=TYPES[r['format']],document=dict(fileType=r['format'],key=a['key'],title=r['title'],url=ORIGIN+'/office/'+a['nonce']+'/source',permissions=dict(edit=True,download=False,print=False,comment=True,review=True,chat=False)),editorConfig=dict(mode='edit',lang='ru',callbackUrl=ORIGIN+'/office/'+a['nonce']+'/callback',user=dict(id='astrid-local-owner',name='ASTRID'),customization=dict(autosave=True,forcesave=True,plugins=False,help=False,about=True,feedback=False,goback=False)))
 cfg['token']=sign(a['secret'],cfg,TTL);return cfg

def jscript(v):return json.dumps(v,ensure_ascii=True,separators=(',',':')).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')

def html(a,r):
 # The vendor script executes on this separate origin, never ASTRID's.
 cfg=jscript(session_config(a,r));parent=jscript(a['parent']);nonce=jscript(a['nonce'])
 return f'''<!doctype html><html lang="ru"><meta charset="utf-8"><meta name="referrer" content="no-referrer"><style>html,body,#editor{{width:100%;height:100%;margin:0}}#status{{font:14px sans-serif;padding:12px}}</style><div id="editor"></div><script src="{DOCS}/web-apps/apps/api/documents/api.js"></script><script>'use strict';const allowed={parent},nonce={nonce},cfg={cfg};let editor=null;function tell(state){{parent.postMessage({{type:'astrid.office.state',nonce,state}},allowed)}};cfg.events={{onDocumentReady:()=>tell('ready'),onError:()=>tell('error')}};addEventListener('message',e=>{{if(e.source!==parent||e.origin!==allowed||e.data?.type!=='astrid.office.close'||e.data?.nonce!==nonce||!editor)return;try{{editor.destroyEditor();editor=null;document.body.replaceChildren(Object.assign(document.createElement('p'),{{id:'status',textContent:'Сохраняется редакция. Дождитесь подтверждения в ASTRID.'}}));tell('closing')}}catch{{tell('error')}}}});try{{editor=new DocsAPI.DocEditor('editor',cfg)}}catch{{tell('error')}};</script></html>'''.encode()

class Handler(http.server.BaseHTTPRequestHandler):
 protocol_version='HTTP/1.1'
 def log_message(self,*a):pass
 def setup(self):super().setup();self.connection.settimeout(15)
 def send(self,status,data,mime='application/json',parent=None):
  self.send_response(status);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.send_header('Referrer-Policy','no-referrer');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Connection','close')
  if parent:self.send_header('Content-Security-Policy',f"default-src 'none'; script-src 'unsafe-inline' {DOCS}; style-src 'unsafe-inline'; frame-src {DOCS}; connect-src {DOCS}; frame-ancestors {parent}; base-uri 'none'; object-src 'none'; form-action 'none'")
  else:self.send_header('Content-Security-Policy',"default-src 'none'; frame-ancestors 'none'")
  self.end_headers();self.wfile.write(data);self.close_connection=True
 def matched(self,action):
  a=_ACTIVE
  if self.client_address[0]!='127.0.0.1' or self.headers.get('Host')!='127.0.0.1:8766' or not a or time.time()>a['until'] or a.get('revoked') or self.path!='/office/'+a['nonce']+'/'+action:stop('office_web_session_unavailable')
  p=a['path'];r=handoff.desc(p)
  if r.get('web',{}).get('documentKey')!=a['key']:stop('office_web_session_unavailable')
  return a,p,r
 def do_GET(self):
  try:
   with _LOCK:
    if self.path.endswith('/editor'):
     a,p,r=self.matched('editor')
     if r['web']['state']!='open':stop('office_web_session_unavailable')
     return self.send(200,html(a,r),'text/html; charset=utf-8',a['parent'])
    a,p,r=self.matched('source');v=verify(a['secret'],self.headers.get('Authorization'),'download')
    if v.get('url')!=ORIGIN+self.path or r['web']['state']!='open':stop('office_web_bad_signature')
    b=handoff.stable(p/handoff.name(r,'original'))
    if handoff.sha(b)!=r['sourceSha256']:stop('office_original_changed')
    self.send(200,b,MIME[r['format']])
  except (RuntimeProblem,ValueError,OSError):
   try:self.send(403,b'{"error":1}')
   except OSError:pass
 def do_POST(self):
  try:
   with _LOCK:
    a,p,r=self.matched('callback');v=verify(a['secret'],self.headers.get('Authorization'),'callback')
    n=int(self.headers.get('Content-Length','0'))
    if not 1<=n<=65536:stop('office_web_bad_callback')
    raw=json.loads(self.rfile.read(n));status=v.get('status')
    if not isinstance(raw,dict) or type(status) is not int or status not in (1,2,3,4,6,7) or v.get('key')!=a['key'] or any(raw.get(k)!=v.get(k) for k in ('key','status','url','filetype')):stop('office_web_bad_callback')
    w=r['web']
    if w['state'] in ('closed','revoked'):
     # Signed retransmission of a final callback is acknowledged, never allowed
     # to replace the digest or revive an old editing session.
     if status==w.get('lastStatus') and hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':')).encode()).hexdigest()==w.get('finalCallbackDigest'):return self.send(200,b'{"error":0}')
     stop('office_web_closed')
    if status in (2,6):
     if v.get('filetype',r['format'])!=r['format']:stop('office_format_mismatch')
     data=request(saved_url(v.get('url'),a['key'],r['format']),maximum=MAX);handoff.package(data,r['format']);h=handoff.sha(data)
     if handoff.sha(handoff.stable(p/handoff.name(r,'original')))!=r['sourceSha256']:stop('office_original_changed')
     if r.get('candidate'):stop('office_previous_candidate_review_or_archive')
     handoff.atomic(p/handoff.name(r,'working'),data);w['lastSaveSha256']=h
    if status in (2,4):w.update(state='closed',finalCallbackDigest=hashlib.sha256(json.dumps(v,sort_keys=True,separators=(',',':')).encode()).hexdigest())
    elif status in (3,7):w['state']='error'
    w['lastStatus']=status;r['updated']=now();handoff.write(p,r);self.send(200,b'{"error":0}')
  except (RuntimeProblem,ValueError,TypeError,OSError,http.client.HTTPException):
   try:self.send(403,b'{"error":1}')
   except OSError:pass

class Server(http.server.ThreadingHTTPServer):
 daemon_threads=True
 allow_reuse_address=True
 request_queue_size=8
 slots=threading.BoundedSemaphore(8)
 def process_request_thread(self,request,client_address):
  if not self.slots.acquire(blocking=False):
   self.shutdown_request(request);return
  try:super().process_request_thread(request,client_address)
  finally:self.slots.release()

def listener():
 global _SERVER
 if _SERVER is None:
  try:_SERVER=Server(('127.0.0.1',8766),Handler)
  except OSError:stop('office_web_bridge_port_busy')
  threading.Thread(target=_SERVER.serve_forever,name='astrid-office-web',daemon=True).start()

def open_session(p,r,q):
 global _ACTIVE
 if q.get('confirm')!='open-reviewed-local-office-copy' or q.get('declaredNonprivate') is not True:stop('office_web_explicit_nonprivate_review')
 parent=origin(q.get('parentOrigin'));req=handoff.ident(q.get('requestId'))
 if r['stage']!='prepared' or q.get('sourceSha256')!=r['sourceSha256']:stop('office_web_source_changed')
 if r.get('candidate'):stop('office_previous_candidate_review_or_archive')
 a=_ACTIVE
 if a and time.time()<a['until'] and not a.get('revoked'):
  if a['path']==p and a['requestId']==req and a['parent']==parent:return public(p,r)
  stop('office_web_another_session_open')
 if r.get('web'):stop('office_web_prepare_new_session')
 source=handoff.stable(p/handoff.name(r,'original'));work=handoff.stable(p/handoff.name(r,'working'))
 if handoff.sha(source)!=r['sourceSha256'] or source!=work:stop('office_web_source_changed')
 handoff.package(source,r['format']);secret,version=configured();listener()
 a=dict(path=p,key=secrets.token_hex(24),nonce=secrets.token_hex(32),requestId=req,parent=parent,secret=secret,version=version,until=time.time()+TTL)
 r['web']=dict(state='open',documentKey=a['key'],requestId=req,version=version,nonprivateDeclared=True,opened=now());handoff.write(p,r);_ACTIVE=a
 return public(p,r)

def handle(db,folder,q):
 global _ACTIVE
 a=q.get('action');folder=scope(folder)
 if a=='catalog':return catalog()
 with _LOCK:
  if a=='begin':
   r=handoff.begin(folder,q);return public(handoff.area(folder,r['sessionId']),r)
  if a=='list':
   result=handoff.handle(db,folder,q);return {'items':[public(handoff.area(folder,r['sessionId']),r) for r in result['items']]}
  p=handoff.area(folder,q.get('sessionId'));r=handoff.desc(p)
  if a=='get':return public(p,r)
  if a=='put':return handoff.put(p,r,q)
  if a=='seal':return public(p,handoff.seal(p,r))
  if a=='open':return open_session(p,r,q)
  w=r.get('web',{});claimed=_ACTIVE and _ACTIVE['path']==p
  if a=='close':
   if q.get('confirm')!='revoke-closed-office-web-session' or w.get('state') not in ('closed','revoked'):stop('office_web_wait_final_callback')
   if claimed:_ACTIVE['revoked']=True
   if w['state']=='closed':w.update(state='revoked',revokedAt=now());handoff.write(p,r)
   return public(p,r)
  if a=='inspect':
   if q.get('confirm')!='inspect-closed-web-office-copy' or w.get('state') not in ('closed','revoked'):stop('office_web_wait_final_callback')
   if handoff.sha(handoff.stable(p/handoff.name(r,'working')))!=w.get('lastSaveSha256',r['sourceSha256']):stop('office_web_copy_changed')
   return handoff.inspect(p,r,{'confirm':'inspect-native-office-saved-copy'})
  if a=='candidate_get':return handoff.candidate(p,r,q)
  if a=='ack':return handoff.acknowledge(p,r,q)
  if a=='archive':
   # No deletion. An interrupted or errored session is archivable only after
   # explicitly abandoning its uncertain edit; preserve candidate/original.
   if claimed and not _ACTIVE.get('revoked') and time.time()<_ACTIVE['until'] and w.get('state') not in ('closed','revoked','error'):stop('office_web_wait_final_callback')
   if claimed:_ACTIVE['revoked']=True
   receipt=handoff.archive(folder,p,r,q);return {'archived':receipt['archived'],'deleted':receipt['deleted']}
  stop('invalid_office_web_action')
