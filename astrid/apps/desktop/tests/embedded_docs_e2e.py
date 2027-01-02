"""Genuine Apache GenOffice Docs browser renderer under isolated MessagePort."""
import base64,functools,hashlib,io,json,os,subprocess,sys,tempfile,threading
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright
here=Path(__file__).resolve().parents[1]
core=Path(os.environ.get('ASTRID_QA_CORE',here.parents[1]))
sys.path.insert(0,str(core))
from tests.test_office_handoff import fixtures,verify,native_cli_edit,hash_,mutate
out=Path(os.environ.get('ASTRID_QA_OUT','/tmp/ast-genoffice-embedded'));out.mkdir(parents=True,exist_ok=True)
csp=json.loads((here/'src-tauri/tauri.conf.json').read_text())['app']['security']['csp']
class H(SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
 def end_headers(self):self.send_header('Content-Security-Policy',csp);return super().end_headers()
data=fixtures()
with tempfile.TemporaryDirectory() as tmp:
 tmp=Path(tmp);profile=tmp/'profile';profile.mkdir()
 env={**os.environ}
 env.pop('DISPLAY',None);env.pop('WAYLAND_DISPLAY',None)
 init="from pathlib import Path;import sys;from core.api.desktop import serve;serve(Path(sys.argv[1]))"
 proc=subprocess.Popen([os.getenv('ASTRID_QA_PYTHON',sys.executable),'-c',init,str(profile)],cwd=core,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,encoding='utf8',env=env)
 lock=threading.Lock()
 def call(request):
  with lock:
   proc.stdin.write(json.dumps(request,ensure_ascii=False)+'\n');proc.stdin.flush();s=proc.stdout.readline()
   if not s:raise RuntimeError('core died '+proc.stderr.read())
   return json.loads(s)
 server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(H,directory=str(here/'dist')));threading.Thread(target=server.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as pw:
   br=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_EXECUTABLE','/tmp/chromium'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=br.new_context(viewport={'width':1440,'height':1000},locale='ru-RU',accept_downloads=True);p=ctx.new_page();p.set_default_timeout(30000);errors=[];external=[];p.on('pageerror',lambda e:(errors.append(str(e)),print('PAGEERROR',str(e),flush=True)));p.on('console',lambda msg:print('CONSOLE',msg.type,msg.text[:500],flush=True) if msg.type in ['error','warning'] else None)
   base='http://127.0.0.1:'+str(server.server_port)
   def route(r):
    if r.request.url.startswith(base+'/') or r.request.url.startswith(('data:','blob:')):r.continue_()
    else:external.append(r.request.url);r.abort()
   p.route('**/*',route);p.expose_binding('__astridInvoke',lambda source,cmd,args:call(args['request']) if source['frame']==p.main_frame else {'error':'not_parent'});p.add_init_script("if(window===window.top)window.__TAURI_INTERNALS__={invoke:(c,a)=>window.__astridInvoke(c,a)}")
   p.goto(base,wait_until='networkidle');p.get_by_role('button',name='Полевой журнал',exact=True).click();f=p.locator('astrid-field')
   def get(n,scope=None):return (scope if scope is not None else f).get_by_role('button',name=n,exact=True)
   def approve(n,scope=None):p.once('dialog',lambda a:a.accept());get(n,scope).click()
   def state():return p.evaluate("async()=>{let f=document.querySelector('astrid-field'),A=AstridField;return await A.all(f.db)}")
   def rec(title):return next(x for x in state() if x['title']==title)
   def asset(d,version=-1):return base64.b64decode(p.evaluate("""async hash=>{let f=document.querySelector('astrid-field'),A=AstridField,b=new Uint8Array(await (await A.getAsset(f.db,hash)).arrayBuffer());let s='';for(let i=0;i<b.length;i+=16000)s+=String.fromCharCode(...b.slice(i,i+16000));return btoa(s)}""",d['versions'][version]['hash']))
   title='QA-Embedded.docx';raw=data['docx'];get('Мастерская').click();print('WORKSPACE',flush=True);get('Точная правка Office').click();p.get_by_label('Открыть пакет Office').set_input_files({'name':title,'mimeType':'application/octet-stream','buffer':raw});get('Визуальная правка выбранного Office').wait_for()
   d=rec(title);assert asset(d)==raw and d['private'];print('IMPORTED',flush=True)
   box=f.locator('.embedded-docs-panel').first
   approve('Открыть полный редактор Word',box);print('OPEN',box.inner_text(),flush=True)
   frame=box.frame_locator('iframe')
   try:box.get_by_text('GenOffice Docs готов · локальная копия',exact=True).wait_for(timeout=24000)
   except Exception:
    print('BOX',box.inner_text(),flush=True);print('FRAME',frame.locator('body').inner_text()[:1000],flush=True);p.screenshot(path=str(out/'debug.png'));raise
   edit=frame.locator('[contenteditable=true]').first;edit.wait_for()
   print('EDITOR',edit.inner_text()[:100],frame.locator('body').inner_text()[:2000],flush=True)
   assert p.evaluate("""()=>{let e=document.querySelector('astrid-field').shadowRoot.querySelector('iframe[title="GenOffice Docs · полный Word"]');try{return !!e.contentWindow.document}catch{return false}}""")==False
   assert not frame.locator('html').evaluate("()=>!!window.__TAURI_INTERNALS__")
   edit.click();p.keyboard.press('End');p.keyboard.type(' Embedded Word edit')
   box.get_by_text('Локальный черновик Word сохранён',exact=False).wait_for(timeout=20000)
   get('Сохранить версию Word',box).click()
   box.get_by_text('Новая версия Word сохранена; исходник не изменён.',exact=True).wait_for()
   d=rec(title);assert len(d['versions'])==2 and asset(d,0)==raw and asset(d)!=raw
   from docx import Document
   actual=Document(io.BytesIO(asset(d)))
   print('SAVED',[(x.text,x.style.name) for x in actual.paragraphs],flush=True)
   assert any('Embedded Word edit' in x.text for x in actual.paragraphs) and actual.tables
   get('Развернуть редактор Word',box).click();box.locator('iframe').screenshot(path=str(out/'real-genoffice-docs.png'));get('Развернуть редактор Word',box).click()
   # Keep a later local draft, simulate another window committing a revision,
   # then verify the stale candidate cannot overwrite and remains downloadable.
   edit.click();p.keyboard.press('End');p.keyboard.type(' Later draft')
   box.get_by_text('Локальный черновик Word сохранён',exact=False).wait_for(timeout=20000)
   p.evaluate("""async id=>{let f=document.querySelector('astrid-field'),A=AstridField,d=await A.get(f.db,id);await A.commitDocument(f.db,d,x=>({...x,versions:[...x.versions,{at:Date.now(),hash:x.versions[0].hash,reason:'other window'}]}))}""",d['id'])
   get('Сохранить версию Word',box).click();box.get_by_text('Конфликт версий:',exact=False).wait_for();assert asset(rec(title))==raw and len(rec(title)['versions'])==3
   box.locator('details').filter(has_text='Черновики полного Word').locator('summary').click();box.get_by_role('button',name='Скачать Word',exact=False).first.wait_for()
   with p.expect_download() as downloaded:box.get_by_role('button',name='Скачать Word',exact=False).first.click()
   check=Document(downloaded.value.path());assert any('Later draft' in a.text for a in check.paragraphs)
   assert p.evaluate("""async id=>{let f=document.querySelector('astrid-field'),A=AstridField,rows=await A.listDrafts(f.db,id);return rows.some(r=>r.kind==='embedded-docs'&&r.data.hash&&r.data.size)}""",d['id'])
   print('PASS genuine GenOffice Docs actual UI with source SHA and CAS; sandbox child cannot access parent DOM/Tauri.',flush=True)
   print('ERRORS',errors,'EXTERNAL',external,flush=True)
   assert not errors and not external
   br.close()
 finally:
  proc.stdin.close();proc.wait(timeout=20);server.shutdown()
