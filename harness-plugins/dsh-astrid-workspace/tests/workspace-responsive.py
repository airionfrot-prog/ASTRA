#!/usr/bin/env python3
"""Real installed DSH Workspace desktop/phone visual regression.
Uses the same disposable setup as workspace-browser.py; no model calls.
Set ASTRID_DSH_CLI, ASTRID_TEST_PYTHON, ASTRID_TEST_CHROMIUM as needed.
Set ASTRID_WORKSPACE_QA_ARTIFACTS to retain the 1440/390 PNG screenshots.
Optional ASTRID_WORKSPACE_QA_ROUTES selects comma-separated route names.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import importlib.util
import math
import os
import struct
import wave
from playwright.sync_api import sync_playwright

spec = importlib.util.spec_from_file_location('workspace_browser', Path(__file__).with_name('workspace-browser.py'))
regression = importlib.util.module_from_spec(spec)
spec.loader.exec_module(regression)


def screen(page, directory, name):
    page.wait_for_timeout(350)
    sizes = page.evaluate('''() => ({ viewport:innerWidth,
      document:document.documentElement.scrollWidth,
      workspace:document.querySelector('.wsLab')?.clientWidth,
      workspaceScroll:document.querySelector('.wsLab')?.scrollWidth })''')
    assert sizes['workspace'] and sizes['document'] <= sizes['viewport'] + 3, (name, sizes)
    assert sizes['workspaceScroll'] <= sizes['workspace'] + 3, (name, sizes)
    page.screenshot(path=directory / (name + '.png'))
    print('PASS', name, sizes, flush=True)


def route(browser, url, directory, label, name, edit=None):
    # Use a fresh desktop browser context per route. The real Harness can
    # switch its shell panel when transitioning back from a phone viewport.
    page, errors = regression.open_workspace(browser, url)
    page.emulate_media(reduced_motion='reduce')
    page.set_viewport_size({'width': 1440, 'height': 900})
    page.wait_for_timeout(900)
    if label:
        page.get_by_role('button', name=label, exact=True).click()
    if edit:
        edit(page)
    page.wait_for_timeout(1000)  # let local sync settle; no fake document content
    if name == 'audio' and not page.locator('.wsLab').count():
        # Harness initialization can reselect its native chat panel while an
        # audio attachment persists. Reopen the real saved audio record.
        page.get_by_role('button', name='Документы и файлы', exact=True).first.click()
        page.get_by_role('button', name='Продолжить: proof.wav', exact=True).click(timeout=15000)
        page.get_by_role('button', name='Воспроизвести', exact=True).wait_for(timeout=15000)
    screen(page, directory, name + '-1440')
    page.set_viewport_size({'width': 390, 'height': 844})
    screen(page, directory, name + '-390')
    assert not errors, (name, errors)
    page.close()


def docs(page):
    editor = page.frame_locator('.awWriterFrame').locator('[contenteditable=true]').first
    editor.wait_for(timeout=40000)
    editor.click()
    page.keyboard.insert_text('План повторения\n\n1. Повторить основные понятия.\n2. Разобрать термины и подготовить вопросы.')
    page.wait_for_timeout(1800)


def sheets(page):
    for cell, value in [('A1','Тема'), ('B1','2'), ('B2','3'), ('B3','=SUM(B1:B2)')]:
        page.get_by_role('textbox', name=cell, exact=True).fill(value)
    page.get_by_role('textbox', name='A1', exact=True).click()


def slides(page):
    page.get_by_role('button', name='Открыть базовый редактор').click(timeout=40000)
    page.get_by_role('textbox', name='Абзац 1').fill('План семинара')
    page.get_by_role('textbox', name='Абзац 2').fill('Основные понятия и вопросы')


def web_note(page):
    page.get_by_role('textbox', name='Адрес сайта').fill('https://example.org')
    page.get_by_placeholder('Заметки к сайту').fill('Локальные заметки к материалу.')


def make_audio(directory):
    original = directory / 'proof.wav'
    with wave.open(str(original), 'wb') as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(16000)
        file.writeframes(struct.pack('<' + 'h' * 32000, *[
            round(1400 * math.sin(2 * math.pi * 220 * i / 16000))
            for i in range(32000)]))
    def edit(page):
        page.locator('input[aria-label="Аудио без расшифровки"]').set_input_files(original)
        page.get_by_role('button', name='Воспроизвести', exact=True).wait_for(timeout=30000)
    return edit


if __name__ == '__main__':
    with TemporaryDirectory(prefix='astrid-workspace-responsive-') as name, sync_playwright() as pw:
        directory = Path(name)
        output = Path(os.environ.get('ASTRID_WORKSPACE_QA_ARTIFACTS', directory / 'artifacts'))
        output.mkdir(parents=True, exist_ok=True)
        env = regression.setup(directory)
        with regression.server(env) as url, regression.launch(pw) as browser:
            selected = set(filter(None, os.environ.get('ASTRID_WORKSPACE_QA_ROUTES', '').split(',')))
            for label, name, edit in [(None, 'workspace', None), ('Docs', 'docs', docs),
                                      ('Sheets', 'sheets', sheets), ('Slides', 'slides', slides),
                                      ('Веб-заметка', 'browser', web_note),
                                      ('Аудио', 'audio', make_audio(output))]:
                if not selected or name in selected:
                    route(browser, url, output, label, name, edit)
    print('PASS installed DSH Workspace 1440/390 responsive regression')
