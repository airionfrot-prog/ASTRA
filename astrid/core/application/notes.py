"""Canonical note documents, safe offline HTML rendering and HTML import.

The document shape follows Tiptap JSON (schema_version 1) with a handful of
ASTRID blocks. Only this module turns stored documents into HTML; every text
value is escaped and the generated page contains no scripts.
"""
from html import escape
from html.parser import HTMLParser
from pathlib import Path
import json
import re
from core.application.imports import Problem

SCHEMA_VERSION = 1
THEME_ID = 'astrid-paper-v1'
MAX_BYTES = 256 * 1024
MAX_BLOCKS = 400
ID_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$')
TAG_RE = re.compile(r'^[A-Za-z][A-Za-z0-9-]{0,39}$')
TONES = {'source': 'Текст источника', 'inference': 'Вывод',
         'review': 'Требует проверки', 'note': 'Заметка'}
MARK_ORDER = {'code': 10, 'italic': 20, 'bold': 30, 'underline': 35, 'strike': 36, 'link': 40}
ALIGNMENTS = ('left', 'center', 'right', 'justify')
IMAGE_RE = re.compile(r'^data:image/(?:png|jpe?g|webp|gif);base64,[A-Za-z0-9+/=]+$')


def _string(value, label, limit=2000, allow_empty=False):
    if not isinstance(value, str):
        raise Problem(f'Поле «{label}» должно быть строкой.')
    value = value.strip() if label not in ('Текст',) else value
    if '\0' in value or len(value) > limit:
        raise Problem(f'Проверьте поле «{label}» (не более {limit} символов).')
    if not allow_empty and not value:
        raise Problem(f'Заполните поле «{label}».')
    return value


def _inline(nodes, links, budget, limit=MAX_BYTES):
    if not isinstance(nodes, list):
        raise Problem('Текстовое содержимое блока повреждено.')
    if len(nodes) > 2000:
        raise Problem('Слишком много текстовых элементов в одном блоке.')
    result = []
    for raw in nodes:
        if not isinstance(raw, dict):
            raise Problem('Текстовый элемент повреждён.')
        kind = raw.get('type')
        if kind == 'hardBreak':
            result.append({'type': 'hardBreak'})
            continue
        if kind != 'text':
            raise Problem('Неизвестный элемент текста в документе.')
        text = raw.get('text')
        if not isinstance(text, str) or '\0' in text:
            raise Problem('Текст документа повреждён.')
        budget[0] -= len(text.encode('utf8'))
        if budget[0] < 0:
            raise Problem('Документ превышает 256 КиБ.')
        marks = raw.get('marks') or []
        if not isinstance(marks, list) or len(marks) > 8:
            raise Problem('Оформление текста повреждено.')
        clean = []
        seen = set()
        for mark in marks:
            if not isinstance(mark, dict):
                raise Problem('Оформление текста повреждено.')
            name = mark.get('type')
            if name not in MARK_ORDER or name in seen:
                raise Problem('Неизвестное оформление текста.')
            if name == 'link':
                href = (mark.get('attrs') or {}).get('href')
                if not isinstance(href, str) or not 1 <= len(href) <= 1000:
                    raise Problem('Ссылка повреждена.')
                if href.startswith('#'):
                    if not ID_RE.match(href[1:]):
                        raise Problem('Внутренняя ссылка должна вести на блок этого документа.')
                    links.append(href[1:])
                elif not re.match(r'^(?:https?://|mailto:)', href, re.I):
                    raise Problem('Поддержаны ссылки http, https, mailto и переходы внутри документа.')
                clean.append({'type': 'link', 'attrs': {'href': href}})
            else:
                clean.append({'type': name})
            seen.add(name)
        if not text:
            continue
        item = {'type': 'text', 'text': text}
        if clean:
            item['marks'] = sorted(clean, key=lambda m: MARK_ORDER[m['type']])
        result.append(item)
    return result


def _paragraphs(content, links, budget):
    if not isinstance(content, list) or not content:
        raise Problem('Блок должен содержать абзац текста.')
    result = []
    for raw in content:
        if not isinstance(raw, dict) or raw.get('type') != 'paragraph':
            raise Problem('В этом блоке допустимы только абзацы.')
        result.append({'type': 'paragraph', 'content': _inline(raw.get('content', []), links, budget)})
    return result


def _inline_block(block, links, budget):
    return _paragraphs([{'type': 'paragraph', 'content': block.get('content', [])}], links, budget)[0]['content']


def _normalize_nested_block(raw, links, budget, depth=0):
    """Text-block content inside lists, quotes and table cells (no block IDs)."""
    if not isinstance(raw, dict):
        raise Problem('Вложенный блок повреждён.')
    if depth > 8:
        raise Problem('Слишком глубокая вложенность блоков.')
    kind = raw.get('type')
    attrs = raw.get('attrs') if isinstance(raw.get('attrs'), dict) else {}
    if kind in ('paragraph', 'heading'):
        node = {'type': kind}
        node_attrs = {}
        if kind == 'heading':
            level = attrs.get('level', 2)
            if not isinstance(level, int) or isinstance(level, bool) or not 1 <= level <= 4:
                raise Problem('Уровень заголовка — от 1 до 4.')
            node_attrs['level'] = level
        if attrs.get('textAlign') in ALIGNMENTS:
            node_attrs['textAlign'] = attrs['textAlign']
        if node_attrs:
            node['attrs'] = node_attrs
        node['content'] = _inline(raw.get('content', []), links, budget)
        return node
    if kind in ('bulletList', 'orderedList'):
        content = raw.get('content', [])
        if not isinstance(content, list) or len(content) > 500:
            raise Problem('Список повреждён.')
        items = []
        for item in content:
            if not isinstance(item, dict) or item.get('type') != 'listItem':
                raise Problem('Элемент списка повреждён.')
            children = item.get('content', [])
            if not isinstance(children, list) or not children:
                raise Problem('Пункт списка пуст.')
            items.append({'type': 'listItem',
                          'content': [_normalize_nested_block(child, links, budget, depth + 1)
                                      for child in children]})
        node = {'type': kind, 'content': items}
        if kind == 'orderedList':
            start = attrs.get('start')
            if isinstance(start, int) and not isinstance(start, bool) and 1 <= start <= 10000:
                node['attrs'] = {'start': start}
        return node
    if kind == 'blockquote':
        content = raw.get('content', [])
        if not isinstance(content, list) or not 1 <= len(content) <= 200:
            raise Problem('Цитата повреждена.')
        return {'type': 'blockquote',
                'content': [_normalize_nested_block(child, links, budget, depth + 1) for child in content]}
    if kind == 'codeBlock':
        text = raw.get('content')
        if not isinstance(text, list) or len(text) != 1 or not isinstance(text[0], dict) \
                or text[0].get('type') != 'text' or not isinstance(text[0].get('text'), str) \
                or text[0].get('marks'):
            raise Problem('Блок кода должен содержать только текст.')
        value = text[0]['text']
        budget[0] -= len(value.encode('utf8'))
        if budget[0] < 0:
            raise Problem('Документ превышает 256 КиБ.')
        language = attrs.get('language', '')
        if not isinstance(language, str) or not re.match(r'^[A-Za-z0-9_+#-]{0,20}$', language):
            language = ''
        return {'type': 'codeBlock', 'attrs': {'language': language},
                'content': [{'type': 'text', 'text': value}]}
    if kind == 'table' and depth < 4:
        return _normalize_table(raw, links, budget, depth + 1)
    raise Problem('Недопустимый вложенный блок в документе.')


def _normalize_table(raw, links, budget, depth=0):
    rows_raw = raw.get('content', [])
    if not isinstance(rows_raw, list) or not 1 <= len(rows_raw) <= 100:
        raise Problem('Таблица повреждена: допустимо до 100 строк.')
    rows = []
    for row in rows_raw:
        if not isinstance(row, dict) or row.get('type') != 'tableRow':
            raise Problem('Строка таблицы повреждена.')
        cells_raw = row.get('content', [])
        if not isinstance(cells_raw, list) or not 1 <= len(cells_raw) <= 50:
            raise Problem('В строке таблицы должно быть от 1 до 50 ячеек.')
        cells = []
        for cell in cells_raw:
            if not isinstance(cell, dict) or cell.get('type') not in ('tableHeader', 'tableCell'):
                raise Problem('Ячейка таблицы повреждена.')
            cats = cell.get('attrs') if isinstance(cell.get('attrs'), dict) else {}
            clean_attrs = {}
            for key in ('colspan', 'rowspan'):
                value = cats.get(key, 1)
                if not isinstance(value, int) or isinstance(value, bool) or not 1 <= value <= 50:
                    raise Problem('Параметры объединения ячеек должны быть от 1 до 50.')
                clean_attrs[key] = value
            children = cell.get('content', [])
            if not isinstance(children, list) or len(children) > 100:
                raise Problem('Ячейка таблицы повреждена.')
            if not children:
                children = [{'type': 'paragraph', 'content': []}]
            cleaned = [_normalize_nested_block(child, links, budget, depth + 1) for child in children]
            cells.append({'type': cell['type'], 'attrs': clean_attrs, 'content': cleaned})
        rows.append({'type': 'tableRow', 'content': cells})
    return {'type': 'table', 'content': rows}


def _normalize_image(raw, budget):
    attrs = raw.get('attrs') if isinstance(raw.get('attrs'), dict) else {}
    src = attrs.get('src', '')
    if not isinstance(src, str) or len(src) > MAX_BYTES * 2 or not IMAGE_RE.match(src):
        raise Problem('Изображение должно быть встроено как PNG, JPEG, WebP или GIF (data URL).')
    budget[0] -= len(src.encode('utf8'))
    if budget[0] < 0:
        raise Problem('Документ превышает 256 КиБ.')
    alt = _string(attrs.get('alt', ''), 'Подпись изображения', 300, allow_empty=True)
    title = _string(attrs.get('title', ''), 'Название изображения', 300, allow_empty=True)
    return {'type': 'image', 'attrs': {'src': src, 'alt': alt, 'title': title}}


def _normalize_block(raw, ids, links, budget):
    if not isinstance(raw, dict):
        raise Problem('Блок документа повреждён.')
    kind = raw.get('type')
    attrs = raw.get('attrs') if isinstance(raw.get('attrs'), dict) else {}
    block_id = attrs.get('blockId')
    if not isinstance(block_id, str) or not ID_RE.match(block_id):
        raise Problem('У каждого блока должен быть идентификатор латиницей.')
    if block_id in ids:
        raise Problem('Идентификаторы блоков не должны повторяться.')
    ids.add(block_id)
    if kind in ('paragraph', 'heading'):
        node = _normalize_nested_block(raw, links, budget)
        node['attrs'] = {'blockId': block_id, **node.get('attrs', {})}
        return node
    if kind in ('bulletList', 'orderedList'):
        node = _normalize_nested_block(raw, links, budget)
        node['attrs'] = {'blockId': block_id, **node.get('attrs', {})}
        return node
    if kind == 'blockquote':
        node = _normalize_nested_block(raw, links, budget)
        node['attrs'] = {'blockId': block_id}
        return node
    if kind == 'codeBlock':
        text = raw.get('content')
        if not isinstance(text, list) or len(text) != 1 or not isinstance(text[0], dict) \
                or text[0].get('type') != 'text' or not isinstance(text[0].get('text'), str) \
                or text[0].get('marks'):
            raise Problem('Блок кода должен содержать только текст.')
        value = text[0]['text']
        budget[0] -= len(value.encode('utf8'))
        if budget[0] < 0:
            raise Problem('Документ превышает 256 КиБ.')
        language = attrs.get('language', '')
        if not isinstance(language, str) or not re.match(r'^[A-Za-z0-9_+#-]{0,20}$', language):
            language = ''
        return {'type': 'codeBlock', 'attrs': {'blockId': block_id, 'language': language},
                'content': [{'type': 'text', 'text': value}]}
    if kind == 'horizontalRule':
        return {'type': 'horizontalRule', 'attrs': {'blockId': block_id}}
    if kind == 'image':
        node = _normalize_image(raw, budget)
        node['attrs'] = {'blockId': block_id, **node['attrs']}
        return node
    if kind == 'table':
        node = _normalize_table(raw, links, budget)
        node['attrs'] = {'blockId': block_id}
        return node
    if kind == 'definition':
        term = _string(attrs.get('term', ''), 'Термин', 300, allow_empty=True)
        return {'type': 'definition', 'attrs': {'blockId': block_id, 'term': term},
                'content': _paragraphs(raw.get('content', []), links, budget)}
    if kind == 'callout':
        tone = attrs.get('tone', 'note')
        if tone not in TONES:
            tone = 'note'
        label = _string(attrs.get('label', TONES[tone]), 'Подпись пометки', 80, allow_empty=True) or TONES[tone]
        return {'type': 'callout', 'attrs': {'blockId': block_id, 'tone': tone, 'label': label},
                'content': _paragraphs(raw.get('content', []), links, budget)}
    if kind == 'formula':
        expression = _string(attrs.get('expression', ''), 'Формула', 500)
        parse_formula(expression)
        note = _string(attrs.get('note', ''), 'Пояснение к формуле', 300, allow_empty=True)
        return {'type': 'formula', 'attrs': {'blockId': block_id, 'expression': expression, 'note': note}}
    if kind == 'figure':
        variant = attrs.get('variant', 'scheme')
        if variant not in FIGURES:
            variant = 'scheme'
        caption = _string(attrs.get('caption', ''), 'Подпись к схеме', 1000, allow_empty=True)
        return {'type': 'figure', 'attrs': {'blockId': block_id, 'variant': variant, 'caption': caption}}
    if kind == 'reference':
        target = _string(attrs.get('target', ''), 'Цель ссылки', 64)
        if not ID_RE.match(target) or target == block_id:
            raise Problem('Выберите другой блок для внутренней ссылки.')
        label = _string(attrs.get('label', ''), 'Текст ссылки', 300)
        links.append(target)
        return {'type': 'reference', 'attrs': {'blockId': block_id, 'target': target, 'label': label}}
    if kind == 'unknown':
        tag = attrs.get('originalTag', 'unknown')
        if not isinstance(tag, str) or not TAG_RE.match(tag):
            tag = 'unknown'
        detail = _string(attrs.get('detail', 'Элемент сохранён как данные без оформления.'), 'Пояснение блока', 2000, allow_empty=True)
        return {'type': 'unknown', 'attrs': {'blockId': block_id, 'originalTag': tag, 'detail': detail},
                'content': _inline(raw.get('content', []), links, budget)}
    raise Problem('Неизвестный тип блока в документе.')


def normalize_wrapper(raw):
    """Validate and canonicalise a stored note wrapper."""
    if not isinstance(raw, dict):
        raise Problem('Документ конспекта повреждён.')
    if raw.get('schema_version') != SCHEMA_VERSION:
        raise Problem('Неизвестная версия схемы документа.')
    theme = raw.get('theme_id', THEME_ID)
    if theme != THEME_ID:
        raise Problem('Неизвестная тема оформления.')
    title = _string(raw.get('title', 'Конспект'), 'Название конспекта', 200, allow_empty=True) or 'Конспект'
    doc = raw.get('doc')
    if not isinstance(doc, dict) or doc.get('type') != 'doc' or not isinstance(doc.get('content'), list):
        raise Problem('Документ конспекта повреждён.')
    if not 1 <= len(doc['content']) <= MAX_BLOCKS:
        raise Problem('В конспекте допускается от 1 до 400 блоков.')
    budget = [MAX_BYTES]
    ids = set()
    links = []
    blocks = [_normalize_block(block, ids, links, budget) for block in doc['content']]
    for target in links:
        if target not in ids:
            raise Problem('Ссылка ведёт на несуществующий блок. Проверьте внутренние ссылки.')
    evidence = raw.get('evidence') or []
    if not isinstance(evidence, list) or len(evidence) > MAX_BLOCKS:
        raise Problem('Список оснований повреждён.')
    clean_evidence = []
    for item in evidence:
        if not isinstance(item, dict) or item.get('block_id') not in ids:
            raise Problem('Основание ссылается на несуществующий блок.')
        if item.get('status') not in ('verified', 'needs_review', 'unverified'):
            raise Problem('Неизвестный статус проверки основания.')
        fragments = item.get('fragment_ids') or []
        if not isinstance(fragments, list) or len(fragments) > 100 or not all(
                isinstance(f, str) and 0 < len(f) <= 100 for f in fragments):
            raise Problem('Список фрагментов основания повреждён.')
        clean_evidence.append({'block_id': item['block_id'], 'fragment_ids': list(fragments),
                               'status': item['status']})
    locked = raw.get('locked_blocks') or []
    if not isinstance(locked, list) or len(locked) > MAX_BLOCKS:
        raise Problem('Список закреплённых блоков повреждён.')
    clean_locked = []
    for block_id in locked:
        if block_id not in ids:
            raise Problem('Закреплён несуществующий блок.')
        if block_id not in clean_locked:
            clean_locked.append(block_id)
    return {'schema_version': SCHEMA_VERSION, 'theme_id': THEME_ID, 'title': title,
            'doc': {'type': 'doc', 'content': blocks}, 'evidence': clean_evidence,
            'locked_blocks': clean_locked}


def canonical_doc(wrapper):
    return json.dumps(wrapper, ensure_ascii=False, separators=(',', ':')).encode('utf8')


def _inline_text(nodes):
    out = []
    for node in nodes or []:
        if node.get('type') == 'hardBreak':
            out.append('\n')
        elif node.get('type') == 'text':
            out.append(node.get('text', ''))
    return ''.join(out)


def _node_text(node):
    if not isinstance(node, dict):
        return ''
    kind = node.get('type')
    attrs = node.get('attrs') if isinstance(node.get('attrs'), dict) else {}
    if kind == 'codeBlock':
        return _inline_text(node.get('content'))
    if kind in ('paragraph', 'heading'):
        return _inline_text(node.get('content'))
    if kind in ('bulletList', 'orderedList'):
        return '\n'.join(_node_text(child) for item in node.get('content', [])
                         for child in item.get('content', []))
    if kind in ('blockquote', 'definition', 'callout'):
        return '\n'.join(_node_text(child) for child in node.get('content', []))
    if kind == 'table':
        return '\n'.join(' · '.join(_node_text(cell) for cell in row.get('content', []))
                         for row in node.get('content', []))
    if kind in ('tableRow', 'tableCell', 'tableHeader'):
        return '\n'.join(_node_text(child) for child in node.get('content', []))
    if kind == 'listItem':
        return '\n'.join(_node_text(child) for child in node.get('content', []))
    if kind == 'image':
        return attrs.get('alt', '') or attrs.get('title', '')
    if kind == 'horizontalRule':
        return ''
    if kind == 'formula':
        return attrs.get('expression', '')
    if kind == 'figure':
        return attrs.get('caption', '')
    if kind == 'reference':
        return attrs.get('label', '')
    if kind == 'unknown':
        return _inline_text(node.get('content'))
    return ''


def _block_text(block):
    return _node_text(block)


def doc_text(wrapper):
    parts = [_block_text(block) for block in wrapper['doc']['content']]
    return '\n\n'.join(part for part in parts if part)


# --- Formula subset -> MathML -------------------------------------------------

GREEK = {
    'alpha': 'α', 'beta': 'β', 'gamma': 'γ', 'delta': 'δ', 'epsilon': 'ε', 'zeta': 'ζ',
    'eta': 'η', 'theta': 'θ', 'iota': 'ι', 'kappa': 'κ', 'lambda': 'λ', 'mu': 'μ',
    'nu': 'ν', 'xi': 'ξ', 'omicron': 'ο', 'pi': 'π', 'rho': 'ρ', 'sigma': 'σ', 'tau': 'τ',
    'upsilon': 'υ', 'phi': 'φ', 'chi': 'χ', 'psi': 'ψ', 'omega': 'ω', 'Gamma': 'Γ',
    'Delta': 'Δ', 'Theta': 'Θ', 'Lambda': 'Λ', 'Xi': 'Ξ', 'Pi': 'Π', 'Sigma': 'Σ',
    'Phi': 'Φ', 'Psi': 'Ψ', 'Omega': 'Ω',
}
SYMBOLS = {
    'cdot': '·', 'times': '×', 'div': '÷', 'pm': '±', 'mp': '∓', 'le': '≤', 'leq': '≤',
    'ge': '≥', 'geq': '≥', 'ne': '≠', 'neq': '≠', 'approx': '≈', 'to': '→',
    'rightarrow': '→', 'leftarrow': '←', 'leftrightarrow': '↔', 'infty': '∞', 'sum': '∑',
    'int': '∫', 'circ': '∘', 'partial': '∂', 'propto': '∝', 'in': '∈', 'notin': '∉',
    'subset': '⊂', 'cup': '∪', 'cap': '∩', 'percent': '%',
}
OPERATORS = {'-': '−', '*': '·', '+': '+', '=': '=', '<': '<', '>': '>', '/': '/', '(': '(',
             ')': ')', '[': '[', ']': ']', '|': '|', ',': ',', ';': ';', ':': ':', '!': '!', "'": '′'}


class _Formula:
    def __init__(self, source):
        self.s = source
        self.i = 0
        self.depth = 0

    def fail(self):
        raise Problem('Проверьте формулу: поддержаны дроби, корни, степени, индексы, греческие буквы и \\text{…}.')

    def space(self):
        while self.i < len(self.s) and self.s[self.i].isspace():
            self.i += 1

    def sequence(self, stop=None):
        nodes = []
        while True:
            self.space()
            if self.i >= len(self.s):
                break
            if stop and self.s[self.i] == stop:
                break
            if self.s[self.i] in '}^_':
                self.fail()
            base = self.atom()
            nodes.append(self.scripts(base))
            if len(nodes) > 500:
                self.fail()
        return nodes

    def scripts(self, base):
        sub = sup = None
        while True:
            self.space()
            if self.i >= len(self.s) or self.s[self.i] not in '^_':
                break
            mark = self.s[self.i]
            self.i += 1
            if mark == '^':
                if sup is not None:
                    self.fail()
                sup = self.argument()
            else:
                if sub is not None:
                    self.fail()
                sub = self.argument()
        if sub is not None and sup is not None:
            return ('msubsup', [base, sub, sup])
        if sup is not None:
            return ('msup', [base, sup])
        if sub is not None:
            return ('msub', [base, sub])
        return base

    def argument(self):
        self.space()
        if self.i >= len(self.s):
            self.fail()
        if self.s[self.i] == '{':
            return self.atom()
        return self.atom()

    def atom(self):
        self.space()
        if self.i >= len(self.s):
            self.fail()
        ch = self.s[self.i]
        if ch == '{':
            self.i += 1
            self.depth += 1
            if self.depth > 24:
                self.fail()
            nodes = self.sequence('}')
            if self.i >= len(self.s) or self.s[self.i] != '}':
                self.fail()
            self.i += 1
            self.depth -= 1
            return ('mrow', nodes)
        if ch == '\\':
            self.i += 1
            if self.i >= len(self.s):
                self.fail()
            if self.s[self.i].isalpha():
                start = self.i
                while self.i < len(self.s) and self.s[self.i].isalpha():
                    self.i += 1
                name = self.s[start:self.i]
            else:
                name = self.s[self.i]
                self.i += 1
            if name == 'frac':
                a = self.argument()
                b = self.argument()
                return ('mfrac', [a, b])
            if name == 'sqrt':
                return ('msqrt', [self.argument()])
            if name == 'text':
                self.space()
                if self.i >= len(self.s) or self.s[self.i] != '{':
                    self.fail()
                self.i += 1
                start = self.i
                level = 1
                while self.i < len(self.s) and level:
                    if self.s[self.i] == '{':
                        level += 1
                    elif self.s[self.i] == '}':
                        level -= 1
                        if level == 0:
                            break
                    self.i += 1
                if self.i >= len(self.s):
                    self.fail()
                value = self.s[start:self.i]
                self.i += 1
                if not value:
                    self.fail()
                return ('mtext', value)
            if name in GREEK:
                return ('mi', GREEK[name])
            if name in SYMBOLS:
                return ('mo', SYMBOLS[name])
            if name in ('%', '{', '}', '_', '^', '#'):
                return ('mo', '#' if name == '#' else name)
            if name == ',':
                return ('mspace', '0.17em')
            if name == ';':
                return ('mspace', '0.28em')
            if name == 'quad':
                return ('mspace', '1em')
            if name == 'left' or name == 'right':
                self.space()
                if self.i >= len(self.s):
                    self.fail()
                if self.s[self.i] == '\\':
                    self.i += 1
                    if self.i < len(self.s) and self.s[self.i] in '{}':
                        ch3 = self.s[self.i]
                        self.i += 1
                        return ('mo', ch3)
                    start = self.i
                    while self.i < len(self.s) and self.s[self.i].isalpha():
                        self.i += 1
                    delim = {'lbrace': '{', 'rbrace': '}', 'langle': '⟨', 'rangle': '⟩',
                             'vert': '|', 'Vert': '‖'}.get(self.s[start:self.i], '')
                    return ('mo', delim)
                ch2 = self.s[self.i]
                self.i += 1
                return ('mo', '' if ch2 == '.' else ch2)
            self.fail()
        if ch.isdigit() or (ch == '.' and self.i + 1 < len(self.s) and self.s[self.i + 1].isdigit()):
            m = re.match(r'\d+(?:\.\d+)?|\.\d+', self.s[self.i:])
            if not m:
                self.fail()
            self.i += len(m.group(0))
            return ('mn', m.group(0))
        if ch.isalpha():
            self.i += 1
            return ('mi', ch)
        if ch in OPERATORS:
            self.i += 1
            return ('mo', OPERATORS[ch])
        self.fail()

def _mathml_node(node):
    kind = node[0]
    if kind in ('mi', 'mn', 'mo', 'mtext'):
        return f'<{kind}>{escape(node[1], quote=False)}</{kind}>'
    if kind == 'mspace':
        return f'<mspace width="{escape(node[1], quote=True)}"/>'
    children = node[1]
    inner = ''.join(_mathml_node(child) for child in children)
    if kind == 'mrow' and len(children) != 1:
        return f'<mrow>{inner}</mrow>'
    if kind == 'msqrt':
        return f'<msqrt><mrow>{inner}</mrow></msqrt>'
    return f'<{kind}>{inner}</{kind}>'


def parse_formula(expression):
    if not isinstance(expression, str) or not 1 <= len(expression) <= 500:
        raise Problem('Формула должна занимать от 1 до 500 символов.')
    parser = _Formula(expression)
    nodes = parser.sequence()
    parser.space()
    if parser.i != len(parser.s) or not nodes:
        parser.fail()
    return nodes


def formula_mathml(expression):
    nodes = parse_formula(expression)
    inner = ''.join(_mathml_node(node) for node in nodes)
    return (f'<math xmlns="http://www.w3.org/1998/Math/MathML" display="block" '
            f'alttext="{escape(expression, quote=True)}" aria-label="{escape(expression, quote=True)}">'
            f'<mrow>{inner}</mrow></math>')


# --- Figures and rendering ----------------------------------------------------

FIGURES = {
    'scheme': (
        '<svg viewBox="0 0 640 220" role="img" aria-label="Учебная схема из трёх областей">'
        '<rect x="1" y="1" width="638" height="218" fill="#fefdfb" stroke="#cecdca"/>'
        '<rect x="34" y="38" width="150" height="122" fill="#eef2ff" stroke="#131315" stroke-width="1.5"/>'
        '<circle cx="320" cy="99" r="62" fill="#fefdfb" stroke="#131315" stroke-width="1.5"/>'
        '<path d="M320 37 L442 158 L198 158 Z" fill="none" stroke="#154ef1" stroke-width="1.5"/>'
        '<path d="M507 48 L590 99 L507 160 L424 99 Z" fill="#faf9f7" stroke="#131315" stroke-width="1.5"/>'
        '<g font-family="Manrope,Arial,sans-serif" font-size="13" fill="#131315" text-anchor="middle">'
        '<text x="109" y="103">Область A</text><text x="236" y="126">Область B</text>'
        '<text x="507" y="104">Область C</text></g>'
        '<g font-family="IBM Plex Mono,monospace" font-size="10" fill="#686868" text-anchor="middle">'
        '<text x="320" y="207">Демонстрационная геометрия · не медицинская схема</text></g>'
        '</svg>'),
    'compare': (
        '<svg viewBox="0 0 640 220" role="img" aria-label="Учебная схема сравнения трёх столбцов">'
        '<rect x="1" y="1" width="638" height="218" fill="#fefdfb" stroke="#cecdca"/>'
        '<g stroke="#131315" stroke-width="1.2" fill="none">'
        '<rect x="30" y="36" width="180" height="140"/><rect x="230" y="36" width="180" height="140"/>'
        '<rect x="430" y="36" width="180" height="140"/>'
        '<path d="M30 70h180M230 70h180M430 70h180M30 110h580M30 145h580"/></g>'
        '<g font-family="Manrope,Arial,sans-serif" font-size="13" fill="#131315" text-anchor="middle">'
        '<text x="120" y="58">Признак</text><text x="320" y="58">Оригинал</text><text x="520" y="58">Копия</text>'
        '<text x="120" y="95">Столбец 1</text><text x="320" y="95">Столбец 2</text><text x="520" y="95">Столбец 3</text>'
        '<text x="120" y="131">Столбец 1</text><text x="320" y="131">Столбец 2</text><text x="520" y="131">Столбец 3</text>'
        '<text x="120" y="166">Столбец 1</text><text x="320" y="166">Столбец 2</text><text x="520" y="166">Столбец 3</text></g>'
        '</svg>'),
}


def _render_inline(nodes):
    out = []
    for node in nodes or []:
        if node.get('type') == 'hardBreak':
            out.append('<br>')
            continue
        text = escape(node.get('text', ''), quote=False)
        marks = sorted(node.get('marks') or [], key=lambda m: MARK_ORDER.get(m['type'], 99))
        for mark in marks:
            name = mark['type']
            if name == 'bold':
                text = f'<strong>{text}</strong>'
            elif name == 'italic':
                text = f'<em>{text}</em>'
            elif name == 'underline':
                text = f'<u>{text}</u>'
            elif name == 'strike':
                text = f'<s>{text}</s>'
            elif name == 'code':
                text = f'<code>{text}</code>'
            elif name == 'link':
                href = mark['attrs']['href']
                if href.startswith('#'):
                    text = f'<a href="#{escape(href[1:], quote=True)}">{text}</a>'
                else:
                    text = f'<a href="{escape(href, quote=True)}" rel="noopener noreferrer">{text}</a>'
        out.append(text)
    return ''.join(out)


def _align_class(attrs):
    align = attrs.get('textAlign')
    return f' class="align-{align}"' if align in ALIGNMENTS else ''


def _render_nested(node):
    if not isinstance(node, dict):
        return ''
    kind = node.get('type')
    attrs = node.get('attrs') if isinstance(node.get('attrs'), dict) else {}
    if kind == 'paragraph':
        return f'<p{_align_class(attrs)}>{_render_inline(node.get("content", []))}</p>'
    if kind == 'heading':
        level = attrs.get('level', 2)
        return f'<h{level}{_align_class(attrs)}>{_render_inline(node.get("content", []))}</h{level}>'
    if kind in ('bulletList', 'orderedList'):
        tag = 'ul' if kind == 'bulletList' else 'ol'
        start = ''
        if kind == 'orderedList' and isinstance(attrs.get('start'), int) and attrs['start'] != 1:
            start = f' start="{attrs["start"]}"'
        items = ''.join('<li>' + ''.join(_render_nested(child) for child in item.get('content', [])) + '</li>'
                        for item in node.get('content', []))
        return f'<{tag}{start}>{items}</{tag}>'
    if kind == 'blockquote':
        return '<blockquote>' + ''.join(_render_nested(child) for child in node.get('content', [])) + '</blockquote>'
    if kind == 'codeBlock':
        return f'<pre><code>{escape(_inline_text(node.get("content")), quote=False)}</code></pre>'
    if kind == 'table':
        return _render_table(node)
    return ''


def _render_table(node, id_attr=''):
    rows = []
    for row in node.get('content', []):
        cells = []
        for cell in row.get('content', []):
            tag = 'th' if cell.get('type') == 'tableHeader' else 'td'
            cattrs = cell.get('attrs') if isinstance(cell.get('attrs'), dict) else {}
            extra = ''
            for key in ('colspan', 'rowspan'):
                value = cattrs.get(key, 1)
                if isinstance(value, int) and value > 1:
                    extra += f' {key}="{value}"'
            body = ''.join(_render_nested(child) for child in cell.get('content', []))
            cells.append(f'<{tag}{extra}>{body}</{tag}>')
        rows.append('<tr>' + ''.join(cells) + '</tr>')
    return f'<table{id_attr} class="rich-table"><tbody>{"".join(rows)}</tbody></table>'


def _render_paragraphs(paragraphs):
    return ''.join(_render_nested(p) for p in paragraphs or [])


def render_block(block, anchor=True):
    kind = block['type']
    attrs = block.get('attrs', {})
    block_id = attrs.get('blockId', '')
    id_attr = f' id="{escape(block_id, quote=True)}"' if anchor and block_id else ''
    if kind == 'paragraph':
        return f'<p{id_attr}{_align_class(attrs)}>{_render_inline(block.get("content", []))}</p>'
    if kind == 'heading':
        level = attrs.get('level', 2)
        return (f'<h{level}{id_attr}{_align_class(attrs)}>{_render_inline(block.get("content", []))}'
                f'<a class="anchor" href="#top" aria-label="Наверх">↑</a></h{level}>')
    if kind in ('bulletList', 'orderedList'):
        tag = 'ul' if kind == 'bulletList' else 'ol'
        start = ''
        if kind == 'orderedList' and isinstance(attrs.get('start'), int) and attrs['start'] != 1:
            start = f' start="{attrs["start"]}"'
        items = ''.join('<li>' + ''.join(_render_nested(child) for child in item.get('content', [])) + '</li>'
                        for item in block.get('content', []))
        return f'<{tag}{id_attr}{start}>{items}</{tag}>'
    if kind == 'blockquote':
        return f'<blockquote{id_attr}>{"".join(_render_nested(child) for child in block.get("content", []))}</blockquote>'
    if kind == 'codeBlock':
        return (f'<pre{id_attr}><code>{escape(_inline_text(block.get("content")), quote=False)}</code></pre>')
    if kind == 'horizontalRule':
        return f'<hr{id_attr}>'
    if kind == 'image':
        src = escape(attrs.get('src', ''), quote=True)
        alt = escape(attrs.get('alt', ''), quote=True)
        title = escape(attrs.get('title', ''), quote=False)
        caption = f'<figcaption>{title}</figcaption>' if title else ''
        return f'<figure{id_attr} class="note-image"><img src="{src}" alt="{alt}" loading="lazy">{caption}</figure>'
    if kind == 'table':
        return _render_table(block, id_attr)
    if kind == 'definition':
        term = escape(attrs.get('term', ''), quote=False)
        heading = f'<h3>{term}</h3>' if term else ''
        return (f'<section{id_attr} class="block definition"><div class="label">Определение</div>'
                f'{heading}{"".join(_render_nested(child) for child in block.get("content", []))}</section>')
    if kind == 'callout':
        tone = attrs.get('tone', 'note')
        tone = tone if tone in TONES else 'note'
        label = escape(attrs.get('label', TONES[tone]), quote=False)
        return (f'<aside{id_attr} class="callout {tone}"><small>{label}</small>'
                f'{"".join(_render_nested(child) for child in block.get("content", []))}</aside>')
    if kind == 'formula':
        expression = attrs.get('expression', '')
        note = escape(attrs.get('note', ''), quote=False)
        note_html = f'<p class="formula-note">{note}</p>' if note else ''
        return f'<div{id_attr} class="formula">{formula_mathml(expression)}{note_html}</div>'
    if kind == 'figure':
        variant = attrs.get('variant') if attrs.get('variant') in FIGURES else 'scheme'
        caption = escape(attrs.get('caption', ''), quote=False)
        return (f'<figure{id_attr}>{FIGURES[variant]}'
                f'<figcaption>{caption}</figcaption></figure>')
    if kind == 'reference':
        target = escape(attrs.get('target', ''), quote=True)
        label = escape(attrs.get('label', ''), quote=False)
        return f'<p{id_attr} class="reference"><a href="#{target}">{label}</a></p>'
    if kind == 'unknown':
        tag = escape(attrs.get('originalTag', 'unknown'), quote=False)
        detail = escape(attrs.get('detail', ''), quote=False)
        detail_html = f'<p class="detail">{detail}</p>' if detail else ''
        body = _render_inline(block.get('content', []))
        text_html = f'<p>{body}</p>' if body else ''
        return (f'<aside{id_attr} class="unknown"><small>Неизвестный блок · &lt;{tag}&gt;</small>'
                f'{text_html}{detail_html}</aside>')
    return ''


def render_fragment(wrapper):
    return '\n'.join(render_block(block) for block in wrapper['doc']['content'])


_FONTS = None


def _font_css():
    global _FONTS
    if _FONTS is None:
        _FONTS = ''
        path = Path(__file__).resolve().parents[2] / 'packages' / 'astrid-theme' / 'base.css'
        try:
            css = path.read_text(encoding='utf8')
            blocks = re.findall(r'@font-face\{[^}]+\}', css)
            if all('data:' in block for block in blocks):
                _FONTS = ''.join(blocks)
        except OSError:
            _FONTS = ''
    return _FONTS


EXPORT_CSS = """
*{box-sizing:border-box}
html{background:#f5f4f1}
body{margin:0;background:#f5f4f1;color:#131315;font:16px/1.6 Manrope,'Segoe UI',Arial,sans-serif;overflow-wrap:anywhere}
.sheet{max-width:900px;margin:0 auto;padding:32px 24px 56px}
.export-head{padding:4px 0 22px}
.export-head small,.eyebrow{font:11px/1.5 'IBM Plex Mono',monospace;letter-spacing:.07em;text-transform:uppercase;color:#686868}
.export-head h1{font-size:clamp(30px,4.5vw,44px);line-height:1.15;letter-spacing:-.045em;font-weight:750;margin:8px 0 10px}
.export-head p{margin:0;color:#686868;font-size:13px}
.paper{background:#fefdfb;border:1px solid #cecdca;padding:clamp(20px,5vw,48px)}
.paper h2{font-size:25px;line-height:1.2;letter-spacing:-.03em;font-weight:750;margin:26px 0 10px}
.paper h3{font-size:19px;line-height:1.25;letter-spacing:-.025em;font-weight:750;margin:20px 0 8px}
.paper h4{font-size:16px;line-height:1.3;font-weight:750;margin:18px 0 8px}
.paper p{margin:0 0 12px}
.paper ul,.paper ol{margin:0 0 14px;padding-left:24px}
.paper li p{margin:0 0 4px}
.paper blockquote{margin:16px 0;padding:4px 0 4px 18px;border-left:2px solid #cecdca;color:#3e3e40}
.paper code{font:13px/1.5 'IBM Plex Mono',monospace;background:#f5f4f1;padding:1px 4px}
.paper pre{margin:16px 0;padding:16px;background:#f5f4f1;border:1px solid #cecdca;overflow:auto;font:13px/1.6 'IBM Plex Mono',monospace;white-space:pre-wrap}
.paper pre code{background:none;padding:0;font:inherit}
.paper a{color:#154ef1}
.anchor{float:right;margin-left:12px;color:#686868;text-decoration:none;font:14px/1.5 'IBM Plex Mono',monospace}
.toc{border:1px solid #cecdca;background:#faf9f7;padding:16px 20px;margin-bottom:24px}
.toc small{font:11px/1.5 'IBM Plex Mono',monospace;letter-spacing:.07em;text-transform:uppercase;color:#686868}
.toc ol{margin:8px 0 0;padding-left:22px}
.toc a{color:#154ef1}
.definition{border-left:2px solid #154ef1;background:#fefdfb;padding:14px 16px;margin:18px 0}
.label{font:11px/1.5 'IBM Plex Mono',monospace;letter-spacing:.07em;text-transform:uppercase;color:#154ef1;margin-bottom:6px}
.definition h3{margin:0 0 8px}
.callout{border-left:2px solid #154ef1;background:#eef2ff;padding:12px 14px;margin:16px 0}
.callout small{display:block;font:11px/1.5 'IBM Plex Mono',monospace;letter-spacing:.06em;text-transform:uppercase;color:#154ef1;margin-bottom:4px}
.callout p:last-child{margin-bottom:0}
.callout.source{border-color:#154ef1;background:#eef2ff}
.callout.review{border-color:#ac650c;background:#f8f0df}
.callout.review small{color:#ac650c}
.callout.inference{border-color:#08795e;background:#eef6f2}
.callout.inference small{color:#08795e}
.callout.note{border-color:#cecdca;background:#faf9f7}
.callout.note small{color:#686868}
.formula{overflow-x:auto;margin:18px 0;padding:14px 16px;background:#faf9f7;border:1px solid #cecdca;text-align:center}
.formula math{font-family:'Cambria Math','STIX Two Math','Segoe UI Symbol',serif;font-size:1.25rem}
.formula-note{margin:10px 0 0;color:#686868;font-size:13px}
figure{margin:20px 0;padding:16px;border:1px solid #cecdca;background:#faf9f7}
figure svg{display:block;width:100%;height:auto}
figcaption{margin-top:10px;color:#686868;font-size:13px}
.align-center{text-align:center}
.align-right{text-align:right}
.align-justify{text-align:justify}
hr{border:0;border-top:1px solid #cecdca;margin:24px 0}
.note-image img{display:block;max-width:100%;height:auto;margin:0 auto}
.rich-table{width:100%;border-collapse:collapse;margin:18px 0;table-layout:auto}
.rich-table th,.rich-table td{border:1px solid #cecdca;padding:8px 10px;vertical-align:top;text-align:left}
.rich-table th{background:#f5f4f1;font-weight:750}
.rich-table p{margin:0 0 4px}
.rich-table p:last-child{margin-bottom:0}
.reference{margin:12px 0}
.reference a{font-weight:650}
.unknown{border:1px dashed #ac650c;background:#faf9f7;padding:12px 14px;margin:16px 0}
.unknown small{display:block;font:11px/1.5 'IBM Plex Mono',monospace;letter-spacing:.06em;text-transform:uppercase;color:#ac650c;margin-bottom:4px}
.unknown .detail{color:#686868;font-size:13px;margin-bottom:0}
.unknown p{overflow-wrap:anywhere}
.source-block{margin-top:32px;border-top:1px solid #cecdca;padding-top:20px}
.source-block h2{font-size:19px;margin:8px 0;letter-spacing:-.02em}
.source-block pre{max-height:none}
.export-foot{margin-top:18px;color:#686868;font:11px/1.6 'IBM Plex Mono',monospace;letter-spacing:.05em;text-transform:uppercase}
@media(max-width:620px){.sheet{padding:16px 10px 32px}.paper{padding:18px 14px}.paper h2{font-size:22px}}
@media print{
 @page{size:A4;margin:16mm}
 html,body{background:#fff}
 body{font-size:11pt;line-height:1.5}
 .sheet{max-width:none;padding:0}
 .paper{border:0;padding:0}
 .toc{break-inside:avoid;background:#fff}
 .callout,.definition,figure,pre,blockquote,.formula,.unknown{break-inside:avoid}
 h2,h3,h4{break-after:avoid}
 .anchor{display:none}
 .export-foot{margin-top:24px}
}
@media(prefers-reduced-motion:reduce){*{scroll-behavior:auto!important}}
"""


def _toc(wrapper):
    items = []
    for block in wrapper['doc']['content']:
        if block['type'] == 'heading':
            text = _block_text(block).strip()
            if text:
                items.append((block['attrs']['level'], block['attrs']['blockId'], text))
    if not items:
        return ''
    links = ''.join(f'<li><a href="#{escape(block_id, quote=True)}">{escape(text, quote=False)}</a></li>'
                    for _, block_id, text in items)
    return (f'<nav class="toc" aria-label="Содержание"><small>Содержание · {len(items)}</small>'
            f'<ol>{links}</ol></nav>')


def render_export(wrapper, item, lesson, source=None):
    """Build one self-contained HTML page. No script, font or image is fetched."""
    title = escape(wrapper.get('title', 'Конспект'), quote=False)
    subject = escape(lesson[0], quote=False)
    when = escape(str(lesson[1])[:16].replace('T', ' '), quote=False)
    fragment = render_fragment(wrapper)
    toc = _toc(wrapper)
    source_html = ''
    if source:
        source_name = escape(source.get('name', ''), quote=False)
        source_hash = escape(source.get('hash', ''), quote=False)
        source_body = ''
        if source.get('format', 'text') == 'text':
            source_body = f'<pre>{escape(source.get("text", ""), quote=False)}</pre>'
        else:
            source_body = '<p>Оригинал сохранён в библиотеке приложения без изменений. Активное содержимое оригинала не встраивается в экспорт.</p>'
        source_html = (f'<section class="source-block"><small>Основание</small>'
                       f'<h2>{source_name} · ред. {int(source.get("revision", 1))}</h2>'
                       f'<p>Контрольная сумма SHA-256 · <code>{source_hash}</code></p>{source_body}</section>')
    fonts = _font_css()
    csp = ("default-src 'none'; style-src 'unsafe-inline'; font-src data:; img-src data:; "
           "base-uri 'none'; form-action 'none'")
    return (f'<!doctype html><html lang="ru"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<meta http-equiv="Content-Security-Policy" content="{csp}">'
            f'<title>{title}</title><style>{fonts}{EXPORT_CSS}</style></head>'
            f'<body id="top"><div class="sheet"><header class="export-head">'
            f'<small>ASTRID / ДЕМО · {subject} · {when} МСК</small><h1>{title}</h1>'
            f'<p>Конспект · редакция {int(item.get("revision", 1))} · SHA-256 {escape(item.get("hash", ""), quote=False)}</p>'
            f'</header><main class="paper">{toc}{fragment}</main>{source_html}'
            f'<footer class="export-foot">Автономный HTML · стили и шрифты встроены · сеть не требуется · '
            f'печать A4 через меню браузера</footer></div></body></html>')


# --- Safe HTML import ---------------------------------------------------------

VOID_TAGS = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta',
             'param', 'source', 'track', 'wbr'}
SKIP_TAGS = {'script', 'style', 'template', 'noscript'}
EMBEDDED_TAGS = {'svg', 'math', 'iframe', 'object', 'embed', 'canvas', 'video', 'audio', 'picture'}
HEAD_TAGS = {'head', 'title', 'meta', 'link', 'base'}
CONTAINER_TAGS = {'html', 'body', 'div', 'section', 'article', 'main', 'header', 'footer', 'aside',
                  'nav', 'figure', 'figcaption', 'p', 'form', 'fieldset', 'details', 'summary', 'dl',
                  'dt', 'dd', 'address', 'center', 'hgroup'}
BLOCK_TAGS = {'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'ul', 'ol', 'blockquote', 'pre', 'table', 'hr', 'img'}
INLINE_TAGS = {'strong', 'b', 'em', 'i', 'code', 'span', 'a', 'sub', 'sup', 'u', 's', 'del', 'ins',
               'mark', 'small', 'big', 'br', 'font', 'abbr', 'cite', 'q', 'time', 'kbd', 'samp', 'var'}
KNOWN_TAGS = (VOID_TAGS | SKIP_TAGS | EMBEDDED_TAGS | HEAD_TAGS | CONTAINER_TAGS | BLOCK_TAGS
              | INLINE_TAGS | {'html', 'body', 'li', 'tr', 'td', 'th', 'tbody', 'thead', 'tfoot',
                               'colgroup', 'col', 'option', 'optgroup', 'select', 'textarea', 'label',
                               'button', 'input', 'output', 'progress', 'meter', 'ruby', 'rt', 'rp'})
MAX_NODES = 30000


class _Node:
    __slots__ = ('tag', 'attrs', 'children')

    def __init__(self, tag, attrs=None):
        self.tag = tag
        self.attrs = attrs or []
        self.children = []


class _Text:
    __slots__ = ('text',)

    def __init__(self, text):
        self.text = text


class _Tree(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = _Node('root')
        self.stack = [self.root]
        self.nodes = 1

    def _add(self, node):
        if self.nodes >= MAX_NODES:
            raise Problem('HTML слишком сложный: более 30 000 элементов.')
        self.nodes += 1
        self.stack[-1].children.append(node)

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        node = _Node(tag, [(str(k).lower(), str(v)) for k, v in attrs])
        self._add(node)
        if tag not in VOID_TAGS:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self._add(_Node(tag.lower(), [(str(k).lower(), str(v)) for k, v in attrs]))

    def handle_endtag(self, tag):
        tag = tag.lower()
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                return

    def handle_data(self, data):
        if data:
            self.stack[-1].children.append(_Text(data))

    def handle_comment(self, data):
        pass

    def handle_decl(self, decl):
        pass

    def handle_pi(self, data):
        pass

    def unknown_decl(self, data):
        pass


def _collapse(text):
    return re.sub(r'\s+', ' ', text)


def _text_nodes(node):
    parts = []

    def walk(current):
        for child in current.children:
            if isinstance(child, _Text):
                parts.append(child.text)
            elif child.tag not in SKIP_TAGS:
                if child.tag == 'br':
                    parts.append(' ')
                walk(child)
                if child.tag in CONTAINER_TAGS or child.tag in BLOCK_TAGS:
                    parts.append(' ')

    walk(node)
    return _collapse(''.join(parts)).strip()


def _mark(name):
    return {'type': name}


def _inline_text_node(text, marks):
    if not text:
        return []
    node = {'type': 'text', 'text': text}
    clean = []
    seen = set()
    for mark in marks:
        if mark['type'] not in seen:
            clean.append({'type': mark['type']})
            seen.add(mark['type'])
    if clean:
        node['marks'] = sorted(clean, key=lambda m: MARK_ORDER[m['type']])
    return [node]


class _Import:
    def __init__(self, fallback_title):
        self.fallback = fallback_title
        self.blocks = []
        self.report = {
            'removedScripts': 0, 'removedStyles': 0, 'droppedHandlers': 0, 'droppedAttributes': 0,
            'embeddedContent': 0, 'imagesNotLoaded': 0, 'externalImages': [], 'unknownBlocks': [],
            'linksToText': 0, 'tablesToText': 0, 'tablesDropped': 0, 'horizontalRulesDropped': 0,
            'downgradedHeadings': 0,
        }
        self.title = ''
        self._depth = 0

    def scan(self, root):
        stack = [root]
        while stack:
            node = stack.pop()
            for child in reversed(node.children):
                if isinstance(child, _Text):
                    continue
                tag = child.tag
                if tag == 'script':
                    self.report['removedScripts'] += 1
                elif tag == 'style':
                    self.report['removedStyles'] += 1
                elif tag == 'img':
                    self.report['imagesNotLoaded'] += 1
                    src = ''
                    alt = ''
                    for key, value in child.attrs:
                        if key == 'src':
                            src = value.strip()
                        elif key == 'alt':
                            alt = value.strip()
                    if re.match(r'^(?:https?:)?//', src, re.IGNORECASE):
                        if len(self.report['externalImages']) < 50:
                            self.report['externalImages'].append({'src': src[:500], 'alt': alt[:200]})
                if tag in EMBEDDED_TAGS:
                    if len(self.report['unknownBlocks']) < 50:
                        self.report['unknownBlocks'].append({
                            'tag': tag, 'text': _text_nodes(child)[:160], 'embedded': True})
                    self.report['embeddedContent'] += 1
                elif tag not in KNOWN_TAGS and tag not in HEAD_TAGS:
                    if len(self.report['unknownBlocks']) < 50:
                        self.report['unknownBlocks'].append({
                            'tag': tag, 'text': _text_nodes(child)[:160], 'embedded': False})
                for key, _ in child.attrs:
                    if key.startswith('on'):
                        self.report['droppedHandlers'] += 1
                    elif key not in ('href', 'src', 'alt'):
                        self.report['droppedAttributes'] += 1
                if tag not in EMBEDDED_TAGS:
                    stack.append(child)

    def title_of(self, root):
        def find(node, wanted):
            for child in node.children:
                if isinstance(child, _Node):
                    if child.tag == wanted:
                        return child
                    found = find(child, wanted)
                    if found is not None:
                        return found
            return None

        node = find(root, 'title')
        if node is not None:
            value = _text_nodes(node)
            if value:
                return value[:200]
        node = find(root, 'h1')
        if node is not None:
            value = _text_nodes(node)
            if value:
                return value[:200]
        return self.fallback[:200] or 'Конспект'

    def trim(self, nodes):
        nodes = [node for node in nodes if node.get('type') == 'hardBreak' or node.get('text', '')]
        while nodes and nodes[0].get('type') == 'text':
            nodes[0]['text'] = nodes[0]['text'].lstrip()
            if nodes[0]['text']:
                break
            nodes.pop(0)
        while nodes and nodes[-1].get('type') == 'text':
            nodes[-1]['text'] = nodes[-1]['text'].rstrip()
            if nodes[-1]['text']:
                break
            nodes.pop()
        return nodes

    def inline_children(self, node, marks, buffer, depth=0):
        if depth > 40:
            text = _text_nodes(node)
            buffer.extend(_inline_text_node(text, marks))
            return
        for child in node.children:
            if isinstance(child, _Text):
                buffer.extend(_inline_text_node(_collapse(child.text), marks))
                continue
            tag = child.tag
            if tag in SKIP_TAGS:
                continue
            if tag in ('strong', 'b'):
                self.inline_children(child, marks + [_mark('bold')], buffer, depth + 1)
            elif tag in ('em', 'i'):
                self.inline_children(child, marks + [_mark('italic')], buffer, depth + 1)
            elif tag == 'code':
                self.inline_children(child, marks + [_mark('code')], buffer, depth + 1)
            elif tag == 'br':
                buffer.append({'type': 'hardBreak'})
            elif tag == 'a':
                self.report['linksToText'] += 1
                self.inline_children(child, marks, buffer, depth + 1)
            elif tag == 'img':
                alt = ''
                for key, value in child.attrs:
                    if key == 'alt':
                        alt = value.strip()
                buffer.extend(_inline_text_node(f'[Изображение{": " + alt if alt else ""}]', marks))
            elif tag in INLINE_TAGS:
                self.inline_children(child, marks, buffer, depth + 1)
            else:
                text = _text_nodes(child)
                if text:
                    buffer.extend(_inline_text_node(text, marks))

    def flow(self, node, out, marks=None, depth=0):
        marks = marks or []
        if depth > 80:
            text = _text_nodes(node)
            if text:
                out.append({'type': 'paragraph', 'content': self.trim(_inline_text_node(_collapse(text), marks))})
            return
        buffer = []

        def flush():
            nodes = self.trim(buffer)
            if any(nd.get('type') == 'text' and nd.get('text', '').strip() for nd in nodes):
                out.append({'type': 'paragraph', 'content': nodes})
            buffer.clear()

        for child in node.children:
            if isinstance(child, _Text):
                buffer.extend(_inline_text_node(_collapse(child.text), marks))
                continue
            tag = child.tag
            if tag in SKIP_TAGS:
                continue
            if tag in HEAD_TAGS or tag == 'head':
                continue
            if tag == 'a':
                self.report['linksToText'] += 1
                self.inline_children(child, marks, buffer, 0)
            elif tag in ('strong', 'b', 'em', 'i', 'code', 'span', 'sub', 'sup', 'u', 's', 'del',
                       'ins', 'mark', 'small', 'big', 'font', 'abbr', 'cite', 'q', 'time', 'kbd',
                       'samp', 'var'):
                self.inline_children(child, marks, buffer, 0)
            elif tag == 'br':
                buffer.append({'type': 'hardBreak'})
            elif tag in ('h1', 'h2', 'h3', 'h4', 'h5', 'h6'):
                flush()
                level = int(tag[1])
                if level > 4:
                    level = 4
                    self.report['downgradedHeadings'] += 1
                temp = []
                self.flow(child, temp, marks, depth + 1)
                inline = []
                for block in temp:
                    if block['type'] == 'paragraph':
                        inline.extend(block.get('content', []))
                    else:
                        text = self.text_of_block(block)
                        if text:
                            inline.extend(_inline_text_node(text, marks))
                inline = self.trim(inline)
                if inline:
                    out.append({'type': 'heading', 'attrs': {'level': level}, 'content': inline})
            elif tag in ('ul', 'ol'):
                flush()
                block = self.list_block(child, ordered=tag == 'ol')
                if block:
                    out.append(block)
            elif tag == 'li':
                flush()
                self.flow(child, out, marks, depth + 1)
            elif tag == 'blockquote':
                flush()
                temp = []
                self.flow(child, temp, marks, depth + 1)
                paragraphs = []
                for block in temp:
                    if block['type'] == 'paragraph':
                        paragraphs.append({'type': 'paragraph', 'content': block.get('content', [])})
                    else:
                        text = self.text_of_block(block)
                        if text:
                            paragraphs.append({'type': 'paragraph', 'content': _inline_text_node(text, marks)})
                if paragraphs:
                    out.append({'type': 'blockquote', 'content': paragraphs})
            elif tag == 'pre':
                flush()
                text = self.raw_text(child)
                if text.strip():
                    out.append({'type': 'codeBlock', 'attrs': {'language': ''},
                                'content': [{'type': 'text', 'text': text}]})
            elif tag == 'table':
                flush()
                self.table_block(child, out, marks)
            elif tag == 'hr':
                flush()
                self.report['horizontalRulesDropped'] += 1
            elif tag == 'img':
                flush()
                out.append(self.image_block(child))
            elif tag in EMBEDDED_TAGS or tag not in KNOWN_TAGS:
                flush()
                out.append(self.unknown_block(child))
            elif tag in ('td', 'th', 'tr', 'li'):
                flush()
                self.flow(child, out, marks, depth + 1)
            else:
                # Containers (p, div, section, figure, form, details, dl, ...) are flattened in flow.
                flush()
                self.flow(child, out, marks, depth + 1)
        flush()

    def raw_text(self, node):
        def walk(current):
            parts = []
            for child in current.children:
                if isinstance(child, _Text):
                    parts.append(child.text)
                elif child.tag not in SKIP_TAGS:
                    parts.append(walk(child))
            return ''.join(parts)
        text = walk(node)
        return text.replace('\r\n', '\n').replace('\r', '\n').strip('\n')

    def text_of_block(self, block):
        kind = block.get('type')
        if kind in ('paragraph', 'heading'):
            return ''.join(n.get('text', '') for n in block.get('content', []) if n.get('type') == 'text')
        if kind == 'list':
            return ' '.join(self.text_of_block(item) for item in block.get('content', []))
        return ''

    def list_block(self, node, ordered):
        items = []
        for child in node.children:
            if not isinstance(child, _Node) or child.tag != 'li':
                continue
            buffer = []
            self.inline_children(child, [], buffer, 0)
            nodes = self.trim(buffer)
            if any(nd.get('type') == 'text' and nd.get('text', '').strip() for nd in nodes):
                items.append({'type': 'listItem',
                              'content': [{'type': 'paragraph', 'content': nodes}]})
            if len(items) >= 300:
                break
        if not items:
            return None
        return {'type': 'orderedList' if ordered else 'bulletList', 'content': items}

    def table_block(self, node, out, marks):
        rows = []

        def collect(current):
            for child in current.children:
                if not isinstance(child, _Node):
                    continue
                if child.tag == 'tr':
                    rows.append(child)
                elif child.tag == 'table':
                    continue
                else:
                    collect(child)

        collect(node)
        made = 0
        for row in rows:
            cells = [c for c in row.children if isinstance(c, _Node) and c.tag in ('td', 'th')]
            values = []
            for cell in cells:
                text = _text_nodes(cell)
                if text:
                    values.append(text)
            if values:
                out.append({'type': 'paragraph',
                            'content': _inline_text_node(' · '.join(values), marks)})
                made += 1
        if made:
            self.report['tablesToText'] += 1
        else:
            self.report['tablesDropped'] += 1

    def image_block(self, node):
        src = ''
        alt = ''
        for key, value in node.attrs:
            if key == 'src':
                src = value.strip()
            elif key == 'alt':
                alt = value.strip()
        external = bool(re.match(r'^(?:https?:)?//', src, re.IGNORECASE))
        detail = ('Внешнее изображение не загружено; сетевой запрос не выполнялся.'
                  if external else 'Изображение не встроено в конспект; исходный файл не загружался.')
        if src:
            detail += f' Адрес: {src[:400]}'
        return {'type': 'unknown', 'attrs': {'originalTag': 'img',
                                             'detail': detail},
                'content': _inline_text_node(alt[:300] or 'Изображение', [])}

    def unknown_block(self, node):
        tag = node.tag
        embedded = tag in EMBEDDED_TAGS
        text = _text_nodes(node)[:1000]
        if embedded:
            detail = 'Встроенный объект сохранён как заглушка; активное содержимое и оформление не перенесены.'
        else:
            detail = 'Неизвестный элемент сохранён как данные; атрибуты и вложенная структура не перенесены.'
        content = _inline_text_node(text, []) if text else []
        return {'type': 'unknown', 'attrs': {'originalTag': tag if TAG_RE.match(tag) else 'unknown',
                                             'detail': detail}, 'content': content}

    def finish(self, root):
        self.title = self.title_of(root)
        self.flow(root, self.blocks, [], 0)
        if not self.blocks:
            self.blocks.append({'type': 'paragraph',
                                'content': _inline_text_node('HTML не содержит поддерживаемого текста.', [])})
        for index, block in enumerate(self.blocks[:MAX_BLOCKS], start=1):
            attrs = block.setdefault('attrs', {})
            attrs['blockId'] = f'b-{index:02d}'
        self.blocks = self.blocks[:MAX_BLOCKS]
        wrapper = normalize_wrapper({'schema_version': 1, 'theme_id': THEME_ID,
                                     'title': self.title, 'doc': {'type': 'doc', 'content': self.blocks},
                                     'evidence': [], 'locked_blocks': []})
        report = self.report
        summary = []
        if report['removedScripts']:
            summary.append(f'Скрипты удалены (не выполняются): {report["removedScripts"]}.')
        if report['removedStyles']:
            summary.append(f'Стили удалены: {report["removedStyles"]}.')
        if report['droppedHandlers']:
            summary.append(f'Встроенные обработчики событий удалены: {report["droppedHandlers"]}.')
        if report['imagesNotLoaded']:
            summary.append(f'Изображения не загружены и заменены заглушками: {report["imagesNotLoaded"]}.')
        if report['embeddedContent']:
            summary.append(f'Встроенные объекты сохранены как заглушки: {report["embeddedContent"]}.')
        if report['unknownBlocks']:
            summary.append(f'Неизвестные элементы сохранены как данные: {len(report["unknownBlocks"])}.')
        if report['linksToText']:
            summary.append(f'Ссылки заменены текстом: {report["linksToText"]}.')
        if report['tablesToText']:
            summary.append(f'Таблицы преобразованы в абзацы: {report["tablesToText"]}.')
        if report['tablesDropped']:
            summary.append(f'Пустые таблицы пропущены: {report["tablesDropped"]}.')
        if report['horizontalRulesDropped']:
            summary.append(f'Горизонтальные линии пропущены: {report["horizontalRulesDropped"]}.')
        if report['downgradedHeadings']:
            summary.append(f'Заголовки h5–h6 понижены до h4: {report["downgradedHeadings"]}.')
        if report['droppedAttributes']:
            summary.append(f'Атрибуты оформления и разметки не перенесены: {report["droppedAttributes"]}.')
        if not summary:
            summary.append('Потерь не обнаружено.')
        report['summary'] = summary
        return wrapper, report


def html_to_note(raw, name=''):
    """Sanitise an HTML document into a note wrapper without running anything."""
    if isinstance(raw, bytes):
        try:
            text = raw.decode('utf-8-sig')
        except UnicodeError:
            raise Problem('Нужен HTML в кодировке UTF-8.')
    elif isinstance(raw, str):
        text = raw
    else:
        raise Problem('Файл HTML повреждён.')
    if not text.strip():
        raise Problem('Файл HTML пуст.')
    if '\0' in text:
        text = text.replace('\0', '')
    parser = _Tree()
    try:
        parser.feed(text)
        parser.close()
    except Problem:
        raise
    except Exception as exc:
        raise Problem('Не удалось разобрать HTML. Проверьте файл.') from exc
    importer = _Import(Path(name).stem if name else 'Конспект')
    importer.scan(parser.root)
    return importer.finish(parser.root)
