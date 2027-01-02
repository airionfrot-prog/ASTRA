"""Owner-authorized metadata polling; no credentials, downloads or model calls.

Fixed public origins are the only network destinations. Provider titles/metadata
are untrusted display data, never prompts or commands. Compatibility and quality
must be tested independently; no automatic installation or model switching.
"""
from __future__ import annotations
import hashlib,http.client,ipaddress,json,re,socket,ssl,time
from datetime import datetime,timezone
from email.utils import parsedate_to_datetime
from urllib.parse import quote,urlencode
from uuid import uuid4
from core.application.runtime_entities import enc,event,integer,stop,txt

CONFIG='release-monitor:config'
PREFIX='release-monitor:state:'
MAX_RESPONSE=2*1024*1024
MAX_CARDS=60
MAX_SEEN=512
SOURCES={
 'tinyasr':{'kind':'github','owner':'dkaraush','repo':'tinyasr','title':'TinyASR · распознавание речи','purpose':'speech_runtime'},
 'llama':{'kind':'github','owner':'ggml-org','repo':'llama.cpp','title':'llama.cpp · локальный runtime','purpose':'inference_runtime'},
 'qwen':{'kind':'huggingface','owner':'Qwen','title':'Qwen · модели','purpose':'model_metadata'},
 'nvidia':{'kind':'huggingface','owner':'nvidia','title':'NVIDIA · модели','purpose':'model_metadata'},
 'deepseek':{'kind':'huggingface','owner':'deepseek-ai','title':'DeepSeek · модели','purpose':'model_metadata'},
}
MODEL_TASKS={'text-generation','text2text-generation','automatic-speech-recognition','image-text-to-text','any-to-any','feature-extraction','text-classification','visual-question-answering'}
def ident(v):return hashlib.sha256(enc(v).encode()).hexdigest()
def stamp(v):return datetime.fromtimestamp(v,timezone.utc).isoformat(timespec='seconds') if type(v) is int and 0<v<253402300799 else None
def integer_time(v):return v if type(v) is int and 0<=v<253402300799 else 0
def read(db,k,default=None):
 row=db.execute('SELECT v FROM rt_state WHERE k=?',(k,)).fetchone()
 if not row:return default
 try:return json.loads(row[0])
 except (ValueError,TypeError):return None
def put(db,k,v):db.execute('INSERT OR REPLACE INTO rt_state VALUES(?,?)',(k,enc(v)))
def source_info(k):
 s=SOURCES[k];gh=s['kind']=='github'
 return dict(id=k,title=s['title'],kind=s['kind'],purpose=s['purpose'],origin='https://api.github.com' if gh else 'https://huggingface.co',
  officialPage='https://github.com/'+s['owner']+'/'+s['repo']+'/releases' if gh else 'https://huggingface.co/'+s['owner'])
def endpoint(k):
 if k not in SOURCES:stop('unknown_release_source')
 s=SOURCES[k]
 if s['kind']=='github':return 'api.github.com','/repos/'+s['owner']+'/'+s['repo']+'/releases?per_page=20'
 # Full public model metadata provides revision/lastModified where available.
 return 'huggingface.co','/api/models?'+urlencode({'author':s['owner'],'sort':'lastModified','direction':'-1','limit':'20','full':'true'})
def cfg(db):
 default={'enabled':False,'sources':[],'intervalHours':24,'revision':0}
 v=read(db,CONFIG,default)
 if not isinstance(v,dict) or type(v.get('enabled')) is not bool or not isinstance(v.get('sources'),list) or any(type(k) is not str or k not in SOURCES for k in v['sources']) or len(set(v['sources']))!=len(v['sources']) or type(v.get('intervalHours')) is not int or not 6<=v['intervalHours']<=168 or type(v.get('revision')) is not int or not 0<=v['revision']<2**53 or v['enabled'] and not v['sources']:
  return {**default,'invalid':True}
 return {k:v[k] for k in default}
def init_state():return dict(baseline=False,etag=None,next=0,lastAttempt=0,lastSuccess=0,failures=0,error=None,cards=[],seen=[],known=[],claim=None,discarded=0)
def state(db,k):
 s=read(db,PREFIX+k,init_state())
 if not isinstance(s,dict) or type(s.get('baseline')) is not bool or any(not isinstance(s.get(n),list) for n in ('cards','seen','known')) or len(s['cards'])>MAX_CARDS or len(s['seen'])>MAX_SEEN or len(s['known'])>MAX_SEEN or any(not isinstance(x,str) or not re.fullmatch('[a-f0-9]{64}',x) for x in s['seen']) or any(not isinstance(x,str) or len(x)>260 for x in s['known']):return None
 return {**init_state(),**s}
def safe_text(v,n):
 if not isinstance(v,str):return ''
 return ''.join(x for x in v if x.isprintable())[:n].strip()
def date_text(v):
 if not isinstance(v,str) or len(v)>40:return None
 try:
  d=datetime.fromisoformat(v.replace('Z','+00:00'))
  if d.tzinfo is None:return None
  return d.astimezone(timezone.utc).isoformat(timespec='seconds')
 except (ValueError,OverflowError):return None
def etag(v):return v if isinstance(v,str) and len(v)<=256 and re.fullmatch(r'(?:W/)?"[\x21\x23-\x7e]*"',v) else None
def retry_after(v,instant):
 if not isinstance(v,str) or len(v)>100:return 0
 if v.isdigit():return min(int(v),604800)
 try:return max(0,min(int(parsedate_to_datetime(v).timestamp())-instant,604800))
 except (ValueError,TypeError,OverflowError):return 0

def metadata(k,data):
 if not isinstance(data,list) or len(data)>40:raise ValueError('invalid_feed_payload')
 src=SOURCES[k];items=[];discarded=0;seen=set()
 for x in data:
  if not isinstance(x,dict):discarded+=1;continue
  if src['kind']=='github':
   if x.get('draft') is not False or x.get('prerelease') is not False:discarded+=1;continue
   tag=safe_text(x.get('tag_name'),120)
   if type(x.get('id')) is not int or x['id']<=0 or not re.fullmatch(r'[A-Za-z0-9._+/-]{1,120}',tag) or any(t in ('','.','..') for t in tag.split('/')):discarded+=1;continue
   key='release:'+str(x['id']);version=tag
   item=dict(identity=key,title=safe_text(x.get('name'),160) or tag,version=tag,publishedAt=date_text(x.get('published_at')),lastModified=None,task=src['purpose'],gated=None,
    officialPage='https://github.com/'+src['owner']+'/'+src['repo']+'/releases/tag/'+quote(tag,safe=''))
  else:
   name=x.get('id') or x.get('modelId');pt=safe_text(x.get('pipeline_tag'),80)
   if not isinstance(name,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,80}/[A-Za-z0-9][A-Za-z0-9._-]{0,160}',name) or name.split('/')[0].casefold()!=src['owner'].casefold() or x.get('private') is True or x.get('disabled') is True or pt and pt not in MODEL_TASKS:discarded+=1;continue
   sha=x.get('sha');changed=date_text(x.get('lastModified'));created=date_text(x.get('createdAt'));version=sha.lower() if isinstance(sha,str) and re.fullmatch(r'(?:[a-fA-F0-9]{40}|[a-fA-F0-9]{64})',sha) else changed or created
   if not version:discarded+=1;continue
   key='model:'+name
   item=dict(identity=key,title=name,version=version,publishedAt=created,lastModified=changed,task=pt or 'unknown',gated=x['gated'] if type(x.get('gated')) is bool else ('restricted' if x.get('gated') in ('auto','manual') else None),officialPage='https://huggingface.co/'+name)
  item.update(id=ident([k,key,version]),sourceId=k,hardwareSuitability='unknown',qualityVerified=False,installationAllowed=False,untrusted=True)
  if item['id'] in seen:continue
  seen.add(item['id']);items.append(item)
 return items,discarded

class PublicHTTPS(http.client.HTTPSConnection):
 """Resolve once and connect only to a public IP; verify hostname using TLS."""
 def connect(self):
  if self.host not in ('api.github.com','huggingface.co') or self.port!=443:raise OSError('origin_not_allowed')
  infos=socket.getaddrinfo(self.host,443,type=socket.SOCK_STREAM)
  public=[(family,kind,proto,addr) for family,kind,proto,_,addr in infos if ipaddress.ip_address(addr[0]).is_global and not ipaddress.ip_address(addr[0]).is_multicast]
  if not public:raise OSError('public_dns_unavailable')
  deadline=time.monotonic()+7
  for family,kind,proto,addr in public[:4]:
   sock=None
   try:
    sock=socket.socket(family,kind,proto);sock.settimeout(max(.1,deadline-time.monotonic()));sock.connect(addr)
    self.sock=self._context.wrap_socket(sock,server_hostname=self.host);return
   except OSError:
    if sock:sock.close()
    if time.monotonic()>=deadline:break
  raise OSError('public_https_unavailable')

def fetch(k,previous_etag,connection=PublicHTTPS):
 """Fixed GET; no cookies, credentials, proxy, redirects, model assets or profile data."""
 host,path=endpoint(k);conn=connection(host,443,timeout=7,context=ssl.create_default_context());headers={'Accept':'application/json','Accept-Encoding':'identity','User-Agent':'ASTRID-public-release-metadata/1'}
 if host=='api.github.com':headers['Accept']='application/vnd.github+json';headers['X-GitHub-Api-Version']='2026-03-10'
 if etag(previous_etag):headers['If-None-Match']=previous_etag
 try:
  conn.request('GET',path,headers=headers)
  r=conn.getresponse();retry=r.getheader('Retry-After');tag=etag(r.getheader('ETag'))
  if r.status==304:return {'status':304,'etag':tag or previous_etag}
  if r.status!=200:return {'status':r.status,'retryAfter':retry,'rateLimitReset':r.getheader('X-RateLimit-Reset') if host=='api.github.com' else None}
  if 'json' not in (r.getheader('Content-Type') or '').lower() or (r.getheader('Content-Encoding') or 'identity').lower()!='identity':raise ValueError('unexpected_feed_content')
  size=r.getheader('Content-Length')
  if size is not None and (not size.isdigit() or int(size)>MAX_RESPONSE):raise ValueError('feed_size_limit')
  raw=bytearray();deadline=time.monotonic()+10
  while len(raw)<=MAX_RESPONSE:
   remaining=deadline-time.monotonic()
   if remaining<=0:raise OSError('feed_timeout')
   if conn.sock is not None:conn.sock.settimeout(min(7,remaining))
   block=r.read1(min(65536,MAX_RESPONSE+1-len(raw))) if hasattr(r,'read1') else r.read(min(65536,MAX_RESPONSE+1-len(raw)))
   if not block:break
   raw.extend(block)
  if len(raw)>MAX_RESPONSE:raise ValueError('feed_size_limit')
  return {'status':200,'etag':tag,'data':json.loads(raw.decode('utf-8'))}
 finally:conn.close()

def display_card(k,card):
 if not isinstance(card,dict) or card.get('sourceId')!=k:return None
 identity=card.get('identity');version=card.get('version')
 if not isinstance(identity,str) or len(identity)>260 or not isinstance(version,str) or len(version)>160 or card.get('id')!=ident([k,identity,version]):return None
 src=SOURCES[k]
 if src['kind']=='github':
  if not re.fullmatch(r'release:[1-9][0-9]{0,20}',identity) or not re.fullmatch(r'[A-Za-z0-9._+/-]{1,120}',version) or any(t in ('','.','..') for t in version.split('/')):return None
  title=safe_text(card.get('title'),160) or version;url='https://github.com/'+src['owner']+'/'+src['repo']+'/releases/tag/'+quote(version,safe='');task=src['purpose']
 else:
  if not identity.startswith('model:'):return None
  name=identity[6:]
  if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,80}/[A-Za-z0-9][A-Za-z0-9._-]{0,160}',name) or name.split('/')[0].casefold()!=src['owner'].casefold() or not (re.fullmatch(r'(?:[a-f0-9]{40}|[a-f0-9]{64})',version) or date_text(version)):return None
  title=name;url='https://huggingface.co/'+name;task=safe_text(card.get('task'),80);task=task if task in MODEL_TASKS else 'unknown'
 return dict(id=card['id'],sourceId=k,identity=identity,title=title,version=version,officialPage=url,task=task,
  publishedAt=date_text(card.get('publishedAt')),lastModified=date_text(card.get('lastModified')),observedAt=integer_time(card.get('observedAt')),change='metadata_updated' if card.get('change')=='metadata_updated' else 'new_candidate',read=card.get('read') is not False,
  gated=card.get('gated') if type(card.get('gated')) is bool or card.get('gated')=='restricted' else None,hardwareSuitability='unknown',qualityVerified=False,installationAllowed=False,untrusted=True)

def owner(db,q):
 a=q.get('action');c=cfg(db)
 if a=='model.monitor.status':
  rows=[];cards=[]
  for k in SOURCES:
   s=state(db,k)
   row={**source_info(k),'selected':k in c['sources'],'enabled':bool(c['enabled'] and k in c['sources'])}
   if s is None:row.update(status='invalid_state',nextCheckAt=None);rows.append(row);continue
   row.update(status='checking' if s['claim'] else 'error' if s['error'] else 'observed' if s['baseline'] else 'not_checked',
    lastAttemptAt=stamp(s['lastAttempt']),lastSuccessAt=stamp(s['lastSuccess']),nextCheckAt=stamp(s['next']),error=s['error'],discarded=s['discarded'],baselineObserved=s['baseline'])
   rows.append(row)
   for card in s['cards']:
    visible=display_card(k,card)
    if visible:cards.append(visible)
  cards.sort(key=lambda x:(integer_time(x.get('observedAt')),str(x.get('id'))),reverse=True)
  return {'config':c,'sources':rows,'cards':cards,'unread':sum(x.get('read') is False for x in cards),'networkOnlyPublicMetadata':True,'compatibilityRequiresHardwareTest':True,'automaticInstall':False}
 if a=='model.monitor.configure':
  if q.get('confirm')!='configure-public-release-monitor':stop('confirmation_required')
  if q.get('revision')!=c['revision'] or c.get('invalid') and q.get('enabled') is not False:stop('monitor_config_changed')
  enabled=q.get('enabled');keys=q.get('sourceIds');hours=integer(q.get('intervalHours',24),6,168)
  if type(enabled) is not bool or not isinstance(keys,list) or len(keys)>len(SOURCES) or any(type(k) is not str or k not in SOURCES for k in keys) or len(set(keys))!=len(keys) or enabled and not keys:stop('invalid_release_sources')
  nextcfg=dict(enabled=enabled,sources=sorted(keys),intervalHours=hours,revision=c['revision']+1);put(db,CONFIG,nextcfg)
  now=int(time.time())
  for k in SOURCES:
   s=state(db,k)
   if s is None:continue
   s['claim']=None
   if enabled and k in keys and (not c['enabled'] or k not in c['sources']):
    # Preserve backoff for a previously rate-limited feed.
    if not s['error']:s['next']=now
   put(db,PREFIX+k,s)
  event(db,'model.monitor.configured',data={'enabled':enabled,'count':len(keys)});return {'config':nextcfg}
 if a=='model.monitor.check':
  if q.get('confirm')!='check-selected-public-release-sources':stop('confirmation_required')
  if not c['enabled'] or q.get('revision')!=c['revision']:stop('monitor_config_changed')
  t=int(time.time());count=0;deferred=0
  for k in c['sources']:
   s=state(db,k)
   if s is None or s['claim'] or s['error'] and integer_time(s['next'])>t:deferred+=1;continue
   # At most once in an hour per source even if the UI is clicked repeatedly.
   s['next']=max(t,integer_time(s['lastAttempt'])+3600);put(db,PREFIX+k,s);count+=1
  return {'scheduled':count,'deferred':deferred,'networkPerformed':False}
 if a=='model.monitor.read':
  k=txt(q.get('sourceId'),30,True);i=txt(q.get('id'),64,True)
  if k not in SOURCES:stop('unknown_release_source')
  s=state(db,k)
  if not s:stop('invalid_monitor_state')
  card=next((x for x in s['cards'] if isinstance(x,dict) and x.get('id')==i),None)
  if not card:stop('release_candidate_unavailable')
  card['read']=True;put(db,PREFIX+k,s);return {'id':i,'read':True}
 stop('unknown_action')

def claim(db,instant):
 c=cfg(db)
 if not c['enabled'] or not any(s and integer_time(s['next'])<=instant for k in c['sources'] if (s:=state(db,k)) is not None):return None
 db.commit() # Do not keep a writer lock across HTTPS.
 with db:
  db.execute('BEGIN IMMEDIATE');c=cfg(db)
  if not c['enabled']:return None
  for k in c['sources']:
   s=state(db,k)
   if not s or integer_time(s['next'])>instant:continue
   token=uuid4().hex;previous=etag(s.get('etag'));s.update(claim=token,next=instant+900,lastAttempt=instant)
   put(db,PREFIX+k,s);return {'sourceId':k,'claim':token,'revision':c['revision'],'etag':previous,'intervalHours':c['intervalHours']}
 return None

def evaluate(db,instant=None,transport=None):
 """One bounded public GET, only after an enabled durable owner configuration."""
 instant=int(time.time()) if instant is None else instant;expect=claim(db,instant)
 if not expect:return None
 k=expect['sourceId'];transport=transport or fetch;error=None;parsed=None;discarded=0;reply={}
 try:
  reply=transport(k,expect['etag'])
  if not isinstance(reply,dict):raise ValueError('invalid_feed_response')
  status=reply.get('status')
  if status==200:parsed,discarded=metadata(k,reply.get('data'))
  elif status==304 and expect['etag']:pass
  else:error='rate_limited' if status==429 else 'forbidden_or_rate_limited' if status==403 else 'redirect_refused' if type(status) is int and 300<=status<400 else 'feed_http_error'
 except (ValueError,TypeError,OSError,http.client.HTTPException,ssl.SSLError,RecursionError):error='feed_unavailable'
 finished=max(instant,int(time.time())) if transport is fetch else instant
 with db:
  db.execute('BEGIN IMMEDIATE');c=cfg(db);s=state(db,k)
  if not c['enabled'] or c['revision']!=expect['revision'] or k not in c['sources'] or not s or s['claim']!=expect['claim']:
   return {'sourceId':k,'discarded':True,'reason':'owner_config_changed'}
  s['claim']=None
  if error:
   failures=min(12,1+integer_time(s['failures']));backoff=min(86400,1800*2**min(6,failures-1));reset=reply.get('rateLimitReset');reset_wait=max(0,min(int(reset)-finished,604800)) if isinstance(reset,str) and len(reset)<=14 and reset.isdigit() else 0;wait=max(backoff,retry_after(reply.get('retryAfter'),finished),reset_wait)
   s.update(error=error,failures=failures,next=finished+wait);put(db,PREFIX+k,s);return {'sourceId':k,'status':'error','reason':error,'nextCheckAt':stamp(s['next'])}
  if reply.get('status')==304 and not s['baseline']:
   s.update(error='unexpected_304',failures=1,next=finished+1800);put(db,PREFIX+k,s);return {'sourceId':k,'status':'error','reason':'unexpected_304'}
  count=0
  if parsed is not None:
   known=set(s['known']);seen=set(s['seen']);new_cards=[]
   for item in reversed(parsed):
    if item['id'] in seen:continue
    changed=item['identity'] in known
    new_cards.append({**item,'observedAt':finished,'change':'metadata_updated' if changed else 'new_candidate','read':not s['baseline']})
    s['seen'].append(item['id']);seen.add(item['id'])
    if not changed:s['known'].append(item['identity']);known.add(item['identity'])
    if s['baseline']:count+=1
   s['cards']=(list(reversed(new_cards))+s['cards'])[:MAX_CARDS];s['seen']=s['seen'][-MAX_SEEN:];s['known']=s['known'][-MAX_SEEN:]
   s['discarded']=discarded;s['baseline']=True
  s.update(etag=etag(reply.get('etag')) or (expect['etag'] if reply.get('status')==304 else None),lastSuccess=finished,error=None,failures=0,next=finished+expect['intervalHours']*3600)
  put(db,PREFIX+k,s)
  if count:event(db,'model.monitor.candidates',data={'sourceId':k,'count':count})
  return {'sourceId':k,'status':'unchanged' if parsed is None else 'observed','newCandidates':count,'nextCheckAt':stamp(s['next'])}
