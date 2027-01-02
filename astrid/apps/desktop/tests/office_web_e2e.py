"""Actual ONLYOFFICE Community editor, signed source/callback and exact candidate.
Requires explicitly configured owner-local service at :8083; no test doubles.
Set ASTRID_OFFICE_WEB_ENABLE=1, ASTRID_OFFICE_WEB_JWT_FILE, Chromium executable.
Runs ordinary synthetic documents only, independent of user account or device.
"""
import base64,hashlib,http.server,io,json,os,tempfile,threading,time,urllib.parse,uuid
from pathlib import Path
from docx import Document
from pptx import Presentation
from pptx.util import Inches
from openpyxl import Workbook,load_workbook
from playwright.sync_api import sync_playwright
from core.adapters.storage import profile
from core.application.office_web import handle,catalog,ORIGIN
from core.application.office_handoff import package
PARENT='http://127.0.0.1:8767'
OUT=Path(os.environ.get('ASTRID_QA_OUT','/tmp/astrid-office-web-qa'));OUT.mkdir(parents=True,exist_ok=True)
def sha(b):return hashlib.sha256(b).hexdigest()
def new_id():return str(uuid.uuid4())
def fixtures(kind):
 b=io.BytesIO()
 if kind=='docx':
  x=Document();x.add_heading('ASTRID actual Office test',0);x.add_paragraph('ORIGINAL OFFICE FIXTURE')
 elif kind=='xlsx':x=Workbook();x.active['A1']='ORIGINAL OFFICE FIXTURE';x.active['B2']=7;x.active['B3']='=SUM(B2,3)'
 else:
  x=Presentation();slide=x.slides.add_slide(x.slide_layouts[6]);t=slide.shapes.add_textbox(Inches(1),Inches(1),Inches(7),Inches(2));t.text='ORIGINAL OFFICE FIXTURE'
 x.save(b);return b.getvalue()
def check(kind,data):
 if kind=='docx':return '\n'.join(p.text for p in Document(io.BytesIO(data)).paragraphs)
 if kind=='xlsx':return str([str(s.value) for row in load_workbook(io.BytesIO(data)).active.iter_rows(min_row=1,max_row=4,min_col=1,max_col=4) for s in row if s.value is not None])
 return '\n'.join(s.text for slide in Presentation(io.BytesIO(data)).slides for s in slide.shapes if s.has_text_frame)
class Parent(http.server.BaseHTTPRequestHandler):
 editor=None
 def log_message(self,*a):pass
 def do_GET(self):
  if self.path!='/':self.send_error(404);return
  data=f'''<!doctype html><meta charset="utf-8"><style>body{{margin:0}}header{{height:44px;background:#111;color:white;display:flex;align-items:center;font:18px sans-serif;padding-inline:16px}}iframe{{display:block;border:0;width:100%;height:calc(100vh - 44px)}}</style><header>ASTRID · Office &nbsp; <button id="finish">Finish and review</button></header><iframe id="embedded" sandbox="allow-scripts allow-same-origin allow-downloads" src="{self.editor['editorUrl']}"></iframe><script>window.state='loading';const f=document.querySelector('iframe'),origin={json.dumps(ORIGIN)},nonce={json.dumps(self.editor['nonce'])};addEventListener('message',e=>{{if(e.source===f.contentWindow&&e.origin===origin&&e.data?.type==='astrid.office.state'&&e.data.nonce===nonce)window.state=e.data.state}});document.querySelector('#finish').onclick=()=>f.contentWindow.postMessage({{type:'astrid.office.close',nonce}},origin);</script>'''.encode();self.send_response(200);self.send_header('Content-Type','text/html');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
def run():
 c=catalog();assert c['status']=='ready',c;serviceVersion=c['version'];print('ACTUAL SIGNED SERVICE',serviceVersion,flush=True)
 results=[];blocked=set();errors=[];allowed={'127.0.0.1:8767','127.0.0.1:8766','127.0.0.1:8083'}
 kinds=os.environ.get('ASTRID_QA_OFFICE_KINDS','docx').split(',')
 with tempfile.TemporaryDirectory() as temp,profile(Path(temp)) as db,sync_playwright() as pw:
  folder=Path(temp);server=http.server.ThreadingHTTPServer(('127.0.0.1',8767),Parent);threading.Thread(target=server.serve_forever,daemon=True).start();browser=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM_EXECUTABLE','/tmp/chromium'),args=['--no-sandbox','--disable-dev-shm-usage','--disable-gpu'])
  def rpc(action,**q):return handle(db,folder,dict(action=action,**q))
  try:
   for kind in kinds:
    source=fixtures(kind);docId=new_id();sid=new_id();r=rpc('begin',requestId=sid,docId=docId,title='ASTRID actual '+kind+'.'+kind,format=kind,baseDigest='a'*64,sha256=sha(source),size=len(source),confirm='prepare-office-working-copy')
    for i in range(r['parts']):rpc('put',sessionId=sid,part=i,data=base64.b64encode(source[i*r['chunkSize']:(i+1)*r['chunkSize']]).decode())
    r=rpc('seal',sessionId=sid);assert r['sourceSha256']==sha(source);r=rpc('open',sessionId=sid,requestId=new_id(),sourceSha256=sha(source),parentOrigin=PARENT,confirm='open-reviewed-local-office-copy',declaredNonprivate=True);Parent.editor=r['web']
    ctx=browser.new_context(viewport={'width':1366,'height':964});page=ctx.new_page();failures=[];messages=[]
    def route(route):
     u=urllib.parse.urlsplit(route.request.url)
     if u.scheme in ('http','https') and u.netloc not in allowed:blocked.add(u.netloc);return route.abort()
     route.continue_()
    ctx.route('**/*',route);page.on('pageerror',lambda e:errors.append(str(e)));page.on('response',lambda r:failures.append(str(r.status)+' '+urllib.parse.urlsplit(r.url).path) if r.status>=400 else None);page.on('console',lambda e:messages.append(e.text[:180]))
    try:
     page.goto(PARENT);page.wait_for_function("window.state==='ready'||window.state==='error'",timeout=120000);print(kind,'editor state',page.evaluate('window.state'),'failures',failures[-10:],'messages',messages[-5:],flush=True);page.screenshot(path=str(OUT/(kind+'-ready.png')));assert page.evaluate('window.state')=='ready'
     frame=next(f for f in page.frames if f.url.startswith('http://127.0.0.1:8083/') and '/main/index.html' in f.url);assert frame.locator('canvas').count()>0
     marker='ASTRID REAL EDIT 2027'
     if kind=='docx':page.mouse.click(690,454);page.keyboard.press('Control+End');page.keyboard.press('End');page.keyboard.press('Enter');page.keyboard.type(marker,delay=30)
     elif kind=='xlsx':page.mouse.click(100,300);page.keyboard.type(marker,delay=30);page.keyboard.press('Enter')
     else:page.mouse.dblclick(546,357);page.keyboard.press('End');page.keyboard.press('Enter');page.keyboard.type(marker,delay=30)
     page.keyboard.press('Control+s');page.wait_for_timeout(1500);page.screenshot(path=str(OUT/(kind+'-edited.png')));page.locator('#finish').click();page.wait_for_function("window.state==='closing'",timeout=15000)
     for _ in range(120):
      v=rpc('get',sessionId=sid)['web']
      if v['state']=='closed':break
      page.wait_for_timeout(500)
     assert v['state']=='closed',(v,failures[-10:],messages[-5:]);print(kind,'final callback',v['lastStatus'],flush=True)
     c=rpc('inspect',sessionId=sid,confirm='inspect-closed-web-office-copy');assert c['changed'],c;data=b''.join(base64.b64decode(rpc('candidate_get',sessionId=sid,sha256=c['sha256'],part=i)['data']) for i in range(c['parts']));assert sha(data)==c['sha256'];assert package(data,kind);body=check(kind,data);print(kind,'SAVED',len(data),sha(data),body,flush=True);assert marker in body,(kind,body);assert source!=data;(OUT/(kind+'-result.'+kind)).write_bytes(data);rpc('ack',sessionId=sid,sha256=c['sha256'],savedDocId=docId,confirm='record-local-office-version-committed');rpc('close',sessionId=sid,confirm='revoke-closed-office-web-session');results.append(dict(kind=kind,sourceSha256=sha(source),candidateSha256=sha(data),size=len(data),changed=True,actualFinalStatus=v['lastStatus'],failedHTTP=failures))
    finally:ctx.close()
  finally:browser.close();server.shutdown();server.server_close()
 print('RESULT',json.dumps({'actualOnlyOffice':serviceVersion,'formats':results,'blockedExternal':sorted(blocked),'pageErrors':errors}),flush=True);assert not errors;assert len(results)==len(kinds)
if __name__=='__main__':run()
