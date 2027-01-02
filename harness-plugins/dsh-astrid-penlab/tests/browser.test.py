"""Reproducible offline UI workflow using Playwright + Chromium.
Set PENLAB_CHROMIUM to a known Chromium executable. Browser print is intercepted
for verification; no document leaves the test context and no physical pen moves.
"""
import json
import os
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]
CHROMIUM=os.environ.get('PENLAB_CHROMIUM')
with tempfile.TemporaryDirectory(prefix='penlab-browser-qa-') as tmp,sync_playwright() as pw:
    temp=Path(tmp)
    browser=pw.chromium.launch(executable_path=CHROMIUM,headless=True,args=['--no-sandbox','--disable-dev-shm-usage','--disable-gpu'])
    page=browser.new_page(viewport={'width':1366,'height':920},accept_downloads=True)
    errors=[]
    page.on('pageerror',lambda error:errors.append(str(error)))
    page.on('dialog',lambda dialog:dialog.accept())
    page.add_init_script("""window.print=()=>parent.postMessage({qaPrint:document.querySelectorAll('svg').length},'*');
      window.addEventListener('message',e=>{if(e.data&&e.data.qaPrint)window.__qaPrint=e.data.qaPrint})""")
    page.goto((ROOT/'studio.html').as_uri())
    expect(page.locator('h1')).to_have_text('Лаборатория почерка')
    action=lambda id:page.locator('[data-do="'+id+'"]').first
    tab=lambda i:page.locator('[data-tab="'+str(i)+'"]').click()
    message=lambda text:expect(page.locator('.notice')).to_contain_text(text)
    def click(id):
        action(id).click()
    def choose(id,path):
        with page.expect_file_chooser() as info:click(id)
        info.value.set_files(path)
    def download(id):
        with page.expect_download() as info:click(id)
        dl=info.value
        p=temp/dl.suggested_filename
        dl.save_as(p)
        assert p.stat().st_size>0
        return p
    # Template and real print intent (intercepted; not sent to any printer).
    click('forms');expect(page.locator('h1')).to_have_text('Бланки и образцы')
    page.locator('#sheet').select_option('1')
    svg=download('formsvg')
    assert 'Лист 2 / 6' in svg.read_text()
    click('print')
    page.wait_for_function('window.__qaPrint === 1')
    click('printAll')
    page.wait_for_function('window.__qaPrint === 6')
    # File chooser and actual JPG extraction, including manual registration.
    tab(2)
    choose('scan',ROOT/'examples/demo-sheet.jpg')
    expect(page.locator('#sheetcan')).to_be_visible()
    click('process')
    assert page.locator('[data-cell]').count()>=3
    click('corners')
    cv=page.locator('#sheetcan')
    rect=cv.bounding_box()
    for x,y in [(12,12),(198,12),(198,285),(12,285)]:
        cv.click(position={'x':x/210*rect['width'],'y':y/297*rect['height']})
    click('process')
    assert page.locator('[data-cell]').count()>=3
    # Render the built-in synthetic sheet after testing the uploaded JPEG.
    click('demo')
    expect(page.locator('[data-cell]')).to_have_count(3)
    click('process')
    page.locator('#sheet').select_option('1')
    click('process');message('не совпадает')
    page.locator('#sheet').select_option('0')
    page.locator('#th').fill('140');page.locator('#th').dispatch_event('change')
    click('process');expect(page.locator('[data-cell]')).to_have_count(3)
    # Editor controls: actual canvas gesture and reversible edits.
    page.locator('[data-cell]').first.click()
    expect(page.locator('h1')).to_have_text('Редактор штрихов')
    click('play')
    click('reverse');click('undo')
    click('down');click('up')
    click('mark');click('mark');click('noports')
    click('join');click('undo')
    canvas=page.locator('#glyphcan')
    click('mode-draw')
    r=canvas.bounding_box()
    x,y=r['x']+r['width']*.45,r['y']+r['height']*.2
    page.mouse.move(x,y);page.mouse.down();page.mouse.move(x+18,y+12,steps=6);page.mouse.up()
    click('undo')
    click('delete');click('undo')
    for mode in ('select','start','end','entry','exit','split'):
        click('mode-'+mode);expect(action('mode-'+mode)).to_have_class('toolsel')
    page.locator('#advance').fill('700');page.locator('#advance').dispatch_event('change')
    click('commit');message('Сохранено')
    click('backscan')
    page.locator('[data-cell]').nth(1).click();click('commit');click('backscan')
    page.locator('[data-cell]').nth(2).click();click('commit')
    page.locator('[data-char]').first.click()
    page.locator('#testword').fill('аба');click('tryword')
    expect(page.locator('#word svg')).to_be_visible()
    profile=download('saveProfile')
    assert set(json.loads(profile.read_text())['chars'])=={'а','б','в'}
    simple=json.loads(download('legacy').read_text())
    assert set(simple['chars'])=={'а','б','в'}
    ductus=json.loads(download('ductus').read_text())
    assert ductus['version']==4 and len(ductus['glyphs'])>=3
    # Real profile import, local persistence across reload, and visual draft editing.
    choose('openProfile',profile)
    message('Открыт профиль')
    page.reload();expect(page.locator('#profile-count')).to_have_text('3')
    tab(4)
    draft={'format':'penlab.note/1','style':{'inkMm':.5,'joinWriting':False},
        'blocks':[{'type':'heading','text':'аба'},{'type':'paragraph','text':'баба','newPage':True}]}
    page.locator('#draft').fill(json.dumps(draft,ensure_ascii=False))
    expect(action('saveScene')).to_be_disabled()
    click('plan');expect(page.locator('#pn')).to_have_text('1 / 2')
    expect(action('saveScene')).to_be_enabled()
    click('next');expect(page.locator('#pn')).to_have_text('2 / 2')
    click('prev');expect(page.locator('#pn')).to_have_text('1 / 2')
    scene=json.loads(download('saveScene').read_text())
    svg=ET.parse(download('savesvg')).getroot()
    paths=scene['objects'][0]['paths']
    assert len(paths)>0 and all(p for p in paths)
    assert len(svg.findall('.//{http://www.w3.org/2000/svg}path'))==len(paths)
    assert any(g.get('stroke-width')=='0.5' for g in svg.findall('.//{http://www.w3.org/2000/svg}g'))
    note=download('savenote')
    assert len(json.loads(note.read_text())['blocks'])==2
    # Visual editing works without rewriting JSON manually.
    if not page.locator('.visual').evaluate('(el)=>el.open'):
        page.locator('.visual summary').click()
    page.locator('#vw').fill('148')
    page.locator('#vh').fill('210')
    page.locator('#vm').fill('12')
    page.locator('#vem').fill('5')
    page.locator('#vink').fill('0.4')
    page.locator('#vj').check()
    page.locator('#vt').fill('аба')
    click('applyVisual');message('пересчитано')
    saved=json.loads(download('savenote').read_text())
    assert saved['page']=={'widthMm':148,'heightMm':210,'marginMm':12}
    assert saved['style']['joinWriting'] is True
    click('richnote')
    expect(action('saveScene')).to_be_disabled()
    assert 'Нет глифов' in page.locator('#diag').inner_text()
    choose('loadnote',note)
    expect(action('saveScene')).to_be_enabled()
    # Explicit sparse synthetic stroke: test hit selection along an entire
    # segment, exact entry and exit, direction changes and splitting.
    fixture=temp/'manual.json'
    fixture.write_text(json.dumps({'chars':{'а':'a'},'alts':{'а':[]},'glyphs':{'a':{'w':400,'p':[[[0,0],[400,0]]], 'marks':[]}}}))
    tab(0);choose('openProfile',fixture);message('Открыт профиль')
    tab(3);page.locator('[data-char]').first.click()
    def glyph_click(x,y):
        # Same public coordinate convention: 1000/em, Y upward.
        scale=min(890/600,430/970)
        dx=(1000-600*scale)/2
        dy=(520-970*scale)/2+750*scale
        box=page.locator('#glyphcan').bounding_box()
        page.locator('#glyphcan').click(position={'x':(dx+x*scale)*box['width']/1000,'y':(dy-y*scale)*box['height']/520})
    click('mode-split');glyph_click(200,0);message('разделён')
    click('mode-entry');glyph_click(0,0);message('Вход буквы задан')
    click('mode-exit');glyph_click(400,0);message('Выход буквы задан')
    click('mode-start');glyph_click(200,0);message('Порядок обхода обновлён')
    click('undo')
    click('mode-end');glyph_click(0,0);message('Порядок обхода обновлён')
    click('undo');click('commit');message('Сохранено')
    edited=json.loads(download('saveProfile').read_text())['glyphs']['a']
    assert len(edited['p'])==2 and edited['entry']==0 and edited['exit']==1,edited
    # Mobile layout remains navigable and does not overflow horizontally.
    page.set_viewport_size({'width':390,'height':844})
    tab(0)
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
    tab(3);tab(4);tab(2);tab(1)
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
    assert not errors,errors
    browser.close()
    print('PASS: offline forms, intercepted print intents, JPG upload/manual markers, demo scan, editor operations, glyph/profile persistence, all JSON/SVG exports, note visual editing, missing-glyph guard, 390px mobile.')
