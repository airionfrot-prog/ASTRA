import base64
import hashlib
import json
import re
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path

from core.adapters.storage import profile
from core.api.desktop import dispatch
from core.application.calendar import apply, snapshot
from core.application.imports import Problem
from core.application.materials import manage, metadata, read, search
from core.application.notes import canonical_doc, doc_text, html_to_note, normalize_wrapper

ROOT = Path(__file__).resolve().parents[1]


def b64(data):
    return base64.b64encode(data).decode('ascii')


def inline(text, marks=None):
    node = {'type': 'text', 'text': text}
    if marks:
        node['marks'] = marks
    return [node]


def sample_wrapper(title='Учебный конспект'):
    return {
        'schema_version': 1,
        'theme_id': 'astrid-paper-v1',
        'title': title,
        'doc': {'type': 'doc', 'content': [
            {'type': 'heading', 'attrs': {'blockId': 'b-01', 'level': 2},
             'content': inline('Строение и сравнение')},
            {'type': 'paragraph', 'attrs': {'blockId': 'b-02'},
             'content': inline('Сравнить три препарата. dens → dentium. ') +
                        inline('Термин выделен', [{'type': 'bold'}]) +
                        inline(' и <script>alert(1)</script> в тексте.')},
            {'type': 'definition', 'attrs': {'blockId': 'b-03', 'term': 'dens, dentis m'},
             'content': [{'type': 'paragraph', 'content': inline('зуб · tooth')}]},
            {'type': 'formula', 'attrs': {'blockId': 'b-04',
                                          'expression': r'\frac{a^2}{\sqrt{b}} = \alpha \cdot \text{Зуб}',
                                          'note': 'Демонстрационная формула'}},
            {'type': 'figure', 'attrs': {'blockId': 'b-05', 'variant': 'scheme',
                                         'caption': 'Демонстрационная геометрия'}},
            {'type': 'reference', 'attrs': {'blockId': 'b-06', 'target': 'b-01',
                                            'label': 'К разделу о строении'}},
            {'type': 'callout', 'attrs': {'blockId': 'b-07', 'tone': 'review',
                                          'label': 'Требует проверки'},
             'content': [{'type': 'paragraph', 'content': inline('Пример из источника.')}]},
            {'type': 'bulletList', 'attrs': {'blockId': 'b-08'}, 'content': [
                {'type': 'listItem', 'content': [{'type': 'paragraph', 'content': inline('Первый пункт')}]},
                {'type': 'listItem', 'content': [{'type': 'paragraph', 'content': inline('Второй пункт')}]},
            ]},
            {'type': 'codeBlock', 'attrs': {'blockId': 'b-09', 'language': 'text'},
             'content': [{'type': 'text', 'text': 'dens, dentis'}]},
            {'type': 'blockquote', 'attrs': {'blockId': 'b-10'}, 'content': [
                {'type': 'paragraph', 'content': inline('Учебная выдержка.')}]},
        ]},
        'evidence': [{'block_id': 'b-02', 'fragment_ids': [], 'status': 'needs_review'}],
        'locked_blocks': ['b-01'],
    }


HTML_IMPORT = """<!doctype html>
<html lang="ru"><head><title>Импорт: формула</title>
<style>.x{color:red}</style><script>parent.postMessage('x','*')</script></head>
<body onload="evil()">
<h1 id="top">Импортированный раздел</h1>
<p onclick="steal()">Текст <b>жирный</b>, <i>курсив</i> и <a href="https://example.org/a">внешняя ссылка</a>.</p>
<img src="https://example.org/picture.png" alt="Внешняя картинка">
<widget data-secret="1">Неизвестный блок с текстом</widget>
<ul><li>Первый пункт</li><li>Второй пункт</li></ul>
<table><tr><th>Признак</th><th>Значение</th></tr><tr><td>A</td><td>1</td></tr></table>
<iframe src="https://example.org/frame">Рамка</iframe>
<p><svg><script>alert('svg')</script><text>Вектор</text></svg></p>
</body></html>
"""


class MaterialFixture(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        tmp = self.stack.enter_context(tempfile.TemporaryDirectory(prefix='Проверка заметок '))
        self.folder = Path(tmp)
        self.db = self.stack.enter_context(profile(self.folder))
        apply(self.db, snapshot(ROOT / 'tests/fixtures/first.csv'))
        self.lesson = self.db.execute(
            "SELECT id FROM occurrences WHERE external_key='stable-07'").fetchone()[0]

    def manage(self, **request):
        return manage(self.db, self.folder, {'lesson': self.lesson, **request})

    def attach(self, name, data):
        return self.manage(action='attach', name=name, data=b64(data))

    def preview(self, name, data):
        return self.manage(action='html_preview', name=name, data=b64(data))

    def import_html(self, name, data, base=''):
        return self.manage(action='html_import', name=name, data=b64(data), base=base)

    def save_doc(self, wrapper, base='', source=''):
        return self.manage(action='save_doc', base=base, source=source,
                           doc=json.dumps(wrapper, ensure_ascii=False))

    def export(self, item):
        result = self.manage(action='export_text', item=item)
        return Path(result['path']).read_text(encoding='utf8')


class Versions(MaterialFixture):
    def test_t05_identical_bytes_are_shared_and_versions_are_immutable(self):
        first = 'Сравнить три препарата.\n'.encode('utf8')
        second = 'Изменённая редакция исходника.\n'.encode('utf8')
        created = self.attach('a.txt', first)
        again = self.attach('a.txt', first)
        self.assertTrue(again['duplicate'])
        self.assertEqual(created['item'], again['item'])
        other_name = self.attach('b.txt', first)
        self.assertFalse(other_name.get('duplicate', False))
        self.assertEqual(self.db.execute(
            "SELECT count(*) FROM lesson_texts WHERE occurrence_id=? AND kind='source'", (self.lesson,)
        ).fetchone()[0], 2)
        digest = hashlib.sha256(first).hexdigest()
        self.assertEqual(self.db.execute(
            "SELECT count(*) FROM text_blobs WHERE space_id='demo' AND sha256=?", (digest,)
        ).fetchone()[0], 1)
        rows = self.db.execute(
            "SELECT id FROM lesson_texts WHERE occurrence_id=? AND kind='source' AND name='a.txt'",
            (self.lesson,)).fetchall()
        old_id = rows[0][0]
        changed = self.attach('a.txt', second)
        self.assertFalse(changed.get('duplicate', False))
        a_items = [i for i in metadata(self.db, self.lesson) if i['name'] == 'a.txt']
        self.assertEqual(sorted(i['revision'] for i in a_items), [1, 2])
        self.assertEqual(read(self.db, self.lesson, old_id)['text'], first.decode('utf8'))
        newest = [i for i in a_items if i['revision'] == 2][0]
        self.assertEqual(read(self.db, self.lesson, newest['id'])['text'], second.decode('utf8'))
        self.assertEqual(hashlib.sha256(first).hexdigest(), digest)
        self.assertEqual(self.db.execute(
            "SELECT count(*) FROM text_blobs WHERE space_id='demo'").fetchone()[0], 2)

    def test_attach_rejects_other_types_and_traversal(self):
        for name in ('a.html', '../a.txt', 'a.exe'):
            with self.assertRaises(Problem):
                self.attach(name, b'text\n')


class RichNotes(MaterialFixture):
    def test_t06_offline_export_has_formula_figure_links_and_print_styles(self):
        wrapper = sample_wrapper()
        saved = self.save_doc(wrapper)
        self.assertFalse(saved.get('duplicate', False))
        item = saved['item']
        content = self.manage(action='read_text', item=item)
        self.assertEqual(content['format'], 'rich')
        self.assertEqual(content['title'], 'Учебный конспект')
        self.assertIn('<h2 id="b-01"', content['html'])
        self.assertIn('<math xmlns="http://www.w3.org/1998/Math/MathML"', content['html'])
        self.assertIn('<svg viewBox=', content['html'])
        self.assertIn('href="#b-01"', content['html'])
        self.assertIn('<strong>Термин выделен</strong>', content['html'])
        self.assertIn('&lt;script&gt;alert(1)&lt;/script&gt;', content['html'])
        self.assertEqual(len(re.findall(r'<h2 id="b-01"', content['html'])), 1)
        page = self.export(item)
        self.assertTrue(page.startswith('<!doctype html>'))
        self.assertIn("default-src 'none'", page)
        self.assertIn('style-src \'unsafe-inline\'', page)
        self.assertNotIn('<script', page.lower())
        self.assertIn('@media print', page)
        self.assertIn('@page{size:A4', page)
        self.assertIn('data:font/woff2;base64,', page)
        self.assertIn('Учебный конспект', page)
        self.assertIn('Сравнить три препарата', page)
        self.assertIn('<math xmlns="http://www.w3.org/1998/Math/MathML"', page)
        self.assertIn('<svg viewBox=', page)
        self.assertIn('href="#b-01"', page)
        self.assertIn('id="b-01"', page)
        for match in re.findall(r'href="#([^"]+)"', page):
            self.assertIn(f'id="{match}"', page)
        self.assertNotRegex(page, r'(?:src|href)="https?://')
        self.assertNotIn('@import', page)
        self.assertNotIn('url(http', page)
        self.assertNotIn('<script>alert(1)</script>', page)
        self.assertEqual(page.count('Требует проверки'), 1)
        self.assertTrue(any(h['item'] == item for h in search(self.db, 'dentium')['hits']))
        self.assertIn('Демонстрационная', page)

    def test_duplicate_and_stale_base(self):
        wrapper = sample_wrapper()
        first = self.save_doc(wrapper)
        same = self.save_doc(wrapper, base=first['item'])
        self.assertTrue(same['duplicate'])
        self.assertEqual(first['item'], same['item'])
        changed = sample_wrapper('Другое название')
        with self.assertRaises(Problem):
            self.save_doc(changed, base='')
        saved = self.save_doc(changed, base=first['item'])
        self.assertFalse(saved.get('duplicate', False))
        revisions = [i for i in metadata(self.db, self.lesson) if i['kind'] == 'note']
        self.assertEqual(sorted(i['revision'] for i in revisions), [1, 2])
        old = [i for i in revisions if i['revision'] == 1][0]
        self.assertEqual(read(self.db, self.lesson, old['id'])['title'], 'Учебный конспект')

    def test_invalid_documents_are_rejected(self):
        wrapper = sample_wrapper()
        wrapper['doc']['content'][1]['content'] = inline('Текст')
        wrapper['doc']['content'][5]['attrs']['target'] = 'b-99'
        with self.assertRaises(Problem):
            self.save_doc(wrapper)
        wrapper = sample_wrapper()
        wrapper['doc']['content'][3]['attrs']['expression'] = r'\unknown{1}'
        with self.assertRaises(Problem):
            self.save_doc(wrapper)
        wrapper = sample_wrapper()
        wrapper['doc']['content'][0]['type'] = 'video'
        with self.assertRaises(Problem):
            self.save_doc(wrapper)
        wrapper = sample_wrapper()
        wrapper['doc']['content'][0]['attrs']['blockId'] = 'b-02'
        with self.assertRaises(Problem):
            self.save_doc(wrapper)
        wrapper = sample_wrapper()
        wrapper['locked_blocks'] = ['b-99']
        with self.assertRaises(Problem):
            self.save_doc(wrapper)

    def test_formula_text_is_escaped_and_locked_blocks_are_kept(self):
        wrapper = sample_wrapper()
        wrapper['doc']['content'][3]['attrs']['expression'] = r'\text{<b>&} + \frac{1}{2}'
        saved = self.save_doc(wrapper)
        content = self.manage(action='read_text', item=saved['item'])
        self.assertIn('&lt;b&gt;&amp;', content['html'])
        self.assertNotIn('<b>&', content['html'])
        self.assertEqual(json.loads(content['doc'])['locked_blocks'], ['b-01'])
        with self.assertRaises(Problem):
            self.save_doc(wrapper, source=saved['item'])

    def test_dispatch_exact_contract(self):
        wrapper = normalize_wrapper(sample_wrapper())
        preview = dispatch(self.db, self.folder, {
            'action': 'html_preview', 'lesson': self.lesson, 'name': 'x.html',
            'data': b64(b'<p>Hello</p>')})
        self.assertIn('report', preview)
        result = dispatch(self.db, self.folder, {
            'action': 'save_doc', 'lesson': self.lesson, 'base': '', 'source': '',
            'doc': canonical_doc(wrapper).decode('utf8')})
        self.assertIn('items', result)
        with self.assertRaises(ValueError):
            dispatch(self.db, self.folder, {
                'action': 'save_doc', 'lesson': self.lesson, 'base': '', 'source': '',
                'doc': '{}', 'extra': '1'})

    def test_empty_query_lists_recent_materials(self):
        saved = self.save_doc(sample_wrapper())
        self.attach('заметка.txt', 'Текст для списка материалов.\n'.encode('utf8'))
        hits = search(self.db, '')['hits']
        self.assertTrue(any(hit['item'] == saved['item'] for hit in hits))
        self.assertLessEqual(len(hits), 50)
        with self.assertRaises(Problem):
            search(self.db, 'x' * 201)

    def test_rich_editor_marks_tables_images_and_alignment(self):
        wrapper = {
            'schema_version': 1, 'theme_id': 'astrid-paper-v1', 'title': 'Редактор в стиле Word',
            'doc': {'type': 'doc', 'content': [
                {'type': 'heading', 'attrs': {'blockId': 'b-01', 'level': 1, 'textAlign': 'center'},
                 'content': inline('Заголовок по центру')},
                {'type': 'paragraph', 'attrs': {'blockId': 'b-02', 'textAlign': 'justify'},
                 'content': inline('Оформленный текст', [{'type': 'bold'}, {'type': 'italic'},
                                                         {'type': 'underline'}, {'type': 'strike'}]) +
                            inline(' и внешняя ссылка', [{'type': 'link', 'attrs': {'href': 'https://example.org/a'}}])},
                {'type': 'paragraph', 'attrs': {'blockId': 'b-03'}, 'content': [
                    {'type': 'text', 'text': 'К разделу', 'marks': [{'type': 'underline'},
                                                                     {'type': 'link', 'attrs': {'href': '#b-01'}}]}]},
                {'type': 'orderedList', 'attrs': {'blockId': 'b-04'}, 'content': [
                    {'type': 'listItem', 'content': [
                        {'type': 'paragraph', 'content': inline('Первый пункт')},
                        {'type': 'bulletList', 'content': [
                            {'type': 'listItem', 'content': [{'type': 'paragraph', 'content': inline('Вложенный пункт')}]}]},
                    ]}]},
                {'type': 'blockquote', 'attrs': {'blockId': 'b-05'}, 'content': [
                    {'type': 'paragraph', 'content': inline('Цитата')},
                    {'type': 'bulletList', 'content': [
                        {'type': 'listItem', 'content': [{'type': 'paragraph', 'content': inline('Пункт в цитате')}]}]},
                ]},
                {'type': 'table', 'attrs': {'blockId': 'b-06'}, 'content': [
                    {'type': 'tableRow', 'content': [
                        {'type': 'tableHeader', 'attrs': {'colspan': 1, 'rowspan': 1},
                         'content': [{'type': 'paragraph', 'content': inline('Заголовок таблицы')}]},
                        {'type': 'tableCell', 'attrs': {'colspan': 1, 'rowspan': 1},
                         'content': [{'type': 'paragraph', 'content': inline('Ячейка')}]},
                    ]},
                    {'type': 'tableRow', 'content': [
                        {'type': 'tableCell', 'attrs': {'colspan': 2, 'rowspan': 1},
                         'content': [{'type': 'paragraph', 'content': inline('Объединённая ячейка')}]},
                    ]},
                ]},
                {'type': 'image', 'attrs': {'blockId': 'b-07', 'src': 'data:image/png;base64,iVBORw0KGgo=',
                                            'alt': 'Демонстрационная картинка', 'title': 'Подпись картинки'}},
                {'type': 'horizontalRule', 'attrs': {'blockId': 'b-08'}},
            ]},
            'evidence': [], 'locked_blocks': [],
        }
        saved = self.save_doc(wrapper)
        content = self.manage(action='read_text', item=saved['item'])
        html = content['html']
        self.assertIn('class="align-center"', html)
        self.assertIn('class="align-justify"', html)
        self.assertIn('<s><u><strong><em>Оформленный текст</em></strong></u></s>', html)
        self.assertIn('<s>', html)
        self.assertIn('href="https://example.org/a" rel="noopener noreferrer"', html)
        self.assertIn('<a href="#b-01"><u>К разделу</u></a>', html)
        self.assertIn('<ul>', html)
        self.assertIn('<ol id="b-04"', html)
        self.assertIn('<table id="b-06" class="rich-table">', html)
        self.assertIn('<th>', html)
        self.assertIn('colspan="2"', html)
        self.assertIn('<img src="data:image/png;base64,iVBORw0KGgo="', html)
        self.assertIn('<hr id="b-08">', html)
        page = self.export(saved['item'])
        self.assertIn('.rich-table', page)
        self.assertIn('.align-center{text-align:center}', page)
        self.assertIn('rel="noopener noreferrer"', page)
        self.assertIn('Объединённая ячейка', doc_text(normalize_wrapper(wrapper)))
        bad = sample_wrapper()
        bad['doc']['content'][1]['content'] = [
            {'type': 'text', 'text': 'js', 'marks': [{'type': 'link', 'attrs': {'href': 'javascript:alert(1)'}}]}]
        with self.assertRaises(Problem):
            self.save_doc(bad)
        bad = sample_wrapper()
        bad['doc']['content'].append({'type': 'image', 'attrs': {'blockId': 'b-99',
                                      'src': 'https://example.org/x.png', 'alt': '', 'title': ''}})
        with self.assertRaises(Problem):
            self.save_doc(bad)


class HtmlImport(MaterialFixture):
    def test_t07_script_external_image_and_unknown_block(self):
        raw = HTML_IMPORT.encode('utf8')
        before = self.db.execute("SELECT count(*) FROM lesson_texts").fetchone()[0]
        preview = self.preview('import.html', raw)
        report = preview['report']
        self.assertGreaterEqual(report['removedScripts'], 1)
        self.assertEqual(report['removedStyles'], 1)
        self.assertGreaterEqual(report['droppedHandlers'], 2)
        self.assertEqual(report['imagesNotLoaded'], 1)
        self.assertEqual(report['externalImages'][0]['src'], 'https://example.org/picture.png')
        tags = {u['tag'] for u in report['unknownBlocks']}
        self.assertIn('widget', tags)
        self.assertIn('iframe', tags)
        self.assertIn('svg', tags)
        self.assertEqual(report['linksToText'], 1)
        self.assertTrue(any('Скрипты удалены' in line for line in report['summary']))
        self.assertIn('Изображения не загружены', ' '.join(report['summary']))
        self.assertIn('<script', HTML_IMPORT)
        self.assertNotIn('<script', preview['html'])
        self.assertNotIn('postMessage', preview['html'])
        self.assertNotIn('onclick', preview['html'])
        self.assertNotIn('onload', preview['html'])
        self.assertNotIn('src="http', preview['html'])
        self.assertNotIn('href="http', preview['html'])
        self.assertNotIn('<iframe', preview['html'])
        self.assertIn('Неизвестный блок', preview['html'])
        self.assertIn('Неизвестный блок с текстом', preview['html'])
        self.assertIn('&lt;svg&gt;', preview['html'])
        self.assertIn('Импортированный раздел', preview['html'])
        self.assertIn('жирный', preview['html'])
        self.assertIn('<ul', preview['html'])
        self.assertEqual(self.db.execute("SELECT count(*) FROM lesson_texts").fetchone()[0], before)
        self.assertIn('Импорт: формула', preview['title'])
        doc = json.loads(preview['doc'])
        normalize_wrapper(doc)
        self.assertTrue(all(b.get('type') != 'script' for b in doc['doc']['content']))

        imported = self.import_html('import.html', raw)
        self.assertFalse(imported['duplicate'])
        source = [i for i in imported['items'] if i['kind'] == 'source'][0]
        note = [i for i in imported['items'] if i['kind'] == 'note'][0]
        self.assertEqual(source['format'], 'html')
        self.assertEqual(note['format'], 'rich')
        self.assertEqual(note['source'], source['id'])
        original = read(self.db, self.lesson, source['id'])
        self.assertEqual(original['text'], raw.decode('utf8'))
        self.assertEqual(original['hash'], hashlib.sha256(raw).hexdigest())
        self.assertIn('postMessage', original['text'])
        saved = read(self.db, self.lesson, note['id'])
        self.assertEqual(saved['title'], 'Импорт: формула')
        self.assertEqual(note['source'], source['id'])
        page = self.export(note['id'])
        self.assertNotIn('<script', page.lower())
        self.assertNotIn('postMessage', page)
        self.assertNotIn('src="http', page)
        self.assertNotIn('href="http', page)
        self.assertIn('Оригинал сохранён в библиотеке приложения', page)
        self.assertIn(original['hash'], page)
        self.assertIn('Скрипты удалены', ' '.join(imported['report']['summary']))
        hits = search(self.db, 'Неизвестный блок')['hits']
        self.assertTrue(any(h['item'] == note['id'] for h in hits))

    def test_repeat_new_version_and_rollback(self):
        raw = HTML_IMPORT.encode('utf8')
        first = self.import_html('import.html', raw)
        again = self.import_html('import.html', raw, base=first['item'])
        self.assertTrue(again['duplicate'])
        self.assertTrue(again['sourceDuplicate'])
        self.assertEqual(self.db.execute(
            "SELECT count(*) FROM lesson_texts WHERE occurrence_id=? AND kind='source'",
            (self.lesson,)).fetchone()[0], 1)
        self.assertEqual(self.db.execute(
            "SELECT count(*) FROM lesson_texts WHERE occurrence_id=? AND kind='note'",
            (self.lesson,)).fetchone()[0], 1)
        source_v1 = self.db.execute(
            "SELECT id FROM lesson_texts WHERE occurrence_id=? AND kind='source'",
            (self.lesson,)).fetchone()[0]
        changed = raw.replace('Первый пункт'.encode('utf8'), 'Изменённый пункт'.encode('utf8'))
        second = self.import_html('import.html', changed, base=first['item'])
        self.assertFalse(second['duplicate'])
        self.assertFalse(second['sourceDuplicate'])
        source_rows = self.db.execute(
            "SELECT id,revision FROM lesson_texts WHERE occurrence_id=? AND kind='source' ORDER BY revision",
            (self.lesson,)).fetchall()
        self.assertEqual([r[1] for r in source_rows], [1, 2])
        self.assertEqual(read(self.db, self.lesson, source_v1)['text'], raw.decode('utf8'))
        note_rows = self.db.execute(
            "SELECT id,revision FROM lesson_texts WHERE occurrence_id=? AND kind='note' ORDER BY revision",
            (self.lesson,)).fetchall()
        self.assertEqual([r[1] for r in note_rows], [1, 2])
        old_note = read(self.db, self.lesson, note_rows[0][0])
        self.assertIn('Первый пункт', old_note['html'])
        new_note = read(self.db, self.lesson, note_rows[1][0])
        self.assertIn('Изменённый пункт', new_note['html'])
        # A stale confirmation must not leave a half-written original behind.
        other = self.preview('other.html', b'<p>Other</p>')['doc']
        before_sources = self.db.execute(
            "SELECT count(*) FROM lesson_texts WHERE occurrence_id=? AND kind='source' AND name='other.html'",
            (self.lesson,)).fetchone()[0]
        with self.assertRaises(Problem):
            self.import_html('other.html', b'<p>Other</p>', base=first['item'])
        self.assertEqual(self.db.execute(
            "SELECT count(*) FROM lesson_texts WHERE occurrence_id=? AND kind='source' AND name='other.html'",
            (self.lesson,)).fetchone()[0], before_sources)
        self.assertTrue(normalize_wrapper(json.loads(other)))
        with self.assertRaises(Problem):
            self.import_html('import.html', b'<p>x</p>', base=first['item'])

    def test_preview_of_empty_or_binary_input_fails_without_writes(self):
        with self.assertRaises(Problem):
            self.preview('empty.html', b'')
        with self.assertRaises(Problem):
            self.preview('bad.html', b'\xff\xfe\x00\x00')


if __name__ == '__main__':
    unittest.main()
