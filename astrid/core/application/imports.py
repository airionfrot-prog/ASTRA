"""Explicit, non-destructive import of one named CSV feed."""
import base64
import csv
import hashlib
import io
import json
from core.application.calendar import COLUMNS, apply
from core.domain.lesson import normalize


class Problem(ValueError):
    pass


def read_bytes(encoded):
    try:
        data = base64.b64decode(encoded, validate=True)
    except ValueError:
        raise Problem('Повреждены данные файла.')
    if len(data) > 256 * 1024:
        raise Problem('Размер файла превышает 256 КиБ.')
    return data


def parse(request):
    encoding = request['encoding']
    if encoding not in ('utf-8-sig', 'cp1251'):
        raise Problem('Выберите UTF-8 или Windows-1251.')
    try:
        text = read_bytes(request['data']).decode(encoding)
    except UnicodeError:
        raise Problem('Проверьте кодировку файла.')
    group = request['group'].strip()
    if not 0 < len(group) <= 100:
        raise Problem('Укажите группу.')
    reader = csv.DictReader(io.StringIO(text, newline=''), strict=True)
    rows = {}
    try:
        if reader.fieldnames != 'source_id group subject_id start_local end_local tz room'.split():
            raise Problem('Заголовок CSV не соответствует образцу. Разделитель — запятая.')
        for record in reader:
            if len(rows) >= 500:
                raise Problem('В одном файле допускается до 500 занятий.')
            key = (record.pop('source_id') or '').strip()
            if not key or len(key)>128 or key in rows or None in record or None in record.values():
                raise Problem(f'Строка {reader.line_num} — проверьте уникальный source_id и число полей.')
            if record['group'].strip() != group:
                raise Problem(f'Строка {reader.line_num} относится к другой группе. Импорт остановлен.')
            try:
                rows[key] = normalize(**record)
            except (ValueError, OverflowError):
                raise Problem(f'Строка {reader.line_num} — проверьте предмет, аудиторию и время по Москве.')
    except csv.Error:
        raise Problem(f'Ошибка CSV около строки {reader.line_num}. Проверьте кавычки.')
    return rows


def review(db, request):
    rows = parse(request)
    feed = request['feed'].strip()
    if not 0 < len(feed) <= 80:
        raise Problem('Укажите постоянное название источника.')
    origin = 'csv:' + feed
    group = request['group'].strip()
    existing = db.execute(f"""SELECT external_key,revision,{COLUMNS} FROM occurrences
        WHERE space_id='demo' AND origin=? AND deleted_at IS NULL ORDER BY external_key""", (origin,)).fetchall()
    if any(row[2] != group for row in existing):
        raise Problem('У этого источника другая группа. Выберите другое имя источника.')
    old = {key: tuple(values) for key, _, *values in existing}
    token = hashlib.sha256(json.dumps([origin,group,existing,rows]).encode()).hexdigest()
    changes = []
    unchanged = 0
    for key, values in rows.items():
        before = old.get(key)
        if before == values:
            unchanged += 1
            continue
        kind = 'added' if not before else ('moved' if before[3:5]!=values[3:5] else 'changed')
        changes.append(dict(key=key,kind=kind,before=before[:5] if before else None,after=values[:5]))
    for key, values in old.items():
        if key not in rows:
            changes.append(dict(key=key,kind='missing',before=values[:5],after=None))
    # Every candidate with a time conflict requires an explicit opt-in.
    others = db.execute("""SELECT origin,external_key,start_local,end_local,subject FROM occurrences
        WHERE space_id='demo' AND deleted_at IS NULL""").fetchall()
    candidates = [(origin,k,v[3],v[4],v[1]) for k,v in rows.items()]
    token = hashlib.sha256(json.dumps([token,sorted(others)]).encode()).hexdigest()
    for change in changes:
        if not change['after']:
            continue
        _,name,_,start,end = change['after']
        for src,key,a,b,title in others+candidates:
            if (src,key) == (origin,change['key']):
                continue
            if (a < end and b > start) or (title==name and a[:10]==start[:10] and src==origin and key not in rows):
                change['warning'] = f'Сверьте с «{title}» {a[11:16]}–{b[11:16]}'
                break
    if request['action']=='csv_preview':
        return dict(token=token,changes=changes,unchanged=unchanged,total=len(rows))
    if token != request['token']:
        raise Problem('Расписание изменилось. Повторите сверку.')
    keys = json.loads(request['keys'])
    allowed = {c['key'] for c in changes if c['after']}
    if not isinstance(keys,list) or not keys or not all(isinstance(k,str) and k in allowed for k in keys):
        raise Problem('Выберите изменения из предпросмотра.')
    selected = {k:rows[k] for k in keys}
    counts = apply(db,selected,origin)
    return dict(counts=counts,date=min(v[3][:10] for v in selected.values()))
