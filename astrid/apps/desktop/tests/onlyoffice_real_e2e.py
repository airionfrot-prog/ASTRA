"""Genuine locally installed ONLYOFFICE Docs on :8083, signed ASTRID bridge. No fixture server."""
import base64,functools,hashlib,io,json,os,subprocess,sys,tempfile,threading
from pathlib import Path
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright
here=Path(__file__).resolve().parents[1]
core=Path(os.environ.get('ASTRID_QA_CORE',here.parents[1]))
sys.path.insert(0,str(core))
from tests.test_office_handoff import fixtures,verify,native_cli_edit,hash_,mutate
out=Path(os.environ.get('ASTRID_QA_OUT','/tmp/ast-actual-office-ui'));out.mkdir(parents=True,exist_ok=True)
csp=json.loads((here/'src-tauri/tauri.conf.json').read_text())['app']['security']['csp']
class H(SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
 def end_headers(self):self.send_header('Content-Security-Policy',csp);return super().end_headers()
data=fixtures()
with tempfile.TemporaryDirectory() as tmp:
 tmp=Path(tmp);profile=tmp/'profile';profile.mkdir()
 env={**os.environ,'ASTRID_OFFICE_WEB_ENABLE':'1'}
 assert os.environ.get('ASTRID_OFFICE_WEB_JWT_FILE'),'Exact local service secret path required'
 env.pop('DISPLAY',None);env.pop('WAYLAND_DISPLAY',None)
 init="from pathlib import Path;import sys;from core.api.desktop import serve;serve(Path(sys.argv[1]))"
 proc=subprocess.Popen([os.getenv('ASTRID_QA_PYTHON',sys.executable),'-c',init,str(profile)],cwd=core,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,encoding='utf8',env=env)
 lock=threading.Lock()
 def call(request):
  with lock:
   proc.stdin.write(json.dumps(request,ensure_ascii=False)+'\n');proc.stdin.flush();s=proc.stdout.readline()
   if not s:raise RuntimeError('core died '+proc.stderr.read())
   return json.loads(s)
 server=ThreadingHTTPServer(('127.0.0.1',8767),functools.partial(H,directory=str(here/'dist')));threading.Thread(target=server.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as pw:
   br=pw.chromium.launch(executable_path=os.getenv('CHROMIUM_EXECUTABLE','/tmp/chromium'),args=['--no-sandbox','--disable-dev-shm-usage']);ctx=br.new_context(viewport={'width':1440,'height':1000},locale='ru-RU',accept_downloads=True);p=ctx.new_page();p.set_default_timeout(30000);errors=[];external=[];p.on('pageerror',lambda e:errors.append(str(e)))
   base='http://127.0.0.1:'+str(server.server_port)
   def route(r):
    if r.request.url.startswith(base+'/') or r.request.url.startswith(('http://127.0.0.1:8083/','http://127.0.0.1:8766/','data:','blob:')):r.continue_()
    else:external.append(r.request.url);r.abort()
   p.route('**/*',route);p.expose_binding('__astridInvoke',lambda source,cmd,args:call(args['request']) if source['frame']==p.main_frame else {'error':'not_parent'});p.add_init_script("if(window===window.top)window.__TAURI_INTERNALS__={invoke:(c,a)=>window.__astridInvoke(c,a)}")
   p.goto(base,wait_until='networkidle');p.get_by_role('button',name='Полевой журнал',exact=True).click();f=p.locator('astrid-field')
   def get(n,scope=None):return (scope if scope is not None else f).get_by_role('button',name=n,exact=True)
   def approve(n,scope=None):p.once('dialog',lambda a:a.accept());get(n,scope).click()
   def state():return p.evaluate("async()=>{let f=document.querySelector('astrid-field'),A=AstridField;return await A.all(f.db)}")
   def rec(title):return next(x for x in state() if x['title']==title)
   def asset(d,version=-1):return base64.b64decode(p.evaluate("""async hash=>{let f=document.querySelector('astrid-field'),A=AstridField,b=new Uint8Array(await (await A.getAsset(f.db,hash)).arrayBuffer());let s='';for(let i=0;i<b.length;i+=16000)s+=String.fromCharCode(...b.slice(i,i+16000));return btoa(s)}""",d['versions'][version]['hash']))
   get('Мастерская').click()
   assert call({'op':'office_web','action':'catalog'})['authVerified']
   for kind,raw in data.items():
    if os.getenv('ASTRID_QA_FORMAT') and kind!=os.environ['ASTRID_QA_FORMAT']:continue
    title='QA-Genuine-Office.'+kind
    get('Точная правка Office').click();p.get_by_label('Открыть пакет Office').set_input_files({'name':title,'mimeType':'application/octet-stream','buffer':raw});get('Визуальная правка выбранного Office').wait_for()
    d=rec(title);assert asset(d)==raw and d['private']
    box=f.locator('.web-office-panel').first
    box.get_by_text('Локальный редактор доступен · откройте выбранную версию.',exact=True).wait_for()
    tool={'docx':'Word','xlsx':'Excel','pptx':'PowerPoint'}[kind]
    approve('Открыть полный '+tool+' в ONLYOFFICE',box)
    box.get_by_text('ONLYOFFICE готов · работайте в настоящей ленте.',exact=False).wait_for(timeout=60000)
    get('Развернуть редактор',box).click()
    frame=next(x for x in p.frames if x.url.startswith('http://127.0.0.1:8083/') and '/main/' in x.url)
    print('OPEN',kind,frame.url.split('?')[0],'CANVAS',frame.locator('canvas').count(),flush=True)
    p.screenshot(path=str(out/('actual-'+kind+'.png')))
    assert not frame.locator('html').evaluate("()=>!!window.__TAURI_INTERNALS__")
    assert p.evaluate("""()=>{let e=document.querySelector('astrid-field').shadowRoot.querySelector('iframe[title^=ONLYOFFICE]');try{return !!e.contentWindow.document}catch{return false}}""")==False
    # Edit actual native editor via user toolbar/canvas/key events.
    if kind=='docx':
     b=box.locator('iframe').bounding_box();p.mouse.click(b['x']+b['width']*.52,b['y']+b['height']*.43)
     p.keyboard.press('Control+End');p.keyboard.press('End');p.keyboard.press('Enter');p.keyboard.type('Actual embedded Word 2027',delay=30);p.keyboard.press('Control+s')
    elif kind=='xlsx':
     b=box.locator('iframe').bounding_box();p.mouse.click(b['x']+97,b['y']+280);p.keyboard.type('731',delay=50);p.keyboard.press('Enter');p.keyboard.press('Control+s')
    else:
     # Select genuine on-slide text/shape from actual editor canvas; screenshot
     # and DOM show real presentation, not a local imitation.
     b=box.locator('iframe').bounding_box();p.mouse.click(b['x']+b['width']*.41,b['y']+b['height']*.30);p.mouse.dblclick(b['x']+b['width']*.41,b['y']+b['height']*.30);p.keyboard.press('End');p.keyboard.type(' Actual slide',delay=40);p.keyboard.press('Escape');p.keyboard.press('Control+s')
    # Observe genuine signed callback through backend state, not iframe claim.
    items=lambda:call({'op':'office_web','action':'list','docId':d['id']})['items']
    print('WAIT',kind,flush=True)
    p.wait_for_timeout(4500);print('SESSION',[(s.get('web',{}).get('lastStatus'),s.get('web',{}).get('state')) for s in items()],flush=True)
    p.screenshot(path=str(out/('actual-edited-'+kind+'.png')))
    approve('Сохранить и закрыть ONLYOFFICE',box)
    box.get_by_text('Редактор закрылся и локальная редакция проверена.',exact=False).wait_for(timeout=100000)
    ss=items()[0];assert ss['web']['final'] and ss['web']['lastStatus'] in (2,4)
    if not ss.get('candidate',{}).get('changed'):
     raise AssertionError('No real changed bytes for '+kind)
    approve('Сохранить новую версию ONLYOFFICE',box)
    box.get_by_text('Новая версия ONLYOFFICE сохранена; оригинал неизменён.',exact=True).wait_for()
    d=rec(title);assert len(d['versions'])==2 and asset(d,0)==raw and asset(d)!=raw
    changed=asset(d);(out/('actual-edited.'+kind)).write_bytes(changed);assert hash_(changed)==ss['candidate']['sha256']
    print('SAVED',kind,len(changed),hash_(changed),flush=True)
    if kind=='docx':
     from docx import Document
     x=Document(io.BytesIO(changed));assert any('Actual embedded Word 2027' in a.text for a in x.paragraphs) and x.tables
    elif kind=='xlsx':
     from openpyxl import load_workbook
     x=load_workbook(io.BytesIO(changed));print('CELLS',[[c.value for c in row] for row in x.active.rows],flush=True);assert any(c.value in (731,'731') for row in x.active.rows for c in row) and x.active['B3'].data_type=='f' and x.active._charts
    else:
     from pptx import Presentation
     x=Presentation(io.BytesIO(changed));texts=[sh.text for slide in x.slides for sh in slide.shapes if sh.has_text_frame];print('SLIDES',texts,flush=True);assert any('Actual slide' in a for a in texts) and any(sh.has_chart for slide in x.slides for sh in slide.shapes) and any(sh.has_table for slide in x.slides for sh in slide.shapes)
    get('Визуальная правка выбранного Office').click();get('К списку файлов Office').click()
   print('PASS genuine ONLYOFFICE three formats in actual ASTRID, signed callback exact bytes and CAS. Page errors',errors,'External requests',external,flush=True)
   assert not errors and not external
   br.close()
 finally:
  proc.stdin.close();proc.wait(timeout=20);server.shutdown()
