"""Owner-only official TDLib JSON adapter. No automatic chat reads or sends.
The operator supplies a trusted native library via ASTRID_TDJSON_LIBRARY and
explicitly opts in at startup (ASTRID_TDLIB_ENABLE=1). Never accepts a library
path, raw TDLib method, profile path, or account secret from an agent tool."""
from __future__ import annotations
import base64,ctypes,hashlib,json,os,re,stat,time,threading
from pathlib import Path
from uuid import uuid4,UUID
from core.application.runtime_entities import stop,save,native,txt,enc,event,now,sensitive
from core.application.runtime_policy import denied
from core.application.library import asset,PART

MAX_FILE=8*1024*1024
MAX_TEXT=16000
CLIENTS={}
LOCK=threading.RLock()
SCOPE_SECONDS=1200
CONFIRMATIONS={'connect':'connect-personal-telegram','parameters':'configure-tdlib','phone':'send-login-code','code':'submit-login-code','password':'submit-2fa','email':'submit-email','email_code':'submit-email-code','qr':'request-qr-login','list':'list-chat-titles','select':'allow-one-chat','history':'read-selected-chat','import':'import-selected-message','draft':'prepare-message','disconnect':'disconnect-tdlib'}
AUTH_STATES={'parameters':'authorizationStateWaitTdlibParameters','phone':'authorizationStateWaitPhoneNumber','code':'authorizationStateWaitCode','password':'authorizationStateWaitPassword','email':'authorizationStateWaitEmailAddress','email_code':'authorizationStateWaitEmailCode','qr':'authorizationStateWaitPhoneNumber'}

def libpath():
    if os.environ.get('ASTRID_TDLIB_ENABLE')!='1':return None
    raw=os.environ.get('ASTRID_TDJSON_LIBRARY')
    if not raw:return None
    try:
        p=Path(raw)
        if not p.is_absolute() or p.is_symlink() or not re.fullmatch(r'(?:tdjson\.dll|libtdjson\.so(?:\.\d+)*|libtdjson\.dylib)',p.name.lower()):return None
        return p.resolve(strict=True) if p.is_file() else None
    except (OSError,ValueError):return None
def identifier(v):
    if not isinstance(v,str) or not re.fullmatch(r'-?[1-9]\d{0,15}',v):stop('invalid_telegram_id')
    a=int(v)
    if abs(a)>2**53-1:stop('invalid_telegram_id')
    return a
def hash_obj(o):return hashlib.sha256(enc(o).encode()).hexdigest()
def safe_folder(p):
    p.mkdir(mode=0o700,parents=True,exist_ok=True)
    s=p.lstat()
    if stat.S_ISLNK(s.st_mode) or getattr(s,'st_file_attributes',0)&getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',0):stop('tdlib_folder_invalid')
    return p
def consent(q,action):
    if q.get('confirm')!=CONFIRMATIONS[action]:stop('confirmation_required')
def check_policy(db,action):
    if denied(db,'telegram.send' if action in ('draft','send') else 'telegram.personal','external'):stop('permission_denied')
def auth_name(o):return o.get('@type','unknown') if isinstance(o,dict) else 'unknown'
class TdJson:
    """One trusted official tdjson client in the local Python bridge."""
    def __init__(self,path):
        self.lib=ctypes.CDLL(str(path))
        self.lib.td_create_client_id.argtypes=[];self.lib.td_create_client_id.restype=ctypes.c_int
        self.lib.td_send.argtypes=[ctypes.c_int,ctypes.c_char_p];self.lib.td_send.restype=None
        self.lib.td_receive.argtypes=[ctypes.c_double];self.lib.td_receive.restype=ctypes.c_char_p
        self.lib.td_execute.argtypes=[ctypes.c_char_p];self.lib.td_execute.restype=ctypes.c_char_p
        # The library's logs must never contain authorization data or chat records in ASTRID logs.
        for req in ({'@type':'setLogVerbosityLevel','new_verbosity_level':0},{'@type':'setLogStream','log_stream':{'@type':'logStreamEmpty'}}):
            self.lib.td_execute(json.dumps(req).encode())
        self.cid=self.lib.td_create_client_id()
        self.auth={};self.sent={}
    def _seen(self,row):
        t=row.get('@type')
        if t=='updateAuthorizationState':self.auth=row.get('authorization_state',{})
        elif t in ('updateMessageSendSucceeded','updateMessageSendFailed'):
            msg=row.get('message') or {};old=row.get('old_message_id');cid=msg.get('chat_id')
            if type(old)==int and type(cid)==int:
                self.sent[(cid,old)]={'state':'sent' if t.endswith('Succeeded') else 'failed','messageId':str(msg.get('id',old))}
                if len(self.sent)>100:self.sent.pop(next(iter(self.sent)))
    def request(self,t,timeout=8,**fields):
        xid=str(uuid4());p={'@type':t,'@extra':xid,**fields}
        self.lib.td_send(self.cid,json.dumps(p,ensure_ascii=True,separators=(',',':')).encode())
        end=time.monotonic()+timeout
        while time.monotonic()<end:
            raw=self.lib.td_receive(min(.35,max(0,end-time.monotonic())))
            if not raw:continue
            if len(raw)>8*1024*1024:continue
            row=json.loads(raw)
            if row.get('@client_id')!=self.cid:continue
            self._seen(row)
            if row.get('@extra')==xid:
                if row.get('@type')=='error':stop('tdlib_error_'+str(row.get('code','unknown'))[:6])
                return row
        stop('tdlib_timeout')
    def poll(self):
        # Drain only available updates. Unsolicited content is ignored.
        for _ in range(50):
            raw=self.lib.td_receive(0)
            if not raw:return
            if len(raw)<=8*1024*1024:
                row=json.loads(raw)
                if row.get('@client_id')==self.cid:self._seen(row)

class Session:
    def __init__(self,folder,client):
        self.folder=safe_folder(Path(folder)/'telegram-personal')
        self.files=safe_folder(self.folder/'files')
        self.client=client;self.until=time.monotonic()+SCOPE_SECONDS
        self.account=None;self.catalog={};self.selected={};self.preview={};self.drafts={}
    def req(self,t,**kw):return self.client.request(t,**kw)
    def state(self):
        a=self.req('getAuthorizationState');return a
    def ready(self):
        if time.monotonic()>self.until:stop('tdlib_scope_expired')
        if auth_name(self.state())!='authorizationStateReady':stop('tdlib_not_authorized')
        me=self.req('getMe')
        v=me.get('id')
        if type(v)!=int or not 1<=v<=2**53-1:stop('tdlib_account_unknown')
        if self.account is not None and self.account!=v:stop('tdlib_account_changed')
        self.account=v
    def chat(self,cid):
        r=self.req('getChat',timeout=2,chat_id=cid)
        if r.get('id')!=cid or auth_name(r.get('type'))=='chatTypeSecret' or r.get('has_protected_content') is True:stop('chat_not_supported')
        title=txt(r.get('title',''),200,True)
        return {'chatId':str(cid),'title':title,'type':auth_name(r.get('type')),'canWrite':bool((r.get('permissions') or {}).get('can_send_basic_messages'))}
    def selected_chat(self,cid):
        found=self.selected.get(cid)
        if not found:stop('chat_not_selected')
        current=self.chat(cid)
        if current['title']!=found['title'] or current['type']!=found['type']:stop('chat_changed_reselect')
        return current

def serialize_message(row,cid):
    if row.get('chat_id')!=cid or row.get('can_be_saved') is not True or row.get('self_destruct_type') is not None or row.get('auto_delete_in',0)>0:return None
    mid=row.get('id');stamp=row.get('date');edit=row.get('edit_date',0)
    if type(mid)!=int or not 0<abs(mid)<=2**53-1 or type(stamp)!=int or not 0<=stamp<2**31 or type(edit)!=int:return None
    c=row.get('content') or {};ty=c.get('@type');doc=None
    if ty=='messageText':content=c.get('text') or {}
    elif ty=='messageDocument':
        content=c.get('caption') or {};d=c.get('document') or {};f=d.get('document') or {}
        size=f.get('size') or f.get('expected_size') or 0
        if type(f.get('id'))!=int or type(size)!=int or size<0:return None
        name=txt(d.get('file_name') or 'document',180,True)
        doc={'fileId':str(f['id']),'name':name,'mime':txt(d.get('mime_type') or 'application/octet-stream',100),'size':size,'available':0<size<=MAX_FILE}
    else:return None
    text=content.get('text','')
    if not isinstance(text,str) or len(text)>MAX_TEXT:return None
    out={'chatId':str(cid),'messageId':str(mid),'at':stamp,'editAt':edit,'outgoing':row.get('is_outgoing') is True,'text':text,'document':doc}
    out['digest']=hash_obj(out);return out
def fetch_bytes(session,doc):
    if not doc or not doc['available']:stop('telegram_file_limit')
    fid=identifier(doc['fileId'])
    try:r=session.req('downloadFile',timeout=18,file_id=fid,priority=5,offset=0,limit=MAX_FILE,synchronous=True)
    except Exception:
        try:session.req('cancelDownloadFile',timeout=2,file_id=fid,only_if_pending=False)
        except Exception:pass
        raise
    local=r.get('local') or {}
    if r.get('id')!=fid or local.get('is_downloading_completed') is not True:stop('telegram_file_not_complete')
    try:
        path=Path(local['path'])
        if not path.is_absolute():stop('telegram_file_path')
        rel=path.relative_to(session.files);cur=session.files
        for bit in rel.parts:
            if bit in ('..','.'):stop('telegram_file_path')
            cur/=bit;s=cur.lstat()
            if stat.S_ISLNK(s.st_mode) or getattr(s,'st_file_attributes',0)&getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',0):stop('telegram_file_path')
        if path.resolve(strict=True)!=path or not path.is_file() or path.stat().st_size!=doc['size']:stop('telegram_file_changed')
        before=path.lstat()
        fd=os.open(str(path),os.O_RDONLY|getattr(os,'O_NOFOLLOW',0))
        with os.fdopen(fd,'rb') as f:
            start=os.fstat(f.fileno())
            if not stat.S_ISREG(start.st_mode) or (start.st_dev,start.st_ino)!=(before.st_dev,before.st_ino):stop('telegram_file_changed')
            data=f.read(MAX_FILE+1);end=os.fstat(f.fileno())
            if (start.st_size,start.st_mtime_ns)!=(end.st_size,end.st_mtime_ns):stop('telegram_file_changed')
        if len(data)!=doc['size'] or len(data)>MAX_FILE:stop('telegram_file_changed')
        return data
    except (OSError,ValueError,KeyError):stop('telegram_file_path')
def store_message(db,s,chat,item,data):
    prefix='tdlib:'+str(s.account)+':'+item['chatId']+':'+item['messageId']
    old=db.execute('SELECT v FROM rt_state WHERE k=?',(prefix,)).fetchone()
    previous=json.loads(old[0]) if old else None
    source=native(db,previous['id'],True) if previous else None
    if previous and not source:stop('import_deleted_requires_manual_review')
    if source and source['revision']!=previous.get('sourceRevision'):stop('import_source_changed')
    if previous and previous['digest']==item['digest'] and (not data or previous.get('fileId')):
        return {'sourceId':source['id'],'fileId':previous.get('fileId'),'reused':True}
    meta={'source':'telegram-personal','accountId':str(s.account),'chatId':item['chatId'],'chatTitle':chat['title'],'messageId':item['messageId'],'date':item['at'],'editDate':item['editAt'],'outgoing':item['outgoing'],'sourceDigest':item['digest']}
    ref=None
    if data:
        sha=hashlib.sha256(data).hexdigest();ref='doc:telegram:'+str(s.account)+':'+sha
        if not asset(db,{'action':'stat','ref':ref}):
            for i in range(0,len(data),PART):
                asset(db,{'action':'put','ref':ref,'digest':sha,'size':len(data),'mime':'application/octet-stream','part':i//PART,'data':base64.b64encode(data[i:i+PART]).decode()},private=True)
            asset(db,{'action':'finish','ref':ref,'digest':sha},private=True)
        if asset(db,{'action':'stat','ref':ref})['digest']!=sha:stop('telegram_asset_mismatch')
    with db:
        source=save(db,{**(source or {}),'kind':'Source','title':'Telegram · '+chat['title'][:140]+' · '+item['messageId'],'body':item['text'],'meta':meta,'private':True})
        fid=None
        if ref:
            d=item['document'];f=save(db,{'kind':'File','title':d['name'],'body':'','meta':{**meta,'sourceId':source['id'],'assetRef':ref,'sha256':sha,'size':len(data),'mime':d['mime']},'private':True});fid=f['id']
        db.execute('INSERT OR REPLACE INTO rt_state VALUES(?,?)',(prefix,enc({'id':source['id'],'sourceRevision':source['revision'],'digest':item['digest'],'fileId':fid})))
        event(db,'telegram.personal.imported',source['id'],{'hasFile':fid is not None})
    return {'sourceId':source['id'],'fileId':fid,'reused':False}

def attachment(db,i):
    # Only an owner-selected existing asset from the local library, never an
    # arbitrary path, URL, library filename or bytes supplied by the requester.
    f=native(db,txt(i,180,True),True)
    if not f or f['kind'] not in ('File','FileVersion','Artifact'):stop('file_not_found')
    ref=txt(f['meta'].get('assetRef'),180,True)
    if not ref.startswith(('doc:','ppt:')):stop('document_asset_required')
    row=db.execute('SELECT digest,size,ready FROM astrid_assets WHERE ref=?',(ref,)).fetchone()
    if not row or not row[2]:stop('asset_not_ready')
    if not 0<row[1]<=MAX_FILE:stop('telegram_file_limit')
    name=re.sub(r'[<>:"/\\|?*\x00-\x1f]','_',''.join(c if c.isprintable() else '_' for c in f['title']))[:150].strip(' .') or 'document'
    if re.fullmatch(r'(?i)(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?',name):name='document_'+name
    return {'fileId':f['id'],'revision':f['revision'],'name':name,'sha256':row[0],'size':row[1],'private':bool(sensitive(db,f['id'])),'ref':ref}
def safe_outbound(s,i):
    i=str(UUID(i));return safe_folder(safe_folder(s.folder/'outbound')/i)
def stage_attachment(db,s,i,expected):
    current=attachment(db,expected['fileId'])
    if current!=expected:stop('attachment_changed_review_again')
    d=safe_outbound(s,i);path=d/current['name']
    # File is immutable, bounded and digest-checked before the upload call.
    h=hashlib.sha256();size=0;created=False
    try:
        fd=os.open(str(path),os.O_WRONLY|os.O_CREAT|os.O_EXCL|getattr(os,'O_NOFOLLOW',0),0o600);created=True
        with os.fdopen(fd,'wb') as out:
            for (b,) in db.execute('SELECT bytes FROM astrid_asset_parts WHERE ref=? ORDER BY part',(current['ref'],)):
                size+=len(b)
                if size>current['size']:stop('attachment_changed_review_again')
                h.update(b);out.write(b)
        if size!=current['size'] or h.hexdigest()!=current['sha256']:stop('attachment_changed_review_again')
        return path
    except Exception:
        if created:path.unlink(missing_ok=True)
        try:d.rmdir()
        except OSError:pass
        raise
def clean_attachment(s,i):
    try:
        root=s.folder/'outbound';d=root/str(UUID(i))
        for p in (root,d):
            if not p.exists() or p.is_symlink() or p.resolve()!=p: return
            st=p.lstat()
            if getattr(st,'st_file_attributes',0)&getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',0):return
        for p in d.iterdir():
            st=p.lstat()
            if stat.S_ISREG(st.st_mode) and not p.is_symlink():p.unlink()
        d.rmdir()
    except (OSError,ValueError):pass
def handle(db,folder,q):
    # This route is not registered as a model tool. All remote effects require
    # a named owner confirmation, exact chat scope, and the latest deny rules.
    action=q.get('action');k=str(Path(folder).resolve());s=CLIENTS.get(k)
    with LOCK:
        if action=='status':
            return {'available':libpath() is not None or s is not None,'connected':s is not None,'authorized':False if not s else s.account is not None,'scopeExpired':bool(s and time.monotonic()>s.until),'supported':True}
        if action=='connect':
            consent(q,action);check_policy(db,action)
            if s:stop('tdlib_already_connected')
            if CLIENTS:stop('tdlib_one_profile_per_process')
            path=libpath()
            if not path:stop('tdlib_library_not_configured')
            try:CLIENTS[k]=Session(folder,TdJson(path))
            except (OSError,AttributeError):stop('tdlib_library_incompatible')
            return {'connected':True}
        if not s:stop('tdlib_not_connected')
        if action=='disconnect':
            consent(q,action);s.req('close',timeout=4);CLIENTS.pop(k,None);return {'connected':False}
        check_policy(db,action)
        if time.monotonic()>s.until:stop('tdlib_scope_expired')
        if action=='auth_state':
            a=s.state();n=auth_name(a)
            if n=='authorizationStateReady':s.ready()
            return {'state':n,'accountId':str(s.account) if s.account else None,'qrLink':a.get('link') if n=='authorizationStateWaitOtherDeviceConfirmation' else None}
        if action in AUTH_STATES:
            consent(q,action)
            if auth_name(s.state())!=AUTH_STATES[action]:stop('tdlib_wrong_auth_state')
            if action=='parameters':
                api=q.get('apiId');h=txt(q.get('apiHash'),64,True);secret=txt(q.get('databaseKey'),200,True)
                if type(api)!=int or not 1<=api<=2**31-1 or not re.fullmatch('[a-fA-F0-9]{32}',h) or len(secret)<16:stop('invalid_tdlib_parameters')
                s.req('setTdlibParameters',use_test_dc=q.get('testDc') is True,database_directory=str(s.folder/'database'),files_directory=str(s.files),database_encryption_key=base64.b64encode(secret.encode()).decode(),use_file_database=True,use_chat_info_database=True,use_message_database=False,use_secret_chats=False,api_id=api,api_hash=h,system_language_code='ru',device_model='ASTRID local',system_version='desktop',application_version='ASTRID 0.1')
            elif action=='phone':
                v=txt(q.get('value'),24,True)
                if not re.fullmatch(r'\+[1-9]\d{6,14}',v):stop('invalid_phone')
                s.req('setAuthenticationPhoneNumber',phone_number=v,settings=None)
            elif action=='code':s.req('checkAuthenticationCode',code=txt(q.get('value'),30,True))
            elif action=='password':s.req('checkAuthenticationPassword',password=txt(q.get('value'),256,True))
            elif action=='email':s.req('setAuthenticationEmailAddress',email_address=txt(q.get('value'),250,True))
            elif action=='email_code':s.req('checkAuthenticationEmailCode',code={'@type':'emailAddressAuthenticationCode','code':txt(q.get('value'),30,True)})
            else:s.req('requestQrCodeAuthentication',other_user_ids=[])
            return {'accepted':True,'state':auth_name(s.state())}
        s.ready()
        if action=='list':
            consent(q,action);s.catalog={}
            rows=s.req('getChats',chat_list=None,limit=20).get('chat_ids',[])
            if not rows:
                try:s.req('loadChats',timeout=5,chat_list=None,limit=20)
                except Exception:pass
                rows=s.req('getChats',chat_list=None,limit=20).get('chat_ids',[])
            end=time.monotonic()+9
            for cid in rows[:20]:
                if time.monotonic()>end:break
                try:c=s.chat(cid)
                except Exception:continue
                s.catalog[cid]=c
            return {'items':list(s.catalog.values()),'limited':len(s.catalog)<len(rows)}
        if action=='select':
            consent(q,action);cid=identifier(q.get('chatId'));c=s.catalog.get(cid)
            if not c or c['title']!=q.get('title'):stop('chat_not_previewed')
            c=s.chat(cid)
            if c['title']!=q.get('title'):stop('chat_changed_reselect')
            s.selected[cid]=c;return {'chat':c}
        if action=='unselect':
            cid=identifier(q.get('chatId'));s.selected.pop(cid,None)
            s.preview={k:v for k,v in s.preview.items() if k[0]!=cid};s.drafts={k:v for k,v in s.drafts.items() if v['chatId']!=str(cid)}
            return {'removed':True}
        if action=='history':
            consent(q,action);cid=identifier(q.get('chatId'));c=s.selected_chat(cid)
            found=s.req('getChatHistory',chat_id=cid,from_message_id=0,offset=0,limit=20,only_local=False).get('messages',[])
            items=[]
            for row in found[:20]:
                v=serialize_message(row,cid)
                if v:items.append(v);s.preview[(cid,v['messageId'])]=v
            if len(s.preview)>100:s.preview=dict(list(s.preview.items())[-100:])
            return {'chat':c,'items':items}
        if action=='import':
            consent(q,action);cid=identifier(q.get('chatId'));chat=s.selected_chat(cid);mid=str(identifier(q.get('messageId')));preview=s.preview.get((cid,mid))
            if not preview or preview['digest']!=q.get('digest'):stop('message_not_previewed')
            current=serialize_message(s.req('getMessage',chat_id=cid,message_id=int(mid)),cid)
            if not current or current['digest']!=preview['digest']:stop('message_changed_preview_again')
            data=fetch_bytes(s,current['document']) if q.get('includeFile') is True else None
            return store_message(db,s,chat,current,data)
        if action=='draft':
            file_id=q.get('fileId');document=None
            if file_id is not None:
                if q.get('confirm')!='prepare-document':stop('confirmation_required')
                document=attachment(db,file_id);text=txt(q.get('text',''),900)
            else:
                consent(q,action);text=txt(q.get('text'),3500,True)
            cid=identifier(q.get('chatId'));chat=s.selected_chat(cid)
            if chat['type']!='chatTypePrivate' or not chat['canWrite']:stop('personal_send_private_only')
            if len(s.drafts)>=50:stop('telegram_draft_limit')
            i=str(uuid4());d={'id':i,'chatId':str(cid),'title':chat['title'],'text':text,'accountId':str(s.account)}
            if document:d['attachment']=document
            d['digest']=hash_obj(d);s.drafts[i]=d
            public={**d}
            if document:public['attachment']={k:v for k,v in document.items() if k!='ref'}
            return {'draft':public,'paidStars':0}
        if action=='send':
            i=txt(q.get('draftId'),36,True);d=s.drafts.get(i)
            prior=db.execute('SELECT v FROM rt_state WHERE k=?',('tdlib-send:'+i,)).fetchone()
            if prior:
                receipt=json.loads(prior[0])
                if receipt['accountId']!=str(s.account):stop('tdlib_account_changed')
                return {'receipt':receipt,'replayed':True}
            if not d or q.get('confirm')!='send:'+d['chatId']+':'+d['digest']:stop('confirmation_required')
            chat=s.selected_chat(int(d['chatId']))
            if not chat['canWrite'] or chat['type']!='chatTypePrivate' or chat['title']!=d['title']:stop('chat_changed_reselect')
            if time.monotonic()>s.until:stop('tdlib_scope_expired')
            # Persist the attempt before sending: no silent duplicate after a timeout.
            receipt={'id':i,'accountId':d['accountId'],'chatId':d['chatId'],'digest':d['digest'],'state':'unconfirmed','at':now()}
            formatted={'@type':'formattedText','text':d['text'],'entities':[]}
            content={'@type':'inputMessageText','text':formatted,'link_preview_options':{'@type':'linkPreviewOptions','is_disabled':True},'clear_draft':False}
            doc=d.get('attachment')
            if doc:
                path=stage_attachment(db,s,i,doc)
                receipt['attachment']={k:v for k,v in doc.items() if k!='ref'}
                content={'@type':'inputMessageDocument','document':{'@type':'inputFileLocal','path':str(path)},'thumbnail':None,'disable_content_type_detection':True,'caption':formatted}
            try:
                with db:db.execute('INSERT INTO rt_state VALUES(?,?)',('tdlib-send:'+i,enc(receipt)))
            except BaseException:
                if doc:clean_attachment(s,i)
                raise
            s.drafts.pop(i,None)
            try:
                result=s.req('sendMessage',chat_id=int(d['chatId']),topic_id=None,reply_to=None,options={'@type':'messageSendOptions','paid_message_star_count':0,'allow_paid_broadcast':False},reply_markup=None,input_message_content=content)
                if result.get('chat_id')==int(d['chatId']) and type(result.get('id'))==int:
                    receipt['messageId']=str(result['id'])
                    state=result.get('sending_state')
                    receipt['state']='sent' if state is None else 'failed' if auth_name(state)=='messageSendingStateFailed' else 'pending'
            finally:
                with db:db.execute('UPDATE rt_state SET v=? WHERE k=?',(enc(receipt),'tdlib-send:'+i));event(db,'telegram.personal.send_attempt',data={'receiptId':i,'state':receipt['state']})
                if doc and receipt['state'] in ('sent','failed'):clean_attachment(s,i)
            return {'receipt':receipt}
        if action=='send_status':
            i=txt(q.get('draftId'),36,True);r=db.execute('SELECT v FROM rt_state WHERE k=?',('tdlib-send:'+i,)).fetchone()
            if not r:stop('not_found')
            receipt=json.loads(r[0])
            if receipt['accountId']!=str(s.account):stop('tdlib_account_changed')
            s.client.poll()
            if receipt.get('state')=='pending' and receipt.get('messageId'):
                result=s.client.sent.get((int(receipt['chatId']),int(receipt['messageId'])))
                if result:
                    receipt.update(result)
                    with db:db.execute('UPDATE rt_state SET v=? WHERE k=?',(enc(receipt),'tdlib-send:'+i))
            if receipt.get('attachment') and receipt['state'] in ('sent','failed'):clean_attachment(s,i)
            return {'receipt':receipt}
        stop('unknown_action')
