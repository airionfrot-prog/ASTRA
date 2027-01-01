"""Optional real DSH Web smoke test; requires npm, dsh, Python playwright/Chromium.
Uses temporary profile and SQLite. No API credentials, model calls, or user's DSH_HOME."""
from pathlib import Path
import os,subprocess,tempfile,signal,re,select
from playwright.sync_api import sync_playwright
repo=Path(__file__).resolve().parents[2]
plugins=repo/'harness-plugins'
dsh=os.environ.get('ASTRID_DSH_BIN','dsh')
with tempfile.TemporaryDirectory(prefix='astrid-rail-qa-') as td:
 root=Path(td);archives=root/'packages';archives.mkdir(); env=dict(os.environ,DSH_HOME=str(root/'dsh'),ASTRID_ROOT=str(repo/'astrid'),ASTRID_DATA_DIR=str(root/'data'),NO_PROXY='localhost,127.0.0.1')
 names=['dsh-astrid','dsh-astrid-memory','dsh-astrid-overview','dsh-astrid-organizer','dsh-astrid-study','dsh-astrid-penlab']
 for name in names:subprocess.run(['npm','pack','--silent','--pack-destination',str(archives)],cwd=plugins/name,check=True,env=env)
 subprocess.run([dsh,'--profile','smoke','--from-default-profile','web','--dump-config'],stdout=subprocess.DEVNULL,check=True,env=env)
 subprocess.run([dsh,'plugin','--profile','smoke','add',*map(str,archives.glob('*.tgz'))],check=True,env=env)
 process=subprocess.Popen([dsh,'--profile','smoke','--patch',str(repo/'integration/database/astrid-mode.patch.yml'),'--no-open','--host','127.0.0.1','--port','0'],env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,start_new_session=True)
 try:
  url=None
  for _ in range(120):
   readable,_,_=select.select([process.stdout],[],[],1)
   if readable:
    match=re.search(r'dsh web: (http://[^\s]+)',process.stdout.readline())
    if match:url=match[1];break
   if process.poll() is not None:break
  assert url,'Harness web server did not start'
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=os.environ.get('ASTRID_CHROMIUM'),args=['--no-sandbox','--disable-dev-shm-usage','--no-proxy-server'])
   page=browser.new_page(viewport={'width':1440,'height':1000});errors=[];page.on('pageerror',lambda error:errors.append(str(error)))
   page.goto(url);page.wait_for_timeout(2500)
   for name in ('Continue','Close'):
    button=page.get_by_role('button',name=name,exact=True)
    if button.count():button.first.click();page.wait_for_timeout(1500)
   rail=page.locator('.astrid-sdk-rail');rail.wait_for(timeout=15000)
   a,b=rail.bounding_box(),page.locator('[data-sidebar-scrollport]').bounding_box()
   assert 49<=a['width']<=55 and b['x']>=a['x']+a['width']-1,(a,b)
   for label,key in [('Обзор','overview'),('Память','memory'),('Учёба','study'),('Почерк','penlab'),('Органайзер','organizer')]:
    rail.get_by_role('button',name=label,exact=True).click();page.locator('[data-astrid-page="'+key+'"]').wait_for()
   page.get_by_role('button',name='Календарь',exact=True).click();page.locator('.calx').wait_for()
   rail.get_by_role('button',name='Чаты',exact=True).click();page.locator('.calx').wait_for(state='detached');assert 'ASTRID' in page.title()
   rail.get_by_role('button',name='Свернуть чаты',exact=True).click();rail.wait_for(state='hidden');page.locator('[data-sidebar-toggle]').click();rail.wait_for()
   page.set_viewport_size({'width':650,'height':900});page.wait_for_timeout(800);assert page.locator('body').evaluate('e=>e.scrollWidth<=e.clientWidth+1')
   assert not errors,errors
   browser.close();print('PASS: real DSH SDK, ASTRID rail and chat column, five routes, collapse/expand, mobile drawer')
 finally:
  try:os.killpg(process.pid,signal.SIGTERM)
  except ProcessLookupError:pass
