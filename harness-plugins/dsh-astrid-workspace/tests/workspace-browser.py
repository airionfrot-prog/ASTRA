#!/usr/bin/env python3
"""Installed Harness/ASTRID browser regression (no real user data or model calls).

Requirements: Python 3 + Playwright, Node/npm, dsh 0.4.0-rc.2, project's Python
requirements.lock. Set ASTRID_DSH_CLI and ASTRID_TEST_PYTHON to executable paths.
ASTRID_TEST_CHROMIUM optionally selects an existing Chromium executable.
ASTRID_WORKSPACE_QA_ARTIFACTS optionally retains synthetic exports/screenshots.
Uses a new temporary DSH_HOME and ASTRID_DATA_DIR; never uses a personal profile.
"""
from contextlib import contextmanager
from pathlib import Path
from queue import Queue, Empty
from tempfile import TemporaryDirectory
from threading import Thread
from zipfile import ZipFile
import json
import math
import os
import re
import shutil
import signal
import sqlite3
import struct
import subprocess
import time
import wave

from playwright.sync_api import sync_playwright, expect

PACKAGE = Path(__file__).resolve().parents[1]
REPO = PACKAGE.parent.parent
DSH = os.environ.get('ASTRID_DSH_CLI', shutil.which('dsh') or 'dsh')
PYTHON = os.environ.get('ASTRID_TEST_PYTHON', shutil.which('python3') or 'python')
CHROMIUM = os.environ.get('ASTRID_TEST_CHROMIUM')
PROFILE = 'workspace-regression'


def call(args, env, cwd=None):
    return subprocess.check_output(args, cwd=cwd, env=env, text=True).strip()


def setup(directory):
    # Isolate all persistent profile and database files, not only localStorage.
    env = dict(os.environ, DSH_HOME=str(directory / 'dshhome'),
               ASTRID_DATA_DIR=str(directory / 'data'),
               ASTRID_ROOT=str(REPO / 'astrid'), ASTRID_PYTHON=PYTHON,
               NO_PROXY='localhost,127.0.0.1')
    for key in list(env):
        if key.endswith('_API_KEY') or key.endswith('_ACCESS_TOKEN'):
            env.pop(key)
    archives = directory / 'archives'
    archives.mkdir()
    names = ['dsh-astrid', 'dsh-astrid-memory', 'dsh-astrid-workspace']
    for name in names:
        filename = call(['npm', 'pack', '--silent', '--pack-destination', str(archives)],
                        env, PACKAGE.parent / name).splitlines()[-1].strip()
        call([DSH, 'plugin', '--profile', PROFILE, 'add', str(archives / filename)], env)
    profile = directory / 'dshhome' / 'profiles' / PROFILE
    pkg_path = profile / 'package.json'
    pkg = json.loads(pkg_path.read_text())
    pkg.setdefault('dsh', {}).setdefault('profile', {})['bundles'] = [
        '@deepseek-ai/dsh-base', '@deepseek-ai/dsh-web-app', *names]
    pkg_path.write_text(json.dumps(pkg, indent=2))
    (profile / 'cordis.patch.yml').write_text(
        '- id: ui-settings-general\n'
        '  name: "@deepseek-ai/dsh-client-ui-settings-general"\n'
        '  config:\n    welcomeNoticeVersion: 2026-09-28.1\n')
    return env


@contextmanager
def server(env):
    process = subprocess.Popen([DSH, '--profile', PROFILE, '--no-open',
                                '--host', '127.0.0.1', '--port', '0'],
                               env=env, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, text=True,
                               start_new_session=os.name != 'nt')
    lines = Queue()
    def drain():
        for line in process.stdout:
            lines.put(line)
    Thread(target=drain, daemon=True).start()
    try:
        deadline = time.monotonic() + 90
        while time.monotonic() < deadline:
            try:
                line = lines.get(timeout=1)
            except Empty:
                if process.poll() is not None:
                    break
                continue
            match = re.search(r'dsh web: (http://[^\s]+)', line)
            if match:
                yield match[1]
                return
        raise AssertionError('DSH web did not start')
    finally:
        if process.poll() is None:
            if os.name == 'nt':
                process.terminate()
            else:
                os.killpg(process.pid, signal.SIGTERM)
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()


def launch(pw):
    kwargs = {'args': ['--no-sandbox', '--disable-dev-shm-usage', '--no-proxy-server']}
    if CHROMIUM:
        kwargs['executable_path'] = CHROMIUM
    return pw.chromium.launch(**kwargs)


def open_workspace(browser, url):
    page = browser.new_page(viewport={'width': 1440, 'height': 1000},
                            color_scheme='dark', accept_downloads=True)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.goto(url, wait_until='domcontentloaded')
    page.locator('.astrid-sdk-rail').wait_for(timeout=30000)
    # The global Harness welcome modal may appear asynchronously after the rail.
    # Dismiss only its known acknowledgment controls, not arbitrary overlays.
    page.wait_for_timeout(1600)
    for _ in range(3):
        for name in ('Continue', 'Close', 'Продолжить', 'Закрыть'):
            candidate = page.get_by_role('button', name=name, exact=True).filter(visible=True)
            if candidate.count():
                try:
                    candidate.first.click(timeout=1000)
                    page.wait_for_timeout(500)
                except Exception:
                    pass
        page.wait_for_timeout(400)
    route = page.get_by_role('button', name='Документы и файлы', exact=True)
    if not route.count():
        page.get_by_role('button', name='Все разделы', exact=True).click()
    route.first.click()
    expect(page.locator('.wsLab')).to_be_visible(timeout=30000)
    return page, errors


def new(page, label):
    page.get_by_role('button', name='Рабочий стол', exact=True).click()
    page.get_by_role('button', name=label, exact=True).click()


def download(page, label, filepath):
    with page.expect_download(timeout=40000) as event:
        page.get_by_role('button', name=label, exact=True).filter(visible=True).last.click()
    event.value.save_as(filepath)


def office_archive(page, root, label, filename, entry, text):
    filepath = root / filename
    download(page, label, filepath)
    with ZipFile(filepath) as z:
        assert text in z.read(entry).decode('utf-8'), (filename, entry)
    print('PASS', filename, filepath.stat().st_size)


def exercise(pw, env, artifacts):
    original = artifacts / 'original-audio.wav'
    with wave.open(str(original), 'wb') as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(16000)
        f.writeframes(struct.pack('<' + 'h' * 16000, *[
            round(1400 * math.sin(2 * math.pi * 220 * i / 16000))
            for i in range(16000)]))
    with server(env) as url, launch(pw) as browser:
        page, errors = open_workspace(browser, url)
        page.get_by_role('button', name='Docs', exact=True).click()
        editor = page.frame_locator('.awWriterFrame').locator('[contenteditable=true]').first
        editor.wait_for(timeout=40000)
        editor.click()
        page.keyboard.insert_text('Проверка ASTRID — документ')
        page.wait_for_timeout(2400)
        office_archive(page, artifacts, '↓ DOCX', 'proof.docx',
                       'word/document.xml', 'Проверка ASTRID')
        page.screenshot(path=artifacts / 'docs.png')
        new(page, 'Sheets')
        for cell, value in [('A1', 'Тема'), ('B1', '2'), ('B2', '3'), ('B3', '=SUM(B1:B2)')]:
            page.get_by_role('textbox', name=cell, exact=True).fill(value)
        page.get_by_role('textbox', name='A1', exact=True).click()
        expect(page.get_by_role('textbox', name='B3', exact=True)).to_have_value('5')
        page.get_by_role('button', name='Файл', exact=True).click()
        office_archive(page, artifacts, '↓ XLSX', 'proof.xlsx',
                       'xl/worksheets/sheet1.xml', 'SUM(B1:B2)')
        page.get_by_role('button', name='Главная', exact=True).click()
        page.screenshot(path=artifacts / 'sheets.png')
        new(page, 'Slides')
        # Linux cannot run native GenOffice Slides; the explicitly labeled
        # base editor is a documented real fallback, not a simulated native success.
        fallback = page.get_by_role('button', name='Открыть базовый редактор')
        fallback.click(timeout=40000)
        page.get_by_role('textbox', name='Абзац 1', exact=True).fill('Проверка ASTRID')
        page.get_by_role('textbox', name='Абзац 2', exact=True).fill('Реальный экспорт презентации')
        page.get_by_role('textbox', name='Заметки докладчика').fill('Локальная заметка')
        page.get_by_role('button', name='Файл', exact=True).click()
        office_archive(page, artifacts, '↓ PPTX', 'proof.pptx',
                       'ppt/slides/slide1.xml', 'Проверка ASTRID')
        page.get_by_role('button', name='Главная', exact=True).click()
        page.screenshot(path=artifacts / 'slides.png')
        new(page, 'Веб-заметка')
        expect(page.get_by_role('textbox', name='Адрес сайта')).to_be_visible()
        expect(page.get_by_text('Встроенный браузер требует отдельного подключённого модуля', exact=False)).to_be_visible()
        # No external site is opened. Verify local Web note control instead.
        page.get_by_role('textbox', name='Адрес сайта').fill('https://example.org')
        page.get_by_placeholder('Заметки к сайту').fill('Локальная тестовая заметка')
        new(page, 'Аудио')
        page.locator('input[aria-label="Аудио без расшифровки"]').set_input_files(original)
        page.get_by_text('Оригинал сохранён без расшифровки.', exact=False).filter(visible=True).last.wait_for(timeout=30000)
        expect(page.get_by_role('button', name='Воспроизвести', exact=True)).to_be_enabled(timeout=30000)
        page.wait_for_timeout(3000)  # allow asynchronous local bridge sync
        assert not errors, errors
    # Complete process/context restart proves persistence is not only React state.
    with server(env) as url, launch(pw) as browser:
        page, errors = open_workspace(browser, url)
        page.get_by_role('button', name='Продолжить: original-audio.wav', exact=True).click(timeout=30000)
        play = page.get_by_role('button', name='Воспроизвести', exact=True)
        play.wait_for(timeout=20000)
        play.click()
        page.wait_for_timeout(300)
        assert page.locator('.wsLab audio').evaluate('(a)=>a.currentTime>0 && a.duration>0.9')
        download(page, 'Скачать звук', artifacts / 'audio-export.wav')
        assert (artifacts / 'audio-export.wav').read_bytes() == original.read_bytes()
        page.screenshot(path=artifacts / 'audio.png')
        assert not errors, errors
        print('PASS audio: inter-process persistence, real playback, byte-identical download')
    with sqlite3.connect(Path(env['ASTRID_DATA_DIR']) / 'calendar.sqlite') as db:
        rows = [json.loads(payload) for payload, in db.execute(
            "SELECT payload FROM astrid_objects WHERE stream='workspace'")]
        assert any('Проверка ASTRID — документ' in r.get('text', '') for r in rows)
        assert any('=SUM(B1:B2)' in r.get('text', '') for r in rows)
        assert any('Реальный экспорт презентации' in r.get('text', '') for r in rows)
        assert any(r.get('name') == original.name and r.get('mediaKey') for r in rows)
        assert any('Локальная тестовая заметка' in r.get('text', '') for r in rows)
    print('PASS actual SQLite Workspace records')


def main():
    with TemporaryDirectory(prefix='astrid-workspace-test-') as name, sync_playwright() as pw:
        directory = Path(name)
        artifacts = Path(os.environ.get('ASTRID_WORKSPACE_QA_ARTIFACTS', directory / 'artifacts'))
        artifacts.mkdir(parents=True, exist_ok=True)
        exercise(pw, setup(directory), artifacts)
    print('PASS installed DSH Workspace browser regression')


if __name__ == '__main__':
    main()
