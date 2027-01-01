"""Materials: immutable text/HTML originals and canonical note revisions."""
from datetime import datetime, UTC
from html import escape, unescape
from hashlib import sha256
import json
import re
from uuid import uuid4
from core.application.imports import Problem, read_bytes
from core.application.notes import (
    MAX_BYTES, canonical_doc, doc_text, html_to_note, normalize_wrapper, render_export,
    render_fragment,
)


def _open_document(wrapper):
    return normalize_wrapper(wrapper)


def metadata(db, lesson):
    cursor = db.execute("""SELECT t.id,t.kind,t.name,t.revision,t.created_at,t.sha256,t.source_id,
        length(b.content),t.format,b.content
        FROM lesson_texts t JOIN text_blobs b USING(space_id,sha256)
        WHERE t.space_id='demo' AND t.occurrence_id=? AND t.deleted_at IS NULL
        ORDER BY t.created_at DESC, t.revision DESC""", (lesson,))
    items = []
    for row in cursor:
        item_id, kind, name, revision, created, digest, source, size, fmt, content = row
        title = name
        if fmt == 'rich':
            try:
                title = normalize_wrapper(json.loads(content.decode('utf8')))['title']
            except (ValueError, UnicodeError, json.JSONDecodeError):
                title = name
        items.append(dict(id=item_id, kind=kind, name=name, revision=revision, created=created,
                          hash=digest, source=source, size=size, format=fmt, title=title))
    return items


def read(db, lesson, item):
    row = db.execute("""SELECT content,name,revision,sha256,source_id,kind,t.format
        FROM lesson_texts t JOIN text_blobs b USING(space_id,sha256)
        WHERE t.space_id='demo' AND occurrence_id=? AND t.id=? AND t.deleted_at IS NULL""",
        (lesson, item)).fetchone()
    if not row:
        raise Problem('Редакция не найдена в этой паре.')
    data, name, revision, digest, source, kind, fmt = row
    if sha256(data).hexdigest() != digest:
        raise Problem('Контрольная сумма материала не совпадает.')
    result = dict(name=name, revision=revision, hash=digest, source=source, kind=kind, format=fmt,
                  title=name)
    if fmt == 'rich':
        try:
            wrapper = normalize_wrapper(json.loads(data.decode('utf8')))
        except (ValueError, UnicodeError, json.JSONDecodeError) as exc:
            raise Problem('Редакция конспекта повреждена. Откройте предыдущую редакцию.') from exc
        result.update(text=doc_text(wrapper), doc=canonical_doc(wrapper).decode('utf8'),
                      html=render_fragment(wrapper), title=wrapper['title'])
    else:
        result.update(text=data.decode('utf-8-sig'))
    return result


def check_file_name(name, extensions):
    name = name.strip()
    if not name.lower().endswith(extensions) or len(name) > 200 or any(c in name for c in '/\\\0'):
        raise Problem('Выберите файл ' + ' или '.join(extensions) + '.')
    return name


def _last_version(db, lesson, kind, name):
    return db.execute("""SELECT revision,sha256,source_id,id FROM lesson_texts
        WHERE space_id='demo' AND occurrence_id=? AND kind=? AND name=?
        ORDER BY revision DESC LIMIT 1""", (lesson, kind, name)).fetchone()


def save_document(db, lesson, base, source, wrapper):
    """Store a new immutable rich-note revision; nothing is overwritten."""
    wrapper = normalize_wrapper(wrapper)
    data = canonical_doc(wrapper)
    if len(data) > MAX_BYTES:
        raise Problem('Документ превышает 256 КиБ.')
    digest = sha256(data).hexdigest()
    name, kind = 'Конспект', 'note'
    now = datetime.now(UTC).isoformat()
    with db:
        last = _last_version(db, lesson, kind, name)
        if last and (last[1], last[2]) == (digest, source):
            return dict(items=metadata(db, lesson), item=last[3], duplicate=True)
        if base != (last[3] if last else ''):
            raise Problem('Конспект уже изменён. Сохраните черновик отдельно и откройте последнюю редакцию.')
        db.execute("INSERT OR IGNORE INTO text_blobs(space_id,sha256,content) VALUES('demo',?,?)",
                   (digest, data))
        item = str(uuid4())
        db.execute("""INSERT INTO lesson_texts
            (space_id,id,occurrence_id,kind,name,revision,sha256,source_id,created_at,updated_at,
             created_by,format)
            VALUES('demo',?,?,?,?,?,?,?,?,?,'demo','rich')""",
            (item, lesson, kind, name, last[0] + 1 if last else 1, digest, source, now, now))
    return dict(items=metadata(db, lesson), item=item)


def manage(db, folder, request):
    lesson = request['lesson']
    row = db.execute("""SELECT subject,start_local FROM occurrences
        WHERE space_id='demo' AND id=? AND deleted_at IS NULL""", (lesson,)).fetchone()
    if not row:
        raise Problem('Занятие не найдено.')
    action = request['action']
    if action == 'materials':
        return dict(items=metadata(db, lesson))
    if action in ('read_text', 'export_text'):
        item = read(db, lesson, request['item'])
        if action == 'read_text':
            return item
        source = read(db, lesson, item['source']) if item['source'] else None
        if item['format'] == 'rich':
            wrapper = normalize_wrapper(json.loads(item['doc']))
            page = render_export(wrapper, item, row, source)
        else:
            page = export_page(row, item, source)
        output = folder / 'exports'
        output.mkdir(exist_ok=True)
        path = output / f'astrid-{uuid4()}.html'
        with path.open('x', encoding='utf8') as stream:
            stream.write(page)
        return dict(path=str(path))
    if action == 'save_doc':
        try:
            raw = json.loads(request['doc'])
        except (TypeError, ValueError, json.JSONDecodeError) as exc:
            raise Problem('Документ конспекта повреждён.') from exc
        source = request['source'] or None
        if source and read(db, lesson, source)['kind'] != 'source':
            raise Problem('Основанием должен быть исходный файл.')
        return save_document(db, lesson, request['base'], source, raw)
    if action == 'html_preview':
        name = check_file_name(request['name'], ('.html', '.htm'))
        raw = read_bytes(request['data'])
        if not raw:
            raise Problem('Файл HTML пуст.')
        wrapper, report = html_to_note(raw, name)
        return dict(report=report, doc=canonical_doc(wrapper).decode('utf8'),
                    html=render_fragment(wrapper), title=wrapper['title'])
    if action == 'html_import':
        name = check_file_name(request['name'], ('.html', '.htm'))
        raw = read_bytes(request['data'])
        if not raw:
            raise Problem('Файл HTML пуст.')
        wrapper, report = html_to_note(raw, name)
        note_data = canonical_doc(wrapper)
        if len(note_data) > MAX_BYTES:
            raise Problem('Импортированный конспект превышает 256 КиБ.')
        note_digest = sha256(note_data).hexdigest()
        source_digest = sha256(raw).hexdigest()
        now = datetime.now(UTC).isoformat()
        with db:
            last_source = _last_version(db, lesson, 'source', name)
            if last_source and last_source[1] == source_digest:
                source_id = last_source[3]
                source_duplicate = True
            else:
                db.execute("INSERT OR IGNORE INTO text_blobs(space_id,sha256,content) VALUES('demo',?,?)",
                           (source_digest, raw))
                source_id = str(uuid4())
                db.execute("""INSERT INTO lesson_texts
                    (space_id,id,occurrence_id,kind,name,revision,sha256,source_id,created_at,
                     updated_at,created_by,format)
                    VALUES('demo',?,?,'source',?,?,?,NULL,?,?,'demo','html')""",
                    (source_id, lesson, name, last_source[0] + 1 if last_source else 1,
                     source_digest, now, now))
                source_duplicate = False
            last_note = _last_version(db, lesson, 'note', 'Конспект')
            if last_note and (last_note[1], last_note[2]) == (note_digest, source_id):
                note_id = last_note[3]
                note_duplicate = True
            else:
                if request['base'] != (last_note[3] if last_note else ''):
                    raise Problem('Конспект уже изменён. Сохраните черновик отдельно и откройте последнюю редакцию.')
                db.execute("INSERT OR IGNORE INTO text_blobs(space_id,sha256,content) VALUES('demo',?,?)",
                           (note_digest, note_data))
                note_id = str(uuid4())
                db.execute("""INSERT INTO lesson_texts
                    (space_id,id,occurrence_id,kind,name,revision,sha256,source_id,created_at,
                     updated_at,created_by,format)
                    VALUES('demo',?,?,'note','Конспект',?,?,?,?,?,'demo','rich')""",
                    (note_id, lesson, last_note[0] + 1 if last_note else 1, note_digest,
                     source_id, now, now))
                note_duplicate = False
        return dict(items=metadata(db, lesson), item=note_id, duplicate=note_duplicate,
                    report=report, source=source_id, sourceDuplicate=source_duplicate,
                    title=wrapper['title'])
    source = None
    if action == 'attach':
        name = check_file_name(request['name'], ('.txt', '.md'))
        data = read_bytes(request['data'])
        try:
            text = data.decode('utf-8-sig')
        except UnicodeError:
            raise Problem('Нужен текст в UTF-8.')
        kind = 'source'
    else:
        text = request['text'].strip()
        data = text.encode('utf8')
        name, kind = 'Конспект', 'note'
        source = request['source'] or None
        if source and read(db, lesson, source)['kind'] != 'source':
            raise Problem('Основанием должен быть исходный файл.')
    if not text.strip() or '\0' in text or len(data) > MAX_BYTES:
        raise Problem('Допустим непустой текст до 256 КиБ.')
    digest = sha256(data).hexdigest()
    now = datetime.now(UTC).isoformat()
    with db:
        last = _last_version(db, lesson, kind, name)
        if last and last[1:3] == (digest, source):
            return dict(items=metadata(db, lesson), item=last[3], duplicate=True)
        if kind == 'note' and request['base'] != (last[3] if last else ''):
            raise Problem('Конспект уже изменён. Сохраните черновик отдельно и откройте последнюю редакцию.')
        db.execute("INSERT OR IGNORE INTO text_blobs(space_id,sha256,content) VALUES('demo',?,?)",
                   (digest, data))
        item = str(uuid4())
        db.execute("""INSERT INTO lesson_texts
            (space_id,id,occurrence_id,kind,name,revision,sha256,source_id,created_at,updated_at,created_by)
            VALUES('demo',?,?,?,?,?,?,?,?,?,'demo')""",
            (item, lesson, kind, name, last[0] + 1 if last else 1, digest, source, now, now))
    return dict(items=metadata(db, lesson), item=item)


def export_page(lesson, item, source):
    title = escape(item['name'])
    origin = ''
    if source:
        origin = f"""<hr><h2>Основание · {escape(source['name'])} · ред. {source['revision']}</h2>
        <pre>{escape(source['text'])}</pre><small>SHA-256 · {source['hash']}</small>"""
    return f"""<!doctype html><html lang="ru"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
    <title>{title}</title><style>body{{margin:6vw auto;max-width:760px;padding:20px;
    background:#f5f4f1;color:#131315;font:16px/1.6 Arial;overflow-wrap:anywhere}}
    pre{{white-space:pre-wrap;font:inherit}}small{{color:#154ef1;font:12px monospace}}
    hr{{border:0;border-top:1px solid #cecdca;margin-top:3em}}</style>
    <body><small>ASTRID / ДЕМО · {escape(lesson[0])} · {escape(lesson[1][:16])} МСК</small>
    <h1>{title} · ред. {item['revision']}</h1><pre>{escape(item['text'])}</pre>
    <small>SHA-256 · {item['hash']}</small>{origin}</body></html>"""


def _plain_html(raw):
    text = unescape(re.sub(r'<[^>]*>', ' ', raw))
    return re.sub(r'\s+', ' ', text).strip()


def search(db, query):
    """Match literal text in local revisions, including short words and punctuation."""
    query = query.strip().casefold()
    if len(query) > 200:
        raise Problem('Укажите не более 200 символов.')
    sql = """SELECT o.id,o.start_local,o.subject,t.id,t.name,t.revision,t.format,b.content
        FROM lesson_texts t JOIN text_blobs b ON (b.space_id,b.sha256)=(t.space_id,t.sha256)
        JOIN occurrences o ON (o.space_id,o.id)=(t.space_id,t.occurrence_id)
        WHERE t.space_id='demo' AND t.deleted_at IS NULL AND o.deleted_at IS NULL"""
    args = ()
    if len(query) >= 3 and db.execute("SELECT 1 FROM sqlite_master WHERE name='material_fts'").fetchone():
        db.create_function('fold', 1, str.casefold)
        sql += """ AND (b.rowid IN (SELECT rowid FROM material_fts WHERE material_fts MATCH ?)
            OR instr(fold(t.name),?) OR instr(fold(o.subject),?))"""
        args = ('"' + query.replace('"', '""') + '"', query, query)
    rows = db.execute(sql + ' ORDER BY t.created_at DESC', args)
    hits = []
    for lesson, start, subject, item, name, revision, fmt, content in rows:
        raw = content.decode('utf-8-sig', errors='replace')
        note_title = ''
        if fmt == 'rich':
            try:
                wrapper = normalize_wrapper(json.loads(raw))
                text = doc_text(wrapper)
                note_title = wrapper['title'] or ''
            except (ValueError, json.JSONDecodeError):
                text = ''
        elif fmt == 'html':
            text = _plain_html(raw)
        else:
            text = raw
        pos = text.casefold().find(query)
        if pos < 0 and query not in name.casefold() and query not in subject.casefold() \
                and query not in note_title.casefold():
            continue
        pos = max(0, pos)
        hits.append(dict(lesson=lesson, date=start[:10], title=subject, item=item, name=name,
                         revision=revision, format=fmt, note_title=note_title,
                         snippet=text[max(0, pos - 40):pos + len(query) + 60]))
        if len(hits) == 50:
            break
    return dict(hits=hits)
