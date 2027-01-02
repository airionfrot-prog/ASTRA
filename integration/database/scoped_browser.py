"""Fresh, owner-scoped static-form browser. Never attaches to existing browser,
provider, DSH conversation, profile, cookies, or storage. No page JS, uploads,
secrets, arbitrary selectors/code or unapproved form effects."""
from __future__ import annotations
import hashlib
import importlib.util
import ipaddress
import json
import os
import queue
import re
import socket
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit,urlunsplit,urljoin,parse_qsl,urlencode
from uuid import uuid4,UUID
from core.application.runtime_entities import stop
SESSIONS={};LOCK=threading.RLock()
TTL=15*60;CAP=30_000
BLOCKED=re.compile(r'pass(?:word)?|парол|token|secret|otp|cvv|cvc|pin.?code|card.?number|credit|billing|платёж|платеж|номер карты|код подтверж|ключ доступа',re.I)
def exact(q,ks):
    if not isinstance(q,dict) or set(q)-set(ks.split()):stop('browser_unknown_fields')
def safe_text(v,n):
    if not isinstance(v,str) or len(v)>n or re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f]',v):stop('browser_text_invalid')
    return v
def origin(u):
    p=urlsplit(u)
    if p.scheme not in ('http','https') or not p.hostname or p.username or p.password:stop('browser_url_invalid')
    try:return f'{p.scheme}://{p.hostname.lower()}'+(':'+str(p.port) if p.port and p.port!=(443 if p.scheme=='https' else 80) else '')
    except ValueError:stop('browser_url_invalid')
def allowed_url(u):
    u=safe_text(u,2000);p=urlsplit(u);orig=origin(u)
    if p.fragment or p.username or p.password or '\\' in u:stop('browser_url_invalid')
    test=os.getenv('ASTRID_SCOPED_BROWSER_TEST_ORIGIN','')
    if test and orig==test and p.scheme=='http' and p.hostname=='127.0.0.1' and p.port:
        return orig,True
    if p.scheme!='https' or p.port not in (None,443) or not re.fullmatch(r'[A-Za-z0-9.-]{1,253}',p.hostname) or p.hostname in ('localhost','localhost.localdomain') or p.hostname.endswith(('.local','.internal','.localhost')):stop('browser_https_public_origin_required')
    # Public origin scope only. DNS is checked again for each routed request.
    public_dns(p.hostname)
    return orig,False
def public_dns(host):
    try:
        # Keep IP/hop validation fail closed; DNS lookup is part of explicitly selected URL.
        infos=socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)
        addresses={ipaddress.ip_address(a[4][0]) for a in infos}
        if not addresses or any(not addr.is_global for addr in addresses):stop('browser_public_origin_required')
        ips=sorted(str(a) for a in addresses if a.version==4)
        if not ips:stop('browser_public_ipv4_required')
        return ips[0]
    except (OSError,ValueError):stop('browser_dns_unavailable')
def digest(v):
    return hashlib.sha256(json.dumps(v,ensure_ascii=True,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def enabled():
    return os.getenv('ASTRID_SCOPED_BROWSER_ENABLE')=='1' and importlib.util.find_spec('playwright') is not None
class Session:
    def __init__(self,url,orig,test):
        self.id=str(uuid4());self.url=url;self.origin=orig;self.test=test;self.host=urlsplit(url).hostname;self.pinned=None if test else public_dns(self.host);self.calls=queue.Queue(maxsize=3);self.until=time.monotonic()+TTL;self.ready=threading.Event();self.error=None;self.plan=None;self.request=None;self.snap=None;self.closed=False;self.admitted=0;self.blocked=0
        self.thread=threading.Thread(target=self.worker,daemon=True,name='astrid-scoped-browser');self.thread.start()
        if not self.ready.wait(18):self.closed=True;stop('browser_start_timeout')
        if self.error:stop(self.error)
    def admit(self,r):
        req=r.request
        try:
            if origin(req.url)!=self.origin:r.abort();self.blocked+=1;return
            if not self.test and urlsplit(req.url).hostname!=self.host:r.abort();self.blocked+=1;return
            # Never grant arbitrary writes. During a reviewed submission admit a
            # single exact native form request; all other writes are denied.
            p=urlsplit(req.url);method=req.method
            if method=='GET' and req.resource_type!='document':
                r.continue_();return
            if req.is_navigation_request() and self.request:
                want=self.request;payload=parse_qsl(req.post_data or '',keep_blank_values=True) if method=='POST' else parse_qsl(p.query,keep_blank_values=True)
                exact_path=(p.path or '/')==want['path']
                if not want['used'] and method==want['method'] and exact_path and sorted(payload)==sorted(want['values']) and (method!='POST' or p.query==want['query']):
                    want['used']=True;self.admitted+=1;r.continue_();return
                # A same-origin GET redirect after the admitted native request.
                if want['used'] and method=='GET' and req.redirected_from is not None:
                    r.continue_();return
                r.abort();self.blocked+=1;return
            if method=='GET':r.continue_();return
        except Exception:pass
        self.blocked+=1
        r.abort()
    def worker(self):
        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as pw:
                kwargs={'headless':True,'chromium_sandbox':not self.test,'timeout':12000}
                if not self.test:
                    # Enforce resolution at the browser, not a TOCTOU preflight.
                    # Fixed public IPv4, original hostname/TLS verification kept,
                    # no ambient/system proxy and no browser-profile reuse.
                    kwargs['args']=['--no-proxy-server','--disable-background-networking','--host-resolver-rules=MAP '+self.host+' '+self.pinned]
                executable=os.getenv('ASTRID_SCOPED_CHROMIUM')
                if executable:
                    p=Path(executable)
                    if not p.is_absolute() or not p.is_file():stop('browser_executable_unavailable')
                    kwargs['executable_path']=str(p.resolve())
                # Test-only exception is limited to the exact operator-specified
                # local synthetic origin. Never used with external URLs.
                browser=pw.chromium.launch(**kwargs)
                try:
                    ctx=browser.new_context(java_script_enabled=False,service_workers='block',accept_downloads=False,ignore_https_errors=False)
                    ctx.route('**/*',self.admit)
                    if hasattr(ctx,'route_web_socket'):ctx.route_web_socket('**/*',lambda ws:ws.close())
                    ctx.on('page',lambda p:p.close() if getattr(self,'page',None) and p!=self.page else None)
                    self.page=ctx.new_page();self.page.set_default_timeout(5000);self.page.set_default_navigation_timeout(10000)
                    self.page.goto(self.url,wait_until='domcontentloaded')
                    self.check_page()
                    self.ready.set()
                    while not self.closed and time.monotonic()<self.until:
                        try:name,args,reply=self.calls.get(timeout=.25)
                        except queue.Empty:continue
                        try:
                            if name=='close':self.closed=True;reply.put((True,{'closed':True}));break
                            value=getattr(self,'do_'+name)(args);reply.put((True,value))
                        except Exception as e:
                            from core.application.runtime_entities import RuntimeProblem
                            # Do not echo raw page/network text or browser command line.
                            reply.put((False,str(e) if isinstance(e,RuntimeProblem) else 'browser_action_failed'))
                finally:browser.close()
        except Exception as e:
            from core.application.runtime_entities import RuntimeProblem
            self.error=str(e) if isinstance(e,RuntimeProblem) else 'browser_engine_unavailable'
        finally:
            self.closed=True;self.ready.set()
    def call(self,name,q):
        if self.closed or time.monotonic()>=self.until:stop('browser_scope_expired')
        reply=queue.Queue(maxsize=1)
        try:self.calls.put((name,q,reply),timeout=1);ok,value=reply.get(timeout=16)
        except (queue.Empty,queue.Full):stop('browser_action_pending_unconfirmed')
        if not ok:stop(value)
        return value
    def check_page(self):
        if origin(self.page.url)!=self.origin:stop('browser_scope_changed')
    def form_desc(self):
        # Trusted, fixed inspection only. No user-supplied selector or JavaScript.
        all_forms=self.page.locator('form').evaluate_all("""forms=>forms.slice(0,20).map((f,i)=>({
          index:i, action:f.action,method:f.method.toUpperCase(),id:f.id,title:f.getAttribute('aria-label')||f.getAttribute('name')||'',
          target:f.target||'',encoding:f.enctype,total:f.elements.length,
          fields:[...f.elements].slice(0,40).map((x,j)=>({index:j,tag:x.tagName.toLowerCase(),type:(x.type||'').toLowerCase(),name:x.name||'',label:[...x.labels||[]].map(l=>l.innerText).join(' ').slice(0,120),disabled:!!x.disabled,readOnly:!!x.readOnly,required:!!x.required,inside:f.contains(x),visible:!!(x.offsetWidth||x.offsetHeight||x.getClientRects().length),autocomplete:x.autocomplete||'',override:x.hasAttribute('formaction')||x.hasAttribute('formmethod')||x.hasAttribute('formenctype')||x.hasAttribute('formtarget'),
          options:x.tagName==='SELECT'?[...x.options].map(z=>({value:z.value,label:z.text,disabled:z.disabled})).slice(0,60):[],value:['password','hidden','file'].includes((x.type||'').toLowerCase())?'':x.value
          }))}))""")
        out=[]
        for f in all_forms:
            reason='field_limit' if f['total']>40 else None
            try:
                if origin(f['action'])!=self.origin or urlsplit(f['action']).fragment or f['target'] not in ('','_self') or f['encoding']!='application/x-www-form-urlencoded' or f['method'] not in ('GET','POST'):reason='scope_or_method'
            except Exception:reason='scope_or_method'
            fields=[];seen=set()
            for item in f['fields']:
                t=item['type'];name=item['name']
                # Unsupported controls are not echoed with their values.
                if item['disabled']:continue
                if t in ('submit','button','reset') and not name and not item['override']:continue
                # Fail closed for hidden controls, password, files, named submit buttons,
                # sensitive account/financial labels, multiple selects and unknown types.
                if t not in ('text','email','number','search','url','tel','textarea','select-one') or not item['inside'] or not item['visible'] or item['readOnly'] or item['override'] or not name or name in seen or BLOCKED.search(name+' '+item['label']+' '+item['autocomplete']):
                    reason=reason or 'unsupported_or_sensitive_control';continue
                if not re.fullmatch(r'[A-Za-z0-9_.-]{1,100}',name) or len(item['value'])>1000:reason=reason or 'field_limit';continue
                seen.add(name);fields.append(item)
            out.append({**{k:f[k] for k in ('index','action','method','id','title')},'fields':fields if not reason else [],'supported':bool(fields) and not reason,'reason':reason})
        return out
    def snapshot(self):
        self.check_page()
        data={'sessionId':self.id,'url':self.page.url,'title':self.page.title()[:180],'text':self.page.locator('body').inner_text()[:CAP],'forms':self.form_desc(),'test':self.test}
        data['digest']=digest(data);return data
    def do_read(self,q):
        self.snap=self.snapshot();self.plan=None
        return self.snap
    def do_prepare(self,q):
        current=self.snapshot()
        if not self.snap or current['digest']!=q.get('snapshotDigest') or current['digest']!=self.snap['digest']:stop('browser_page_changed')
        idx=q.get('formIndex')
        forms=current['forms'];f=next((x for x in forms if x['index']==idx),None)
        if not f or not f['supported']:stop('browser_form_unsupported')
        values=q.get('values')
        if not isinstance(values,dict) or set(values)!={i['name'] for i in f['fields']}:stop('browser_exact_values_required')
        items=[]
        for i in f['fields']:
            v=safe_text(values[i['name']],1000)
            if i['required'] and not v:stop('browser_required_field')
            if i['type']=='select-one' and v not in [x['value'] for x in i['options'] if not x['disabled']]:stop('browser_form_value_invalid')
            items.append({'name':i['name'],'label':i['label'] or i['name'],'value':v,'index':i['index'],'type':i['type']})
        plan={'id':str(uuid4()),'sessionId':self.id,'page':current['url'],'action':f['action'],'method':f['method'],'fields':items,'formIndex':idx,'snapshotDigest':current['digest']}
        plan['digest']=digest(plan);self.plan={**plan,'until':time.monotonic()+180,'used':False};return plan
    def do_execute(self,q):
        plan=self.plan
        if not plan or plan['used'] or plan['until']<time.monotonic() or q.get('draftId')!=plan['id'] or q.get('confirm')!='submit:'+plan['digest']:stop('browser_confirmation_required')
        current=self.snapshot()
        if current['digest']!=plan['snapshotDigest']:stop('browser_page_changed')
        f=self.page.locator('form').nth(plan['formIndex'])
        # Check form state before mutating; JS-disabled page cannot run hidden actions.
        for item in plan['fields']:
            el=f.locator('[name="'+item['name']+'"]')
            if el.count()!=1:stop('browser_form_changed')
            if el.get_attribute('name')!=item['name']:stop('browser_form_changed')
            if item['type']=='select-one':el.select_option(value=item['value'])
            else:el.fill(item['value'])
            if el.input_value()!=item['value']:stop('browser_form_value_invalid')
        if not f.evaluate('(f)=>f.checkValidity()'):stop('browser_form_invalid')
        p=urlsplit(plan['action']);self.request={'path':p.path or '/','query':p.query,'method':plan['method'],'values':[(i['name'],i['value']) for i in plan['fields']],'used':False}
        plan['used']=True
        try:
            with self.page.expect_navigation(wait_until='domcontentloaded',timeout=10000) as navigation:
                f.evaluate('(f)=>f.requestSubmit()')
            response=navigation.value
            self.check_page()
            if not self.request['used'] or not response:stop('browser_unconfirmed')
            self.snap=None
            return {'state':'response_received','httpStatus':response.status,'url':self.page.url,'submitted':True,'approvedDigest':plan['digest'],'blockedRequests':self.blocked}
        except Exception:
            return {'state':'unconfirmed','submitted':None,'approvedDigest':plan['digest'],'blockedRequests':self.blocked}
        finally:self.request=None
    def do_selection(self,q):
        snapshot=self.snapshot()
        if not self.snap or snapshot['digest']!=q.get('snapshotDigest') or snapshot['digest']!=self.snap['digest']:stop('browser_page_changed')
        quote=safe_text(q.get('quote'),4000)
        if not quote.strip() or quote not in snapshot['text']:stop('browser_quote_not_present')
        return {'title':snapshot['title'] or self.origin,'body':quote,'url':snapshot['url'],'sourceDigest':snapshot['digest'],'test':self.test}
def session(folder,q):
    p=str(Path(folder).resolve());item=SESSIONS.get(p)
    if not item or item.id!=q.get('sessionId') or item.closed:stop('browser_scope_not_found')
    return item
def handle(db,folder,q):
    a=q.get('action')
    if a=='catalog':
        return {'available':enabled(),'engine':'isolated-playwright-static','testConfigured':bool(os.getenv('ASTRID_SCOPED_BROWSER_TEST_ORIGIN')),'maxScopeSec':TTL,'officialDSHSeparate':True}
    if not enabled():stop('browser_adapter_unavailable')
    if a=='open':
        from core.application.runtime_policy import denied
        if denied(db,'browser.open','external'):stop('permission_denied')
        exact(q,'op action url confirm')
        url=q.get('url')
        if q.get('confirm')!='open-fresh-origin':stop('browser_confirmation_required')
        orig,test=allowed_url(url)
        key=str(Path(folder).resolve())
        with LOCK:
            old=SESSIONS.get(key)
            if old and not old.closed:stop('browser_close_previous_scope')
            s=Session(url,orig,test);SESSIONS[key]=s
        return {'sessionId':s.id,'origin':orig,'test':test,'expiresIn':TTL,'fresh':True}
    s=session(folder,q)
    if a=='close':
        exact(q,'op action sessionId');return s.call('close',q)
    if a=='read':
        exact(q,'op action sessionId confirm')
        if q.get('confirm')!='read-selected-origin':stop('browser_confirmation_required')
        return s.call('read',q)
    if a=='prepare':
        exact(q,'op action sessionId snapshotDigest formIndex values confirm')
        if q.get('confirm')!='preview-form-only':stop('browser_confirmation_required')
        return s.call('prepare',q)
    if a=='execute':
        exact(q,'op action sessionId draftId confirm')
        from core.application.runtime_policy import denied
        # Both scoped browser tools obey explicit global/class deny.
        if denied(db,'browser.form.submit','external'):stop('permission_denied')
        return s.call('execute',q)
    if a=='save_selection':
        exact(q,'op action sessionId snapshotDigest quote confirm share requestId')
        if q.get('confirm')!='save-exact-browser-quote' or type(q.get('share')) is not bool:stop('browser_confirmation_required')
        data=s.call('selection',q)
        from core.application.runtime import handle as runtime
        return runtime(db,folder,{'op':'runtime','action':'entity.save','requestId':q.get('requestId'),'entity':{'kind':'Source','title':data['title'],'body':data['body'],'private':not q['share'],'meta':{'url':data['url'],'source':'scoped-browser','snapshotDigest':data['sourceDigest'],'testFixture':data['test']}}})
    stop('unknown_action')
