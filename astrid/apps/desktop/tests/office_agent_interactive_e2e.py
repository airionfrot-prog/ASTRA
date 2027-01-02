"""Actual production ASTRID UI, local GenOffice and binary Office scheduler.
Deterministic tool requests (registered DSH agent tools proven separately).
"""
import base64,functools,hashlib,io,json,os,subprocess,sys,tempfile,threading,time
from pathlib import Path
from uuid import uuid4
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright
from docx import Document
here=Path(__file__).resolve().parents[1];core=Path(os.environ.get('ASTRID_QA_CORE',here.parents[1]))
out=Path(os.environ.get('ASTRID_QA_OUT','/tmp/ast-office-agent-ui'));out.mkdir(parents=True,exist_ok=True)
csp=json.loads((here/'src-tauri/tauri.conf.json').read_text())['app']['security']['csp']
class H(SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
 def end_headers(self):self.send_header('Content-Security-Policy',csp);return super().end_headers()
with tempfile.TemporaryDirectory() as tmp:
 folder=Path(tmp)/'profile';folder.mkdir()
 proc=subprocess.Popen([os.getenv('ASTRID_QA_PYTHON',sys.executable),'-c',"from pathlib import Path;import sys;from core.api.desktop import serve;serve(Path(sys.argv[1]))",str(folder)],cwd=core,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,encoding='utf8')
 lock=threading.Lock()
 def call(q):
  with lock:
   proc.stdin.write(json.dumps(q,ensure_ascii=False)+'\n');proc.stdin.flush();s=proc.stdout.readline()
   if not s:raise RuntimeError('core died '+proc.stderr.read())
   return json.loads(s)
 def rpc(action,**q):return call({'op':'runtime','action':action,'requestId':str(uuid4()),**q})
 def work(tool,args):return rpc('run.enqueue',tool=tool,args=args)['run']
 def wait(r):
  for _ in range(80):
   x=rpc('run.get',id=r['id'])['run']
   if x['state']=='completed':return x['result']
   if x['state'] in ('error','cancelled'):raise AssertionError(x)
   time.sleep(.15)
  raise AssertionError('Run not completed')
 def proposal(r):return next(p for p in rpc('proposal.list')['items'] if p['runId']==r['id'])
 def entity(i):return rpc('entity.get',id=i)['entity']
 def raw(e):
  ref=e['meta']['assetRef'];d=call({'op':'asset','action':'stat','ref':ref})
  data=b''.join(base64.b64decode(call({'op':'asset','action':'get','ref':ref,'part':n})) for n in range(d['parts']))
  assert hashlib.sha256(data).hexdigest()==e['meta']['sha256'];return data
 def base(e):return dict(id=e['id'],revision=e['revision'],digest=e['meta']['sha256'])
 server=ThreadingHTTPServer(('127.0.0.1',0),functools.partial(H,directory=str(here/'dist')));threading.Thread(target=server.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as pw:
   br=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_EXECUTABLE','/tmp/chromium'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=br.new_context(viewport={'width':1440,'height':1000},locale='ru-RU',accept_downloads=True)
   p=ctx.new_page();p.set_default_timeout(25000);errors=[];external=[];p.on('pageerror',lambda e:errors.append(str(e)))
   address='http://127.0.0.1:'+str(server.server_port)
   p.route('**/*',lambda r:r.continue_() if r.request.url.startswith((address+'/','data:','blob:')) else (external.append(r.request.url),r.abort()))
   p.expose_binding('__astridInvoke',lambda source,cmd,args:call(args['request']) if source['frame']==p.main_frame else {'error':'not_parent'})
   p.add_init_script("if(window===window.top)window.__TAURI_INTERNALS__={invoke:(c,a)=>window.__astridInvoke(c,a)}")
   p.goto(address,wait_until='networkidle');p.get_by_role('button',name='Полевой журнал',exact=True).click();f=p.locator('astrid-field')
   def get(n,scope=None):return (scope if scope is not None else f).get_by_role('button',name=n,exact=True)
   def approve(n,scope=None):p.once('dialog',lambda a:a.accept());get(n,scope).click()
   def screenshot(n):p.screenshot(path=str(out/(n+'.png')))
   def local(i):return p.evaluate("""async id=>{let f=document.querySelector('astrid-field'),A=AstridField;return (await A.all(f.db,'File')).find(d=>d.coreId===id)}""",i)
   def local_bytes(d):
    return base64.b64decode(p.evaluate("""async hash=>{let f=document.querySelector('astrid-field'),A=AstridField,b=new Uint8Array(await (await A.getAsset(f.db,hash)).arrayBuffer());let s='';for(let i=0;i<b.length;i+=16000)s+=String.fromCharCode(...b.slice(i,i+16000));return btoa(s)}""",d['versions'][-1]['hash']))
   def result(i,rev):
    get('Поручения').click();get('Обновить',f).first.click();f.get_by_text('Файлы из завершённых поручений',exact=True).click();get('Открыть результат Office · '+i[:8]+' · v'+str(rev)).click();get('Открыть проверенную редакцию Office').wait_for()
   def edit_local(text):
    box=f.locator('.embedded-docs-panel').first;approve('Открыть полный редактор Word',box);box.get_by_text('GenOffice Docs готов · локальная копия',exact=True).wait_for(timeout=40000);frame=box.frame_locator('iframe');ed=frame.locator('[contenteditable=true]').first;ed.click();p.keyboard.press('End');p.keyboard.type(text);box.get_by_text('Локальный черновик Word сохранён',exact=False).wait_for(timeout=20000);get('Сохранить версию Word',box).click();box.get_by_text('Новая версия Word сохранена; исходник не изменён.',exact=True).wait_for();return box
   spec={'format':'docx','title':'Agent UI fixture','sections':[{'title':'Section','blocks':[{'type':'paragraph','text':'Original exact paragraph'},{'type':'table','rows':[['Key','Value'],['A','8']]}]}]}
   created=work('office.author',{'spec':spec});get('Поручения').click();get('Принять изменение').click();done=wait(created);i=done['artifactId'];initial=entity(i);original=raw(initial)
   stale=work('office.edit',{**base(initial),'changes':[{'type':'docx.paragraph.add','style':'Normal','text':'Stale agent text'}]})
   result(i,1);get('Просмотреть структуру Office локально').click();f.get_by_text('Original exact paragraph',exact=False).first.wait_for();screenshot('01-owner-binary-inspection')
   approve('Открыть проверенную редакцию Office');get('Открыть полный редактор Word').wait_for();assert local_bytes(local(i))==original
   edit_local(' Interactive local edit')
   edited=local_bytes(local(i));assert edited!=original and any('Interactive local edit' in x.text for x in Document(io.BytesIO(edited)).paragraphs)
   approve('Синхронизировать текущую сохранённую редакцию Office');f.get_by_text('Сохранена общая редакция v2',exact=False).first.wait_for()
   after=entity(i);assert after['revision']==2 and raw(after)==edited,(after,hashlib.sha256(edited).hexdigest(),local(i))
   get('Поручения').click();pid=proposal(stale)['id'];approve('Подтвердить точные правки Office '+pid[:8]);f.get_by_text('office_revision_conflict',exact=False).first.wait_for();assert raw(entity(i))==edited
   fresh=work('office.edit',{**base(after),'changes':[{'type':'docx.paragraph.add','style':'Normal','text':'Approved current agent text'}]})
   get('Обновить').first.click();pid2=proposal(fresh)['id'];get('Проверить структуру правки '+pid2[:8]).click();f.get_by_text('Проверена рабочая структура.',exact=False).wait_for();screenshot('02-review-current-proposal')
   approve('Подтвердить точные правки Office '+pid2[:8]);updated=wait(fresh);core_latest=entity(i);assert core_latest['revision']==3;new=raw(core_latest);assert any('Approved current agent text' in x.text for x in Document(io.BytesIO(new)).paragraphs)
   # Existing local editor has no outstanding changes after syncing. Bring in
   # the actual new agent-produced binary version, retaining earlier bytes.
   result(i,3);approve('Открыть проверенную редакцию Office');get('Открыть полный редактор Word').wait_for();assert local_bytes(local(i))==new and len(local(i)['versions'])==3
   box=edit_local(' Unsynced second local edit');local_new=local_bytes(local(i));assert local_new!=new
   # Independent agent edit wins the core revision; local bytes are not silently
   # overwritten. Owner explicitly opens a separate private copy.
   concurrent=work('office.edit',{**base(core_latest),'changes':[{'type':'docx.paragraph.add','style':'Normal','text':'Concurrent approved agent edit'}]})
   get('Поручения').click();pid3=proposal(concurrent)['id'];approve('Подтвердить точные правки Office '+pid3[:8]);wait(concurrent);current=entity(i);assert current['revision']==4
   result(i,4);approve('Открыть проверенную редакцию Office');f.get_by_text('Есть несинхронизированная локальная правка',exact=False).first.wait_for();assert local_bytes(local(i))==local_new
   approve('Открыть отдельную закрытую копию Office');get('Открыть полный редактор Word').wait_for();assert local_bytes(local(i))==local_new
   copy=p.evaluate("""async id=>{let f=document.querySelector('astrid-field'),A=AstridField;return (await A.all(f.db,'File')).find(d=>d.coreCopyOrigin===id)}""",i);assert copy['private'] and not copy.get('coreId') and local_bytes(copy)==raw(current)
   screenshot('03-safe-separate-office-copy')
   assert not errors and not external,(errors,external)
   print('PASS actual interactive GenOffice -> sync exact version -> stale approved agent edit blocked -> current approved edit opened, separate closed conflict copy, zero page errors/external requests',flush=True)
   br.close()
 finally:
  proc.stdin.close();proc.wait(timeout=20);server.shutdown()
