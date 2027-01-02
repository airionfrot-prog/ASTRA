"""Owner GUI handoff (production Vite+SQLite) with actual official GenOffice CLI.
This does not simulate or claim a native visual window, which requires an OS GUI.
"""
import base64,functools,hashlib,io,json,os,subprocess,sys,tempfile,threading
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright
here=Path(__file__).resolve().parents[1]
core=Path(os.environ.get('ASTRID_QA_CORE',here.parents[1]))
sys.path.insert(0,str(core))
from tests.test_office_handoff import fixtures,verify,native_cli_edit,hash_,mutate
out=Path(os.environ.get('ASTRID_QA_OUT','/tmp/ast-stage8/office'));out.mkdir(parents=True,exist_ok=True)
cli=Path(os.environ['ASTRID_QA_GENOFFICE_CLI']).resolve()
exe=Path(os.environ['ASTRID_QA_GENOFFICE_EXE']).resolve()
csp=json.loads((here/'src-tauri/tauri.conf.json').read_text())['app']['security']['csp']
class H(SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
 def end_headers(self):self.send_header('Content-Security-Policy',csp);return super().end_headers()
data=fixtures()
with tempfile.TemporaryDirectory() as tmp:
 tmp=Path(tmp);profile=tmp/'profile';profile.mkdir()
 env={**os.environ,'ASTRID_OFFICE_EDITOR':'genoffice','ASTRID_OFFICE_EXECUTABLE':str(exe),'ASTRID_OFFICE_EXECUTABLE_SHA256':hash_(exe.read_bytes())}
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
   br=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_EXECUTABLE','/tmp/chromium'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=br.new_context(viewport={'width':1440,'height':1000},locale='ru-RU',accept_downloads=True);p=ctx.new_page();p.set_default_timeout(30000);errors=[];external=[];p.on('pageerror',lambda e:errors.append(str(e)))
   base='http://127.0.0.1:'+str(server.server_port)
   def route(r):
    if r.request.url.startswith(base+'/') or r.request.url.startswith(('data:','blob:')):r.continue_()
    else:external.append(r.request.url);r.abort()
   p.route('**/*',route);p.expose_binding('__astridInvoke',lambda source,cmd,args:call(args['request']));p.add_init_script("window.__TAURI_INTERNALS__={invoke:(c,a)=>window.__astridInvoke(c,a)}")
   p.goto(base,wait_until='networkidle');p.get_by_role('button',name='Полевой журнал',exact=True).click();f=p.locator('astrid-field')
   def get(n,scope=None):return (scope if scope is not None else f).get_by_role('button',name=n,exact=True)
   def approve(n,scope=None):p.once('dialog',lambda a:a.accept());get(n,scope).click()
   def state():return p.evaluate("async()=>{let f=document.querySelector('astrid-field'),A=AstridField;return await A.all(f.db)}")
   def rec(title):return next(x for x in state() if x['title']==title)
   def asset(d,version=-1):return base64.b64decode(p.evaluate("""async hash=>{let f=document.querySelector('astrid-field'),A=AstridField,b=new Uint8Array(await (await A.getAsset(f.db,hash)).arrayBuffer());let s='';for(let i=0;i<b.length;i+=16000)s+=String.fromCharCode(...b.slice(i,i+16000));return btoa(s)}""",d['versions'][version]['hash']))
   def sessions(d):return call({'op':'office_handoff','action':'list','docId':d['id']})['items']
   def open_native():
    box=f.locator('.native-office-panel').first
    box.locator('summary').first.click();get('Подготовить рабочую копию Office',box).wait_for()
    return box
   def launch_copy(box,d):
    box.get_by_text('Байты редактора проверены; графический сеанс этого компьютера недоступен.',exact=True).wait_for()
    approve('Подготовить рабочую копию Office',box);box.get_by_text('Рабочая копия готова, оригинал сохранён; редактор ещё не запускался.',exact=True).wait_for()
    s=sessions(d)[0];assert s['sourceSha256']==d['versions'][-1]['hash'] and s['sourceVerified']
    assert get('Открыть в GenOffice',box).is_disabled()
    return s
   get('Мастерская').click()
   for kind,raw in data.items():
    title='QA-Native.'+kind
    get('Точная правка Office').click();p.get_by_label('Открыть пакет Office').set_input_files({'name':title,'mimeType':'application/octet-stream','buffer':raw});get('Визуальная правка выбранного Office').wait_for()
    d=rec(title);assert asset(d)==raw and d['private']
    box=open_native();s=launch_copy(box,d)
    work=Path(s['workingPath']);assert work.read_bytes()==raw
    native_cli_edit(cli,kind,work)
    ready=work.read_bytes();assert ready!=raw
    approve('Проверить сохранённую рабочую копию',box);box.get_by_text('Редакция проверена. Просмотрите изменения и сохраните её отдельно.',exact=True).wait_for()
    box.get_by_text('Состав изменений OOXML',exact=True).click();box.scroll_into_view_if_needed();p.screenshot(path=str(out/('roundtrip-'+kind+'.png')))
    try:
     with p.expect_download(timeout=10000) as downloaded:get('Скачать проверенную native-редакцию',box).click()
    except Exception:
     print('DOWNLOAD FAILED',kind,box.inner_text(),errors,flush=True);raise
    assert Path(downloaded.value.path()).read_bytes()==ready
    approve('Сохранить новую версию native Office',box)
    get('Визуальная правка выбранного Office').wait_for()
    p.wait_for_function("""title=>new Promise(async ok=>{let f=document.querySelector('astrid-field');if(!f?.db)return ok(false);let d=(await AstridField.all(f.db)).find(x=>x.title===title);ok(d?.versions?.length===2)})""",arg=title)
    d=rec(title);assert asset(d,0)==raw and asset(d)==ready and d['versions'][-1]['nativeSessionId']==s['sessionId'];verify(kind,asset(d),True)
    assert sessions(d)[0]['commitReceipt']['savedDocId']==d['id']
    get('Визуальная правка выбранного Office').click();f.locator('.office-visual-viewport').wait_for();p.screenshot(path=str(out/('visual-'+kind+'.png')))
    get('К списку файлов Office').click()
   # Cross-window/older base conflict: exact local edit during verified native session.
   title='QA-conflict.docx';distinct=mutate(data['docx'],{'docProps/core.xml':__import__('zipfile').ZipFile(io.BytesIO(data['docx'])).read('docProps/core.xml').replace(b'</cp:coreProperties>',b' </cp:coreProperties>')});p.get_by_label('Открыть пакет Office').set_input_files({'name':title,'mimeType':'application/octet-stream','buffer':distinct});get('Визуальная правка выбранного Office').wait_for();d=rec(title)
   # Import dedup may return an earlier same-hash fixture. Use a distinct synthetic docx.
   box=open_native();s=launch_copy(box,d);work=Path(s['workingPath']);native_cli_edit(cli,'docx',work);native_bytes=work.read_bytes()
   sel=p.get_by_label('Точный текстовый фрагмент');sel.locator('option').filter(has_text='ORIGINAL TEXT').first.wait_for(state='attached');sel.select_option(label=next(x for x in sel.locator('option').all_text_contents() if 'ORIGINAL TEXT' in x));p.get_by_label('Новый текст выбранного фрагмента').fill('Локальная версия из другого окна');get('Сохранить правку Office').click();get('Визуальная правка выбранного Office').wait_for()
   p.wait_for_function("""title=>new Promise(async ok=>{let f=document.querySelector('astrid-field');ok((await AstridField.all(f.db)).find(x=>x.title===title)?.versions?.length===2)})""",arg=title)
   local=rec(title);local_bytes=asset(local);assert local_bytes!=native_bytes
   box=open_native();approve('Проверить сохранённую рабочую копию',box);box.get_by_text('Редакция проверена. Просмотрите изменения и сохраните её отдельно.',exact=True).wait_for()
   get('Сохранить новую версию native Office',box).click();box.get_by_text('Конфликт версии: исходник изменён.',exact=False).wait_for();assert asset(rec(title))==local_bytes
   approve('Сохранить отдельную приватную native-копию',box);p.wait_for_function("""id=>new Promise(async ok=>{let f=document.querySelector('astrid-field');ok(!!(await AstridField.get(f.db,id)))})""",arg=s['sessionId'])
   copy=next(x for x in state() if x['id']==s['sessionId']);assert copy['private'] and asset(copy)==native_bytes and asset(rec(title))==local_bytes
   p.screenshot(path=str(out/'conflict-private-copy.png'))
   assert not errors and not external,(errors,external)
   br.close()
   print('PASS actual GenOffice CLI→ASTRID roundtrip DOCX/PPTX/XLSX, preserved text styles/table/charts/formula, exact original and candidate SHA, native GUI unavailable clearly, stale base blocked and private conflict copy; zero page errors or external UI requests',flush=True)
 finally:
  proc.stdin.close();proc.wait(timeout=20);server.shutdown()
