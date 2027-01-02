"""Read-only interactive inventory of final ASTRID DSH routes and visible controls.
Tests a clean official DSH installation, never a personal profile. Does not call a model,
open external websites, uninstall plugins or start hardware. Specific CRUD/export tests are separate.
"""
from pathlib import Path
import argparse, json, os, re, signal, subprocess, sys, tempfile, time
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[2]
P=argparse.ArgumentParser(description=__doc__)
P.add_argument('--dsh',default='dsh');P.add_argument('--python',default=sys.executable);P.add_argument('--chromium',default=None);P.add_argument('--report',type=Path,required=True)
args=P.parse_args()
plugins=['dsh-astrid','dsh-astrid-memory','dsh-astrid-overview','dsh-astrid-organizer','dsh-astrid-study','dsh-astrid-workspace','dsh-astrid-penlab']
# Approximate DOM name inventory supplements role-based click assertions; not an accessibility conformance certificate.
JS="""() => {const roots=[document],els=[];for(let i=0;i<roots.length;i++){const root=roots[i];for(const e of root.querySelectorAll('*'))if(e.shadowRoot)roots.push(e.shadowRoot);els.push(...root.querySelectorAll('button,[role=button],input[type=button],input[type=submit],a[href]'))}return els.filter(e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>0&&r.height>0&&s.visibility!=='hidden'&&s.display!=='none'&&!e.closest('[inert],[aria-hidden=true]')}).map(e=>{
 const label=e.getAttribute('aria-label')||((e.getAttribute('aria-labelledby')||'').split(/\\s+/).map(id=>document.getElementById(id)?.textContent||'').join(' ')).trim()||e.innerText?.trim()||e.value||e.getAttribute('title')||[...e.querySelectorAll('img[alt],svg title')].map(x=>x.getAttribute('alt')||x.textContent).join(' ').trim()||'';
 return {name:label.trim().replace(/\\s+/g,' ').slice(0,120),disabled:!!(e.disabled||e.getAttribute('aria-disabled')==='true'),tag:e.tagName.toLowerCase(),class:String(e.className?.baseVal??e.className).slice(0,100),owner:e.closest('.astrid-sdk-rail,.wsLab,.studyOS,.penlab,.astrid-calendar,.astrid-memory,.astrid-overview')?.className||'',title:e.getAttribute('title')||''};
})}"""
with tempfile.TemporaryDirectory(prefix='astrid-frid-route-audit-') as name:
 tmp=Path(name);packs=tmp/'packs';packs.mkdir();env={**os.environ,'DSH_HOME':str(tmp/'dsh'),'ASTRID_ROOT':str(ROOT/'astrid'),'ASTRID_PYTHON':args.python,'ASTRID_DATA_DIR':str(tmp/'data'),'NO_PROXY':'127.0.0.1,localhost'}
 for plugin in plugins:subprocess.run(['npm','pack','--ignore-scripts','--silent','--pack-destination',str(packs)],cwd=ROOT/'harness-plugins'/plugin,env=env,stdout=subprocess.DEVNULL,check=True)
 subprocess.run([args.dsh,'--profile','route-proof','--from-default-profile','web','--dump-config'],env=env,stdout=subprocess.DEVNULL,check=True)
 subprocess.run([args.dsh,'plugin','--profile','route-proof','add',*map(str,sorted(packs.glob('*.tgz')))],env=env,stdout=subprocess.DEVNULL,check=True)
 log=tmp/'server.log'
 with log.open('wb') as stream:server=subprocess.Popen([args.dsh,'--profile','route-proof','--no-open','--host','127.0.0.1','--port','0'],env=env,stdout=stream,stderr=subprocess.STDOUT,start_new_session=True)
 records={};errors=[];console=[]
 try:
  url=None
  for _ in range(120):
   m=re.search(r'dsh web: (http://[^\s]+)',log.read_text(errors='replace'))
   if m:url=m[1];break
   if server.poll() is not None:break
   time.sleep(.2)
  assert url,log.read_text(errors='replace')[-1000:]
  with sync_playwright() as pw:
   b=pw.chromium.launch(executable_path=args.chromium,args=['--no-sandbox','--disable-dev-shm-usage','--no-proxy-server'])
   page=b.new_page(viewport={'width':1440,'height':900},locale='ru-RU',timezone_id='Europe/Moscow',color_scheme='dark',reduced_motion='reduce')
   page.on('pageerror',lambda e: errors.append(str(e)));page.on('console',lambda m: console.append(m.text[:250]) if m.type=='error' else None)
   page.goto(url,wait_until='domcontentloaded');page.wait_for_timeout(1600)
   for _ in range(3):
    for pat in [re.compile('^(Продолжить|Continue)$'),re.compile('^(Закрыть|Close)$')]:
     for button in reversed(page.get_by_role('button',name=pat).all()):
      if button.is_visible():
       try:button.click(timeout=1000)
       except Exception:pass
       break
    page.wait_for_timeout(300)
   page.wait_for_function("document.documentElement.dataset.astridStorage==='synced'",timeout=15000)
   rail=page.locator('.astrid-sdk-rail');rail.wait_for()
   names=rail.locator('button[aria-label]').evaluate_all('(xs)=>xs.map(x=>x.getAttribute("aria-label"))')
   print('RAIL',names,flush=True)
   def snapshot(name):
    page.wait_for_timeout(400);data=[];frames=0
    for i,frame in enumerate(page.frames):
     try:items=frame.evaluate(JS)
     except Exception:continue
     for item in items:item['frame']=i
     if items:frames+=1;data.extend(items)
    records[name]={'total':len(data),'disabled':sum(x['disabled'] for x in data),'unnamed':[x for x in data if not x['name']],'controls':data,'frames_with_controls':frames,'scroll_width':page.evaluate('document.documentElement.scrollWidth'),'viewport':page.viewport_size['width']}
    print(name,len(data),'controls, unnamed',len(records[name]['unnamed']),'disabled',records[name]['disabled'],flush=True)
   def click_rail(name):
    page.locator('.astrid-sdk-rail button[aria-label="'+name+'"]').click(timeout=5000)
    markers={'Чаты':'[data-composer-card]','Новый чат':'[data-composer-card]','Обзор':'.astrid-overview','Календарь':'.calx','Учёба':'.studyOS','Заметки и память':'.mos','Документы и файлы':'.wsLab','Почерк':'.pen'}
    if name in markers:page.locator(markers[name]).first.wait_for(state='visible',timeout=12000)
    if name=='Автоматизация':page.get_by_role('button',name='Новая задача автоматизации',exact=True).wait_for(state='visible',timeout=12000)
    if name=='Плагины':page.get_by_role('button',name='Добавить плагин',exact=True).wait_for(state='visible',timeout=12000)
    page.wait_for_timeout(350)
   snapshot('Главная')
   # Explicit route open/close only. No plugin install/remove, API key entry, external URL or hardware actions.
   excluded={'Свернуть чаты','Новый чат','Настройки','Все разделы'}
   for name in names:
    if name in excluded or any(n in name.lower() for n in ('свернуть','новый','аккаунт','тем')):continue
    button=page.locator('.astrid-sdk-rail button[aria-label="'+name+'"]')
    if not button.is_enabled():records[name]={'disabled_route':True};continue
    try:
     click_rail(name);snapshot(name)
     if name=='Автоматизация':
      create=page.get_by_role('button',name='Новая задача автоматизации',exact=True)
      if create.count() and create.is_visible() and create.is_enabled():
       create.click();snapshot('Автоматизация: новый без сохранения')
       # Opening the form is not publishing or scheduling a job. Leave it before further navigation.
       for c in reversed(page.get_by_role('button',name=re.compile('^(Отмена|Закрыть|Cancel|Close)$')).all()):
        if c.is_visible():c.click();break
       page.keyboard.press('Escape')
    except Exception as e:records[name]={'error':str(e)[:250]};break
   # Settings and launcher are native overlays. Open and dismiss with their intended actions.
   for name in ('Все разделы','Настройки'):
    if name not in names:continue
    click_rail(name);snapshot(name)
    if name=='Все разделы':
     d=page.get_by_role('dialog',name='Все разделы');assert d.is_visible();d.get_by_role('button',name='Закрыть',exact=True).click();assert not d.is_visible()
    else:
     candidates=page.get_by_role('button',name=re.compile('^(Закрыть|Close)$')).all()
     for c in reversed(candidates):
      if c.is_visible():c.click();break
   # Navigate back to actual chat using explicit rail, no fabricated history.
   if 'Новый чат' in names:click_rail('Новый чат');snapshot('Чат после навигации')
   assert page.locator('[data-composer-card]').count()>0
   page.reload(wait_until='domcontentloaded');page.wait_for_timeout(1500)
   # Upstream first-use recommendation dialog is not an authentication bypass;
   # its actual Close button dismisses the optional prompt in this isolated no-key profile.
   for close in reversed(page.get_by_role('button',name=re.compile('^(Закрыть|Close)$')).all()):
    if close.is_visible():close.click();break
   snapshot('Чат после reload')
   page.set_viewport_size({'width':390,'height':844});page.wait_for_timeout(600);snapshot('Чат 390px')
   # Use the actual named native mobile sidebar button, not a synthetic event.
   mobile=page.locator('.astrid-sdk-rail')
   if not mobile.count() or not mobile.first.is_visible():
    toggle=page.get_by_role('button',name=re.compile('^(Открыть боковую панель|Open sidebar)$'))
    if toggle.count() and toggle.first.is_visible():toggle.first.click();page.wait_for_timeout(650)
   snapshot('Навигация 390px')
   assert page.locator('.astrid-sdk-rail').first.is_visible(),'Mobile navigation rail did not open'
   assert records['Навигация 390px']['scroll_width']<=390,'Mobile sidebar produces horizontal overflow'
   b.close()
 finally:
  if server.poll() is None:os.killpg(server.pid,signal.SIGTERM);server.wait(timeout=12)
  args.report.write_text(json.dumps({'routes':records,'javascript_errors':errors,'console_errors':console},ensure_ascii=False,indent=2),encoding='utf-8')
  print('JS errors:',errors,'console errors:',console,flush=True)
 assert not errors,errors
 assert not any('error' in r for r in records.values()),records
