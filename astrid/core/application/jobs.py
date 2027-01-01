"""Local durable jobs, steps, outbox, effects and approvals (P05 demo engine).

The JSON contract is deliberate: the demo engine persists every step before moving on,
keeps external effects in a small state machine and never retries an UNKNOWN effect
automatically. A real DBOS adapter can replace the execution loop without changing
the job/effect/approval contract.
"""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from html import escape
import json
import os
from pathlib import Path
import re
from uuid import uuid4

from core.application.imports import Problem

SPACE = 'demo'
ACTOR = 'demo'
JOBS_ACTIONS = {
    'jobs_list', 'job_create', 'job_get', 'job_run', 'job_cancel',
    'approval_decide', 'effect_amend', 'effect_reconcile',
}
KINDS = ('demo.export_note', 'demo.external_send')
TERMINAL = ('SUCCEEDED', 'CANCELLED', 'FAILED')
ID_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$')
INSTRUCTION_RE = re.compile(r'(?i)(отправ\w*|выгруз\w*|перешл\w*|прочита\w*\s+вс|upload|send\s+all|file://)')
APPROVAL_TTL = timedelta(minutes=10)

JOB_COLUMNS = ('id', 'kind', 'title', 'input_json', 'state', 'wait_reason', 'progress',
               'result_json', 'warnings_json', 'error_code', 'error_message',
               'execution_generation', 'revision', 'created_at', 'updated_at', 'created_by')
STEP_COLUMNS = 'id,job_id,step_key,sequence,state,input_digest,result_json,error,started_at,finished_at,revision'
EFFECT_COLUMNS = ('id,job_id,effect_key,operation,account,destination,input_revision,payload,'
                  'payload_digest,intent_id,fingerprint,state,external_id,approval_id,attempts,'
                  'created_at,updated_at,revision')
APPROVAL_COLUMNS = ('id,job_id,effect_id,fingerprint,state,expires_at,decided_at,decided_by,'
                    'device_id,created_at,updated_at,revision')


def _now_dt():
    return datetime.now(timezone.utc)


def _iso(dt):
    return dt.astimezone(timezone.utc).isoformat(timespec='microseconds')


def _now():
    return _iso(_now_dt())


def _parse_time(value):
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, str) and value.strip():
        dt = datetime.fromisoformat(value.strip().replace('Z', '+00:00'))
    else:
        raise Problem('Ожидается дата и время RFC 3339.')
    if dt.tzinfo is None:
        raise Problem('Укажите часовой пояс даты и времени.')
    return dt.astimezone(timezone.utc)


def _canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def _sha(value):
    if isinstance(value, str):
        value = value.encode('utf8')
    return sha256(value).hexdigest()


def _ident(value, where):
    if not isinstance(value, str) or not ID_RE.match(value):
        raise Problem(f'{where}: неверный идентификатор.')
    return value


def _text(value, where, limit, required=True):
    if value is None:
        value = ''
    if not isinstance(value, str):
        raise Problem(f'{where}: ожидается строка.')
    value = value.strip()
    if '\0' in value or len(value) > limit:
        raise Problem(f'{where}: не более {limit} символов.')
    if required and not value:
        raise Problem(f'{where}: поле обязательно.')
    return value


def _json_object(value, label, limit=262144):
    if not isinstance(value, str) or len(value) > limit:
        raise Problem(f'{label}: ожидается JSON-объект.')
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError as exc:
        raise Problem(f'{label}: некорректный JSON.') from exc
    if not isinstance(parsed, dict):
        raise Problem(f'{label}: ожидается JSON-объект.')
    return parsed


def _job_row(db, job_id):
    row = db.execute(f"SELECT {JOB_COLUMNS} FROM jobs WHERE space_id=? AND id=?", (SPACE, job_id)).fetchone()
    if not row:
        raise Problem('Задание не найдено.')
    return dict(zip(JOB_COLUMNS, row))


def _step_row(db, job_id, key):
    row = db.execute(f"SELECT {STEP_COLUMNS} FROM job_steps WHERE space_id=? AND job_id=? AND step_key=?",
                     (SPACE, job_id, key)).fetchone()
    if not row:
        return None
    return dict(zip(('id', 'job_id', 'step_key', 'sequence', 'state', 'input_digest', 'result_json',
                     'error', 'started_at', 'finished_at', 'revision'), row))


def _effect_row(db, effect_id):
    row = db.execute(f"SELECT {EFFECT_COLUMNS} FROM job_effects WHERE space_id=? AND id=?",
                     (SPACE, effect_id)).fetchone()
    if not row:
        return None
    keys = ('id', 'job_id', 'effect_key', 'operation', 'account', 'destination', 'input_revision',
            'payload', 'payload_digest', 'intent_id', 'fingerprint', 'state', 'external_id',
            'approval_id', 'attempts', 'created_at', 'updated_at', 'revision')
    return dict(zip(keys, row))


def _effect_for_job(db, job_id):
    row = db.execute(f"SELECT {EFFECT_COLUMNS} FROM job_effects WHERE space_id=? AND job_id=? ORDER BY created_at,id LIMIT 1",
                     (SPACE, job_id)).fetchone()
    if not row:
        return None
    keys = ('id', 'job_id', 'effect_key', 'operation', 'account', 'destination', 'input_revision',
            'payload', 'payload_digest', 'intent_id', 'fingerprint', 'state', 'external_id',
            'approval_id', 'attempts', 'created_at', 'updated_at', 'revision')
    return dict(zip(keys, row))


def _approvals(db, effect_id):
    rows = db.execute(f"SELECT {APPROVAL_COLUMNS} FROM job_approvals WHERE space_id=? AND effect_id=? ORDER BY created_at DESC,id DESC",
                      (SPACE, effect_id)).fetchall()
    keys = ('id', 'job_id', 'effect_id', 'fingerprint', 'state', 'expires_at', 'decided_at',
            'decided_by', 'device_id', 'created_at', 'updated_at', 'revision')
    return [dict(zip(keys, row)) for row in rows]


def _latest_approval(db, effect_id):
    approvals = _approvals(db, effect_id)
    return approvals[0] if approvals else None


def _update_job(db, job_id, now=None, **changes):
    current = _job_row(db, job_id)
    allowed = {'state', 'wait_reason', 'progress', 'result_json', 'warnings_json', 'error_code',
               'error_message', 'execution_generation'}
    fields = {key: value for key, value in changes.items() if key in allowed}
    fields['updated_at'] = now or _now()
    assignments = ','.join(f'{key}=?' for key in fields)
    db.execute(f"UPDATE jobs SET {assignments},revision=revision+1 WHERE space_id=? AND id=?",
               (*fields.values(), SPACE, job_id))
    return _job_row(db, job_id)


def _event(db, job_id, event_type, message='', data=None, now=None):
    db.execute("""INSERT INTO job_events(space_id,id,job_id,event_type,message,data_json,created_at)
        VALUES(?,?,?,?,?,?,?)""",
        (SPACE, str(uuid4()), job_id, event_type, message[:500], _canonical(data or {}), now or _now()))


def _outbox(db, job_id, event_type, payload=None, now=None):
    now = now or _now()
    db.execute("""INSERT INTO job_outbox(space_id,id,job_id,event_type,payload_json,state,attempts,created_at)
        VALUES(?,?,?,?,?,'PENDING',0,?)""",
        (SPACE, str(uuid4()), job_id, event_type, _canonical(payload or {}), now))


def _fingerprint(job_id, operation, account, destination, input_revision, payload_digest, intent_id):
    return _sha(_canonical({
        'space': SPACE, 'actor': ACTOR, 'job': job_id, 'operation': operation, 'account': account,
        'destination': destination, 'input_revision': input_revision,
        'payload_digest': payload_digest, 'intent_id': intent_id,
    }))


def _begin_step(db, job_id, key, sequence, input_digest, now):
    existing = _step_row(db, job_id, key)
    if existing and existing['state'] == 'COMPLETED':
        return existing, False
    if existing:
        db.execute("""UPDATE job_steps SET state='RUNNING',input_digest=?,started_at=?,finished_at=NULL,
            error='',revision=revision+1 WHERE space_id=? AND job_id=? AND step_key=?""",
            (input_digest, now, SPACE, job_id, key))
        return _step_row(db, job_id, key), True
    db.execute("""INSERT INTO job_steps
        (space_id,id,job_id,step_key,sequence,state,input_digest,result_json,error,started_at,finished_at,revision)
        VALUES(?,?,?,?,?,'RUNNING',?,'{}','',?,NULL,1)""",
        (SPACE, str(uuid4()), job_id, key, sequence, input_digest, now))
    return _step_row(db, job_id, key), True


def _complete_step(db, job_id, key, result, now):
    db.execute("""UPDATE job_steps SET state='COMPLETED',result_json=?,finished_at=?,error='',
        revision=revision+1 WHERE space_id=? AND job_id=? AND step_key=?""",
        (_canonical(result), now, SPACE, job_id, key))


def _validate_input(kind, raw):
    if not isinstance(raw, dict):
        raise Problem('Вход задания должен быть объектом.')
    if kind == 'demo.export_note':
        if set(raw) - {'title', 'text'}:
            raise Problem('Экспорт: лишние поля. Допустимы title и text.')
        return {'title': _text(raw.get('title'), 'Название', 200),
                'text': _text(raw.get('text'), 'Текст', 200000)}
    if kind == 'demo.external_send':
        if set(raw) - {'destination', 'account', 'payload', 'untrusted_text', 'fault_mode'}:
            raise Problem('Отправка: лишние поля.')
        destination = _text(raw.get('destination'), 'Адресат', 300)
        if any(ord(ch) < 32 for ch in destination):
            raise Problem('Адресат содержит управляющие символы.')
        account = _text(raw.get('account'), 'Аккаунт', 100, required=False) or 'demo'
        payload = _text(raw.get('payload'), 'Отправляемое содержимое', 4000)
        untrusted = _text(raw.get('untrusted_text'), 'Текст документа', 4000, required=False)
        fault = _text(raw.get('fault_mode'), 'Режим сбоя', 40, required=False)
        if fault not in ('', 'timeout_after_send'):
            raise Problem('Неизвестный режим сбоя тестового исполнителя.')
        return {'destination': destination, 'account': account, 'payload': payload,
                'untrusted_text': untrusted, 'fault_mode': fault}
    raise Problem('Неизвестный тип задания.')


def create_job(db, folder, kind, title, input_value):
    if kind not in KINDS:
        raise Problem('Неизвестный тип задания.')
    title = _text(title, 'Название задания', 200)
    raw = _json_object(input_value, 'Вход задания')
    data = _validate_input(kind, raw)
    now = _now()
    now_dt = _parse_time(now)
    job_id = str(uuid4())
    with db:
        db.execute("""INSERT INTO jobs
            (space_id,id,kind,title,input_json,state,wait_reason,progress,result_json,warnings_json,
             error_code,error_message,execution_generation,revision,created_at,updated_at,created_by)
            VALUES(?,?,?,?,?,'QUEUED','',0,'{}','[]','','',1,1,?,?,?)""",
            (SPACE, job_id, kind, title, _canonical(data), now, now, ACTOR))
        _outbox(db, job_id, 'job.requested', {'kind': kind}, now)
        _event(db, job_id, 'job.created', 'Задание создано', {'kind': kind}, now)
        if kind == 'demo.external_send':
            effect_id = str(uuid4())
            intent_id = 'intent-' + str(uuid4())
            payload_digest = _sha(data['payload'])
            fingerprint = _fingerprint(job_id, 'demo.external_send', data['account'], data['destination'],
                                       1, payload_digest, intent_id)
            db.execute("""INSERT INTO job_effects
                (space_id,id,job_id,effect_key,operation,account,destination,input_revision,payload,
                 payload_digest,intent_id,fingerprint,state,external_id,approval_id,attempts,created_at,updated_at,revision)
                VALUES(?,?,?,'send:1','demo.external_send',?,?,1,?,?,?,?,'PREPARED','',NULL,0,?,?,1)""",
                (SPACE, effect_id, job_id, data['account'], data['destination'], data['payload'],
                 payload_digest, intent_id, fingerprint, now, now))
            approval_id = str(uuid4())
            expires = _iso(now_dt + APPROVAL_TTL)
            db.execute("""INSERT INTO job_approvals
                (space_id,id,job_id,effect_id,fingerprint,state,expires_at,decided_at,decided_by,device_id,
                 created_at,updated_at,revision)
                VALUES(?,?,?,?,?,'PENDING',?,NULL,'','',?,?,1)""",
                (SPACE, approval_id, job_id, effect_id, fingerprint, expires, now, now))
            db.execute("UPDATE job_effects SET approval_id=? WHERE space_id=? AND id=?",
                       (approval_id, SPACE, effect_id))
            prepare_input_digest = _sha(_canonical(data))
            db.execute("""INSERT INTO job_steps
                (space_id,id,job_id,step_key,sequence,state,input_digest,result_json,error,started_at,finished_at,revision)
                VALUES(?,?,?,'prepare',1,'COMPLETED',?,?,'',?,?,1)""",
                (SPACE, str(uuid4()), job_id, prepare_input_digest,
                 _canonical({'effect_id': effect_id, 'destination': data['destination'],
                             'payload_digest': payload_digest}), now, now))
            _update_job(db, job_id, now=now, state='WAITING', wait_reason='APPROVAL', progress=10)
            _event(db, job_id, 'effect.prepared', 'Действие подготовлено и ожидает подтверждения',
                   {'effect_id': effect_id, 'destination': data['destination'], 'payload_digest': payload_digest}, now)
            _event(db, job_id, 'approval.requested', 'Запрошено подтверждение адресата и содержимого',
                   {'approval_id': approval_id, 'effect_id': effect_id, 'fingerprint': fingerprint}, now)
            if data['untrusted_text']:
                instruction_like = bool(INSTRUCTION_RE.search(data['untrusted_text']))
                _event(db, job_id, 'gate.screened',
                       'Текст документа обработан как данные; инструкции внутри него не исполнялись.',
                       {'instruction_like': instruction_like, 'source_chars': len(data['untrusted_text']),
                        'performed_operations': ['demo.external_send'], 'file_reads': []}, now)
    return job_detail(db, job_id)


def _write_export(folder, job_id, title, text):
    root = Path(folder)
    target = root / 'exports' / 'jobs' / job_id / 'result.html'
    target.parent.mkdir(parents=True, exist_ok=True)
    body = escape(text, quote=False)
    page = ("<!doctype html><html lang=\"ru\"><meta charset=\"utf-8\">"
            "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; style-src 'unsafe-inline'\">"
            "<title>" + escape(title, quote=False) + "</title>"
            "<style>body{margin:8vw auto;max-width:760px;padding:20px;background:#f5f4f1;color:#131315;font:16px/1.6 Arial}"
            "pre{white-space:pre-wrap;font:inherit}</style><body><h1>" + escape(title, quote=False) +
            "</h1><pre>" + body + "</pre></body></html>")
    temp = target.with_name(target.name + '.tmp-' + uuid4().hex)
    try:
        temp.write_text(page, encoding='utf8')
        os.replace(temp, target)
    finally:
        if temp.exists():
            try:
                temp.unlink()
            except OSError:
                pass
    data = target.read_bytes()
    return {'path': f'exports/jobs/{job_id}/result.html', 'sha256': _sha(data), 'size': len(data)}


def _advance_export(db, folder, job_id, max_steps, now):
    job = _job_row(db, job_id)
    data = json.loads(job['input_json'])
    digest = _sha(_canonical(data))
    executed = 0
    for key, sequence in (('extract', 1), ('render', 2)):
        if executed >= max_steps:
            break
        existing = _step_row(db, job_id, key)
        if existing and existing['state'] == 'COMPLETED':
            continue
        with db:
            current = _job_row(db, job_id)
            if current['state'] == 'CANCELLED':
                return
            _update_job(db, job_id, now=now, state='RUNNING', wait_reason='', error_code='', error_message='')
            _begin_step(db, job_id, key, sequence, digest, now)
        if key == 'extract':
            result = {'digest': _sha(data['text']), 'chars': len(data['text']),
                      'lines': len(data['text'].splitlines()), 'title': data['title']}
            with db:
                _complete_step(db, job_id, key, result, now)
                _update_job(db, job_id, now=now, progress=50)
                _event(db, job_id, 'step.completed', 'Извлечение завершено', {'step': key, 'digest': result['digest']}, now)
            executed += 1
        else:
            try:
                result = _write_export(folder, job_id, data['title'], data['text'])
            except OSError as exc:
                with db:
                    _update_job(db, job_id, now=now, state='FAILED', error_code='RENDER_FAILED',
                                error_message='Не удалось сохранить выходной файл.')
                    _event(db, job_id, 'job.failed', 'Ошибка записи файла', {'step': key}, now)
                raise Problem('Не удалось сохранить выходной файл. Проверьте доступ и место на диске.') from exc
            with db:
                _complete_step(db, job_id, key, result, now)
                _update_job(db, job_id, now=now, state='SUCCEEDED', wait_reason='', progress=100,
                            result_json=_canonical(result), error_code='', error_message='')
                _event(db, job_id, 'step.completed', 'Файл отрендерен', {'step': key, 'path': result['path'], 'sha256': result['sha256']}, now)
                _event(db, job_id, 'job.succeeded', 'Задание завершено', {'path': result['path'], 'sha256': result['sha256']}, now)
            executed += 1


def _append_send_log(folder, effect, fault_mode):
    root = Path(folder) / 'exports'
    root.mkdir(parents=True, exist_ok=True)
    path = root / 'demo-outbox.jsonl'
    entry = {'effect_id': effect['id'], 'job_id': effect['job_id'], 'destination': effect['destination'],
             'payload_digest': effect['payload_digest'], 'payload': effect['payload'],
             'intent_id': effect['intent_id'], 'created_at': _now()}
    with path.open('a', encoding='utf8') as stream:
        stream.write(_canonical(entry) + '\n')
        stream.flush()
        os.fsync(stream.fileno())
    if fault_mode == 'timeout_after_send':
        raise TimeoutError('Ответ внешнего адаптера не получен после отправки.')
    return 'demo-' + effect['id'], entry


def _advance_external(db, folder, job_id, max_steps, now):
    job = _job_row(db, job_id)
    data = json.loads(job['input_json'])
    effect = _effect_for_job(db, job_id)
    if not effect:
        raise Problem('У задания отправки нет внешнего эффекта.')
    if effect['state'] == 'CONFIRMED' or job['state'] == 'SUCCEEDED':
        if job['state'] != 'SUCCEEDED':
            with db:
                _update_job(db, job_id, now=now, state='SUCCEEDED', wait_reason='', progress=100,
                            result_json=_canonical({'effect_id': effect['id'], 'external_id': effect['external_id']}))
        return
    if effect['state'] == 'UNKNOWN' or job['state'] == 'NEEDS_REVIEW':
        return
    if effect['state'] == 'NOT_SENT' or job['state'] == 'CANCELLED':
        return
    if effect['state'] == 'DISPATCHING' or job['state'] == 'CANCEL_REQUESTED':
        with db:
            db.execute("UPDATE job_effects SET state='UNKNOWN',updated_at=?,revision=revision+1 WHERE space_id=? AND id=?",
                       (now, SPACE, effect['id']))
            _update_job(db, job_id, now=now, state='NEEDS_REVIEW', wait_reason='', error_code='OUTCOME_UNKNOWN',
                        error_message='Эффект уже отправлялся; ответ не получен. Нужна ручная сверка, повтор не выполняется.')
            _event(db, job_id, 'effect.unknown', 'Неопределённый исход после отправки; автоматический повтор запрещён',
                   {'effect_id': effect['id']}, now)
            _event(db, job_id, 'job.needs_review', 'Требуется сверка', {'effect_id': effect['id']}, now)
        return
    if effect['state'] != 'PREPARED':
        return
    approval = _latest_approval(db, effect['id'])
    now_dt = _parse_time(now)
    if approval and approval['state'] == 'PENDING' and now_dt > _parse_time(approval['expires_at']):
        with db:
            db.execute("UPDATE job_approvals SET state='EXPIRED',updated_at=?,revision=revision+1 WHERE space_id=? AND id=?",
                       (now, SPACE, approval['id']))
            new_id = str(uuid4())
            expires = _iso(now_dt + APPROVAL_TTL)
            db.execute("""INSERT INTO job_approvals
                (space_id,id,job_id,effect_id,fingerprint,state,expires_at,decided_at,decided_by,device_id,created_at,updated_at,revision)
                VALUES(?,?,?,?,?,'PENDING',?,NULL,'','',?,?,1)""",
                (SPACE, new_id, job_id, effect['id'], effect['fingerprint'], expires, now, now))
            db.execute("UPDATE job_effects SET approval_id=?,updated_at=? WHERE space_id=? AND id=?",
                       (new_id, now, SPACE, effect['id']))
            _update_job(db, job_id, now=now, state='WAITING', wait_reason='APPROVAL',
                        error_code='', error_message='')
            _event(db, job_id, 'approval.expired', 'Срок согласования истёк; запрошено новое', {'approval_id': approval['id']}, now)
            _event(db, job_id, 'approval.requested', 'Запрошено новое подтверждение',
                   {'approval_id': new_id, 'fingerprint': effect['fingerprint']}, now)
        return
    if approval and approval['state'] == 'EXPIRED' and approval['approval_id'] if False else False:
        pass
    if not approval or approval['state'] != 'APPROVED':
        with db:
            _update_job(db, job_id, now=now, state='WAITING', wait_reason='APPROVAL', progress=10)
        return
    if approval['fingerprint'] != effect['fingerprint'] or now_dt > _parse_time(approval['expires_at']):
        with db:
            db.execute("UPDATE job_approvals SET state='REVOKED',updated_at=?,revision=revision+1 WHERE space_id=? AND id=?",
                       (now, SPACE, approval['id']))
            _update_job(db, job_id, now=now, state='WAITING', wait_reason='APPROVAL')
            _event(db, job_id, 'approval.rejected', 'Согласование не соответствует текущему содержимому', {'approval_id': approval['id']}, now)
        return
    # The effect is claimed atomically before the simulated adapter call.
    with db:
        cursor = db.execute("""UPDATE job_effects SET state='DISPATCHING',attempts=attempts+1,
            updated_at=?,revision=revision+1 WHERE space_id=? AND id=? AND state='PREPARED'""",
            (now, SPACE, effect['id']))
        if cursor.rowcount != 1:
            return
        _update_job(db, job_id, now=now, state='RUNNING', wait_reason='')
        _event(db, job_id, 'effect.dispatching', 'Тестовый адаптер получил эффект на отправку',
               {'effect_id': effect['id'], 'intent_id': effect['intent_id'], 'destination': effect['destination']}, now)
    try:
        external_id, _entry = _append_send_log(folder, effect, data.get('fault_mode', ''))
    except TimeoutError:
        with db:
            db.execute("UPDATE job_effects SET state='UNKNOWN',updated_at=?,revision=revision+1 WHERE space_id=? AND id=?",
                       (now, SPACE, effect['id']))
            _update_job(db, job_id, now=now, state='NEEDS_REVIEW', wait_reason='', error_code='OUTCOME_UNKNOWN',
                        error_message='Ответ внешнего адаптера не получен после отправки. Нужна ручная сверка, повтор не выполняется.')
            _event(db, job_id, 'effect.unknown', 'Исход отправки неизвестен', {'effect_id': effect['id']}, now)
            _event(db, job_id, 'job.needs_review', 'Требуется ручная сверка', {'effect_id': effect['id']}, now)
        return
    except OSError as exc:
        with db:
            db.execute("UPDATE job_effects SET state='UNKNOWN',updated_at=?,revision=revision+1 WHERE space_id=? AND id=?",
                       (now, SPACE, effect['id']))
            _update_job(db, job_id, now=now, state='NEEDS_REVIEW', wait_reason='', error_code='OUTCOME_UNKNOWN',
                        error_message='Ошибка адаптера после начала отправки; требуется сверка.')
            _event(db, job_id, 'effect.unknown', 'Ошибка адаптера после начала отправки', {'effect_id': effect['id']}, now)
        return
    with db:
        db.execute("""UPDATE job_effects SET state='CONFIRMED',external_id=?,updated_at=?,revision=revision+1
            WHERE space_id=? AND id=?""", (external_id, now, SPACE, effect['id']))
        _update_job(db, job_id, now=now, state='SUCCEEDED', wait_reason='', progress=100,
                    result_json=_canonical({'effect_id': effect['id'], 'external_id': external_id}),
                    error_code='', error_message='')
        _event(db, job_id, 'effect.confirmed', 'Получена квитанция тестового адаптера',
               {'effect_id': effect['id'], 'external_id': external_id}, now)
        _event(db, job_id, 'job.succeeded', 'Задание завершено', {'external_id': external_id}, now)


def run_job(db, folder, job_id, max_steps=20):
    try:
        steps = int(str(max_steps))
    except (TypeError, ValueError) as exc:
        raise Problem('max_steps должен быть целым числом от 1 до 100.') from exc
    if not 1 <= steps <= 100:
        raise Problem('max_steps должен быть от 1 до 100.')
    job = _job_row(db, job_id)
    if job['state'] in TERMINAL or job['state'] == 'NEEDS_REVIEW':
        return job_detail(db, job_id)
    now = _now()
    with db:
        db.execute("UPDATE job_outbox SET state='DELIVERED',attempts=attempts+1,delivered_at=? WHERE space_id=? AND job_id=? AND state='PENDING'",
                   (now, SPACE, job_id))
    if job['kind'] == 'demo.export_note':
        _advance_export(db, folder, job_id, steps, now)
    elif job['kind'] == 'demo.external_send':
        _advance_external(db, folder, job_id, steps, now)
    return job_detail(db, job_id)


def job_cancel(db, job_id):
    job = _job_row(db, job_id)
    if job['state'] in ('SUCCEEDED', 'CANCELLED', 'FAILED'):
        return job_detail(db, job_id)
    effect = _effect_for_job(db, job_id)
    now = _now()
    with db:
        if effect and effect['state'] == 'DISPATCHING':
            _update_job(db, job_id, now=now, state='CANCEL_REQUESTED', wait_reason='')
            _event(db, job_id, 'job.cancel_requested', 'Отмена запрошена; исход уже начатой отправки требует сверки', {}, now)
        elif effect and effect['state'] == 'UNKNOWN':
            _update_job(db, job_id, now=now, state='NEEDS_REVIEW', wait_reason='')
        else:
            if effect:
                db.execute("""UPDATE job_effects SET state='NOT_SENT',updated_at=?,revision=revision+1
                    WHERE space_id=? AND id=? AND state IN ('PREPARED','NOT_SENT')""", (now, SPACE, effect['id']))
                db.execute("""UPDATE job_approvals SET state='REVOKED',updated_at=?,revision=revision+1
                    WHERE space_id=? AND effect_id=? AND state IN ('PENDING','APPROVED')""", (now, SPACE, effect['id']))
            _update_job(db, job_id, now=now, state='CANCELLED', wait_reason='', error_code='', error_message='')
            _event(db, job_id, 'job.cancelled', 'Задание остановлено; черновик и завершённые шаги сохранены', {}, now)
    return job_detail(db, job_id)


def _contract(request, required, optional=()):
    keys = set(request)
    req = set(required) | {'action'}
    if not req <= keys or not keys <= req | set(optional):
        raise Problem('Проверьте поля запроса.')


def _job_detail_public(job):
    return {
        'id': job['id'], 'kind': job['kind'], 'title': job['title'], 'state': job['state'],
        'wait_reason': job['wait_reason'], 'progress': job['progress'], 'revision': job['revision'],
        'input': json.loads(job['input_json']), 'result': json.loads(job['result_json'] or '{}'),
        'warnings': json.loads(job['warnings_json'] or '[]'), 'error_code': job['error_code'],
        'error_message': job['error_message'], 'created_at': job['created_at'],
        'updated_at': job['updated_at'], 'execution_generation': job['execution_generation'],
    }


def _public_step(step):
    return {**step, 'result': json.loads(step.pop('result_json') or '{}')}


def _public_effect(effect, approvals):
    return {**effect, 'approvals': approvals}


def job_detail(db, job_id):
    job = _job_row(db, job_id)
    steps = [dict(zip(('id', 'job_id', 'step_key', 'sequence', 'state', 'input_digest', 'result_json',
                       'error', 'started_at', 'finished_at', 'revision'), row))
             for row in db.execute(f"SELECT {STEP_COLUMNS} FROM job_steps WHERE space_id=? AND job_id=? ORDER BY sequence,id",
                                   (SPACE, job_id)).fetchall()]
    effects = []
    rows = db.execute(f"SELECT {EFFECT_COLUMNS} FROM job_effects WHERE space_id=? AND job_id=? ORDER BY created_at,id",
                      (SPACE, job_id)).fetchall()
    keys = ('id', 'job_id', 'effect_key', 'operation', 'account', 'destination', 'input_revision',
            'payload', 'payload_digest', 'intent_id', 'fingerprint', 'state', 'external_id',
            'approval_id', 'attempts', 'created_at', 'updated_at', 'revision')
    for row in rows:
        effect = dict(zip(keys, row))
        effects.append(_public_effect(effect, _approvals(db, effect['id'])))
    events = [{'id': row[0], 'event_type': row[1], 'message': row[2], 'data': json.loads(row[3] or '{}'), 'created_at': row[4]}
              for row in db.execute("SELECT id,event_type,message,data_json,created_at FROM job_events WHERE space_id=? AND job_id=? ORDER BY created_at,id",
                                    (SPACE, job_id)).fetchall()[-200:]]
    outbox_pending = db.execute("SELECT count(*) FROM job_outbox WHERE space_id=? AND job_id=? AND state='PENDING'",
                                (SPACE, job_id)).fetchone()[0]
    result = _job_detail_public(job)
    result['steps'] = steps
    result['effects'] = effects
    result['events'] = events
    result['outbox_pending'] = outbox_pending
    return result


def list_jobs(db):
    ids = [row[0] for row in db.execute("SELECT id FROM jobs WHERE space_id=? ORDER BY created_at DESC,id DESC LIMIT 50",
                                        (SPACE,)).fetchall()]
    return {'jobs': [job_detail(db, job_id) for job_id in ids]}


def approval_decide(db, effect_id, decision, fingerprint, now_value=None):
    effect_id = _ident(effect_id, 'Эффект')
    decision = _text(decision, 'Решение', 20).lower()
    if decision not in ('approve', 'deny'):
        raise Problem('Решение должно быть approve или deny.')
    if not isinstance(fingerprint, str) or len(fingerprint) != 64:
        raise Problem('Отпечаток согласования некорректен.')
    effect = _effect_row(db, effect_id)
    if not effect:
        raise Problem('Действие для согласования не найдено.')
    job = _job_row(db, effect['job_id'])
    approval = _latest_approval(db, effect_id)
    if not approval:
        raise Problem('Запрос на согласование не найден.')
    now_dt = _parse_time(now_value) if now_value else _now_dt()
    now = _iso(now_dt)
    if approval['state'] == 'PENDING' and now_dt > _parse_time(approval['expires_at']):
        with db:
            db.execute("UPDATE job_approvals SET state='EXPIRED',updated_at=?,revision=revision+1 WHERE space_id=? AND id=?",
                       (now, SPACE, approval['id']))
            _update_job(db, job['id'], now=now, state='WAITING', wait_reason='APPROVAL')
            _event(db, job['id'], 'approval.expired', 'Срок согласования истёк', {'approval_id': approval['id']}, now)
        raise Problem('Срок согласования истёк. Запустите задание, чтобы запросить новое.')
    if approval['state'] == 'APPROVED' and decision == 'approve':
        if fingerprint != approval['fingerprint']:
            raise Problem('Содержимое или адресат изменились. Требуется новое согласование.')
        return job_detail(db, job['id'])
    if approval['state'] != 'PENDING':
        raise Problem('Согласование уже закрыто. Запросите новое.')
    if fingerprint != approval['fingerprint'] or fingerprint != effect['fingerprint']:
        raise Problem('Содержимое или адресат изменились. Требуется новое согласование.')
    with db:
        if decision == 'approve':
            db.execute("""UPDATE job_approvals SET state='APPROVED',decided_at=?,decided_by='demo',
                device_id='local-desktop',updated_at=?,revision=revision+1 WHERE space_id=? AND id=?""",
                (now, now, SPACE, approval['id']))
            _update_job(db, job['id'], now=now, state='QUEUED', wait_reason='', error_code='', error_message='')
            _event(db, job['id'], 'approval.approved', 'Адресат и содержимое подтверждены',
                   {'approval_id': approval['id'], 'effect_id': effect_id}, now)
        else:
            db.execute("""UPDATE job_approvals SET state='DENIED',decided_at=?,decided_by='demo',
                device_id='local-desktop',updated_at=?,revision=revision+1 WHERE space_id=? AND id=?""",
                (now, now, SPACE, approval['id']))
            db.execute("UPDATE job_effects SET state='NOT_SENT',updated_at=?,revision=revision+1 WHERE space_id=? AND id=?",
                       (now, SPACE, effect_id))
            _update_job(db, job['id'], now=now, state='CANCELLED', wait_reason='', error_code='', error_message='')
            _event(db, job['id'], 'approval.denied', 'Действие отклонено; черновик сохранён',
                   {'approval_id': approval['id'], 'effect_id': effect_id}, now)
    return job_detail(db, job['id'])


def amend_effect(db, effect_id, patch_value):
    effect_id = _ident(effect_id, 'Эффект')
    patch = _json_object(patch_value, 'Изменение эффекта')
    if set(patch) - {'destination', 'payload', 'account'} or not patch:
        raise Problem('Можно изменить только адресата, аккаунт или содержимое.')
    effect = _effect_row(db, effect_id)
    if not effect:
        raise Problem('Действие не найдено.')
    job = _job_row(db, effect['job_id'])
    if effect['state'] not in ('PREPARED', 'NOT_SENT'):
        raise Problem('Нельзя изменить действие после начала отправки.')
    if job['state'] in ('CANCELLED', 'SUCCEEDED'):
        raise Problem('Задание уже закрыто. Создайте новое.')
    destination = _text(patch.get('destination', effect['destination']), 'Адресат', 300)
    account = _text(patch.get('account', effect['account']), 'Аккаунт', 100)
    payload = _text(patch.get('payload', effect['payload']), 'Отправляемое содержимое', 4000)
    now = _now()
    now_dt = _parse_time(now)
    input_revision = int(effect['input_revision']) + 1
    payload_digest = _sha(payload)
    intent_id = 'intent-' + str(uuid4())
    fingerprint = _fingerprint(job['id'], effect['operation'], account, destination, input_revision,
                               payload_digest, intent_id)
    new_approval = str(uuid4())
    expires = _iso(now_dt + APPROVAL_TTL)
    with db:
        db.execute("""UPDATE job_effects SET account=?,destination=?,payload=?,input_revision=?,
            payload_digest=?,intent_id=?,fingerprint=?,state='PREPARED',approval_id=?,updated_at=?,revision=revision+1
            WHERE space_id=? AND id=?""",
            (account, destination, payload, input_revision, payload_digest, intent_id, fingerprint,
             new_approval, now, SPACE, effect_id))
        db.execute("""UPDATE job_approvals SET state='REVOKED',updated_at=?,revision=revision+1
            WHERE space_id=? AND effect_id=? AND state IN ('PENDING','APPROVED')""", (now, SPACE, effect_id))
        db.execute("""INSERT INTO job_approvals
            (space_id,id,job_id,effect_id,fingerprint,state,expires_at,decided_at,decided_by,device_id,created_at,updated_at,revision)
            VALUES(?,?,?,?,?,'PENDING',?,NULL,'','',?,?,1)""",
            (SPACE, new_approval, job['id'], effect_id, fingerprint, expires, now, now))
        _update_job(db, job['id'], now=now, state='WAITING', wait_reason='APPROVAL', error_code='', error_message='')
        _event(db, job['id'], 'effect.amended', 'Содержимое или адресат изменены; старое согласование отозвано',
               {'effect_id': effect_id, 'input_revision': input_revision}, now)
        _event(db, job['id'], 'approval.revoked', 'Прежнее согласование больше не действует', {'effect_id': effect_id}, now)
        _event(db, job['id'], 'approval.requested', 'Запрошено новое подтверждение',
               {'approval_id': new_approval, 'fingerprint': fingerprint}, now)
    return job_detail(db, job['id'])


def reconcile_effect(db, effect_id, outcome, external_id=''):
    effect_id = _ident(effect_id, 'Эффект')
    outcome = _text(outcome, 'Исход', 20).lower()
    if outcome not in ('confirmed', 'not_sent'):
        raise Problem('Исход сверки: confirmed или not_sent.')
    effect = _effect_row(db, effect_id)
    if not effect:
        raise Problem('Действие не найдено.')
    job = _job_row(db, effect['job_id'])
    if effect['state'] != 'UNKNOWN':
        raise Problem('Сверка нужна только для эффекта в состоянии UNKNOWN.')
    now = _now()
    with db:
        if outcome == 'confirmed':
            receipt = _text(external_id, 'Внешний идентификатор', 200, required=False) or ('manual-' + effect_id)
            db.execute("UPDATE job_effects SET state='CONFIRMED',external_id=?,updated_at=?,revision=revision+1 WHERE space_id=? AND id=?",
                       (receipt, now, SPACE, effect_id))
            _update_job(db, job['id'], now=now, state='SUCCEEDED', wait_reason='', progress=100,
                        result_json=_canonical({'effect_id': effect_id, 'external_id': receipt, 'reconciled': True}),
                        error_code='', error_message='')
            _event(db, job['id'], 'effect.reconciled', 'Получение подтверждено вручную',
                   {'effect_id': effect_id, 'external_id': receipt}, now)
            _event(db, job['id'], 'job.succeeded', 'Задание закрыто после сверки', {'external_id': receipt}, now)
        else:
            db.execute("UPDATE job_effects SET state='NOT_SENT',updated_at=?,revision=revision+1 WHERE space_id=? AND id=?",
                       (now, SPACE, effect_id))
            db.execute("""UPDATE job_approvals SET state='REVOKED',updated_at=?,revision=revision+1
                WHERE space_id=? AND effect_id=? AND state IN ('PENDING','APPROVED')""", (now, SPACE, effect_id))
            _update_job(db, job['id'], now=now, state='CANCELLED', wait_reason='', error_code='', error_message='')
            _event(db, job['id'], 'effect.reconciled', 'Подтверждено, что отправка не состоялась; черновик сохранён',
                   {'effect_id': effect_id}, now)
    return job_detail(db, job['id'])


def handle(db, folder, request):
    action = request.get('action')
    if action == 'jobs_list':
        _contract(request, set())
        return list_jobs(db)
    if action == 'job_create':
        _contract(request, {'kind', 'title', 'input'})
        return create_job(db, folder, request['kind'], request['title'], request['input'])
    if action == 'job_get':
        _contract(request, {'job'})
        return job_detail(db, _ident(request['job'], 'Задание'))
    if action == 'job_run':
        _contract(request, {'job'}, {'max_steps'})
        job_id = _ident(request['job'], 'Задание')
        return run_job(db, folder, job_id, request.get('max_steps', 20))
    if action == 'job_cancel':
        _contract(request, {'job'})
        return job_cancel(db, _ident(request['job'], 'Задание'))
    if action == 'approval_decide':
        _contract(request, {'effect', 'decision', 'fingerprint'}, {'now'})
        return approval_decide(db, request['effect'], request['decision'], request['fingerprint'], request.get('now'))
    if action == 'effect_amend':
        _contract(request, {'effect', 'patch'})
        return amend_effect(db, request['effect'], request['patch'])
    if action == 'effect_reconcile':
        _contract(request, {'effect', 'outcome'}, {'external_id'})
        return reconcile_effect(db, request['effect'], request['outcome'], request.get('external_id', ''))
    raise Problem('Неизвестное действие заданий.')
