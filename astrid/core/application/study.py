"""Study cards, immutable FSRS review journal, undo, daily new-card limit and
short review blocks reserved in the calendar. Demo space is 'demo'.
"""
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import json
import re
from uuid import uuid4

from core.application import dictionary, srs
from core.application.imports import Problem

SPACE = 'demo'
GOAL = 'demo:dictionary'
MOSCOW = ZoneInfo('Europe/Moscow')
ID_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$')
TIME_RE = re.compile(r'^(?:[01]\d|2[0-3]):[0-5]\d$')
STUDY_ACTIONS = {
    'dictionary_search', 'dictionary_import', 'dictionary_import_demo',
    'review_queue', 'review_answer', 'review_undo', 'reviews_rebuild', 'review_history',
    'study_settings', 'study_block_create', 'study_plan',
}
EVENT_COLUMNS = ('id,card_id,kind,target_id,rating,result,error_kind,occurred_at,duration_ms,'
                 'before_json,after_json,algorithm,algorithm_version,parameters_version,created_at')


def _ident(value, where):
    if not isinstance(value, str) or not ID_RE.match(value):
        raise Problem(f'{where}: неверный идентификатор.')
    return value


def _utc(value, where='Дата и время'):
    try:
        return srs.iso_utc(value)
    except (ValueError, TypeError) as exc:
        raise Problem(f'{where}: ожидается RFC 3339 с часовым поясом.') from exc


def _date(value):
    try:
        parsed = date.fromisoformat(value)
    except (TypeError, ValueError) as exc:
        raise Problem('Укажите дату в формате ГГГГ-ММ-ДД.') from exc
    if parsed.isoformat() != value:
        raise Problem('Укажите дату в формате ГГГГ-ММ-ДД.')
    return parsed


def _event_row(db, event_id):
    return db.execute(f"""SELECT {EVENT_COLUMNS} FROM review_events
        WHERE space_id=? AND id=?""", (SPACE, event_id)).fetchone()


def _card_row(db, card_id):
    return db.execute("""SELECT id,created_at,status FROM study_cards
        WHERE space_id=? AND id=?""", (SPACE, card_id)).fetchone()


def _card_events(db, card_id):
    rows = db.execute(f"""SELECT {EVENT_COLUMNS} FROM review_events
        WHERE space_id=? AND card_id=? ORDER BY occurred_at,id""", (SPACE, card_id)).fetchall()
    keys = ('id', 'card_id', 'kind', 'target_id', 'rating', 'result', 'error_kind', 'occurred_at',
            'duration_ms', 'before_json', 'after_json', 'algorithm', 'algorithm_version',
            'parameters_version', 'created_at')
    return [dict(zip(keys, row)) for row in rows]


def _replay(db, card_id, extra_undone=None):
    row = _card_row(db, card_id)
    if not row:
        raise Problem('Карточка не найдена.')
    events = _card_events(db, card_id)
    undone = {event['target_id'] for event in events if event['kind'] == 'undo' and event['target_id']}
    if extra_undone:
        undone |= set(extra_undone)
    state = srs.new_state(row[1])
    effective = []
    try:
        for event in events:
            if event['kind'] == 'review' and event['id'] not in undone:
                state = srs.apply_rating(state, event['rating'], event['occurred_at'],
                                         event['duration_ms'] or None)
                effective.append(event)
    except (ValueError, KeyError, TypeError) as exc:
        raise Problem('Журнал повторений повреждён. Проверьте целостность копии.') from exc
    return state, effective, events, undone


def _all_events(db):
    rows = db.execute(f"""SELECT {EVENT_COLUMNS} FROM review_events
        WHERE space_id=? ORDER BY occurred_at,id""", (SPACE,)).fetchall()
    keys = ('id', 'card_id', 'kind', 'target_id', 'rating', 'result', 'error_kind', 'occurred_at',
            'duration_ms', 'before_json', 'after_json', 'algorithm', 'algorithm_version',
            'parameters_version', 'created_at')
    return [dict(zip(keys, row)) for row in rows]


def _store_state(db, card_id, state, last_review_at, now):
    due = srs.due_at(state)
    current = db.execute("""SELECT revision FROM card_states WHERE space_id=? AND card_id=?""",
                         (SPACE, card_id)).fetchone()
    if current:
        db.execute("""UPDATE card_states SET state_json=?,due_at=?,last_review_at=?,reps=?,lapses=?,
            algorithm=?,algorithm_version=?,parameters_version=?,updated_at=?,revision=revision+1
            WHERE space_id=? AND card_id=?""",
            (srs.state_json(state), due, last_review_at, state['reps'], state['lapses'],
             srs.ALGORITHM, srs.ALGORITHM_VERSION, srs.PARAMETERS_VERSION, now, SPACE, card_id))
    else:
        db.execute("""INSERT INTO card_states
            (space_id,card_id,state_json,due_at,last_review_at,reps,lapses,algorithm,algorithm_version,
             parameters_version,updated_at,revision)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,1)""",
            (SPACE, card_id, srs.state_json(state), due, last_review_at, state['reps'],
             state['lapses'], srs.ALGORITHM, srs.ALGORITHM_VERSION, srs.PARAMETERS_VERSION, now))


def _card_view(db, card_id):
    row = db.execute("""SELECT c.id,c.template_id,t.name_ru,c.front,c.back,c.explanation,c.context_json,
        c.source_ref,c.direction,c.status,c.sense_id,c.concept_id,s.gloss_ru,co.title,
        st.due_at,st.last_review_at,st.reps,st.lapses,st.algorithm,st.algorithm_version,
        st.parameters_version
        FROM study_cards c JOIN card_templates t ON t.space_id=c.space_id AND t.id=c.template_id
        JOIN study_senses s ON s.space_id=c.space_id AND s.id=c.sense_id
        JOIN study_concepts co ON co.space_id=c.space_id AND co.id=c.concept_id
        JOIN card_states st ON st.space_id=c.space_id AND st.card_id=c.id
        WHERE c.space_id=? AND c.id=?""", (SPACE, card_id)).fetchone()
    if not row:
        raise Problem('Карточка не найдена.')
    return {
        'id': row[0], 'template_id': row[1], 'template_name': row[2], 'front': row[3], 'back': row[4],
        'explanation': row[5], 'contexts': json.loads(row[6] or '[]'), 'source_ref': row[7],
        'direction': row[8], 'status': row[9], 'sense_id': row[10], 'concept_id': row[11],
        'gloss_ru': row[12], 'concept_title': row[13],
        'state': {'due_at': row[14], 'last_review_at': row[15], 'reps': row[16], 'lapses': row[17],
                  'algorithm': row[18], 'algorithm_version': row[19], 'parameters_version': row[20],
                  'is_new': row[16] == 0},
    }


def _event_view(event, undone):
    before = json.loads(event['before_json'])
    after = json.loads(event['after_json'])
    return {
        'id': event['id'], 'card_id': event['card_id'], 'kind': event['kind'],
        'target_id': event['target_id'], 'rating': event['rating'], 'result': event['result'],
        'error_kind': event['error_kind'], 'occurred_at': event['occurred_at'],
        'duration_ms': event['duration_ms'], 'algorithm': event['algorithm'],
        'algorithm_version': event['algorithm_version'],
        'parameters_version': event['parameters_version'],
        'canceled': event['id'] in undone if event['kind'] == 'review' else False,
        'before': {'due_at': srs.due_at(before), 'reps': before.get('reps', 0),
                   'lapses': before.get('lapses', 0)},
        'after': {'due_at': srs.due_at(after), 'reps': after.get('reps', 0),
                  'lapses': after.get('lapses', 0)},
    }


def get_settings(db):
    row = db.execute("SELECT new_cards_per_day,updated_at FROM study_settings WHERE space_id=?",
                     (SPACE,)).fetchone()
    if row:
        return {'new_cards_per_day': int(row[0]), 'updated_at': row[1], 'default': False}
    return {'new_cards_per_day': 10, 'updated_at': None, 'default': True}


def set_settings(db, value):
    try:
        number = int(str(value).strip())
    except (TypeError, ValueError) as exc:
        raise Problem('Лимит новых карточек — целое число от 0 до 500.') from exc
    if not 0 <= number <= 500:
        raise Problem('Лимит новых карточек — от 0 до 500 в день.')
    now = srs.now_iso()
    with db:
        db.execute("""INSERT INTO study_settings(space_id,new_cards_per_day,updated_at)
            VALUES(?,?,?) ON CONFLICT(space_id) DO UPDATE SET
              new_cards_per_day=excluded.new_cards_per_day,updated_at=excluded.updated_at""",
            (SPACE, number, now))
    return get_settings(db)


def queue(db, now_value=None):
    now_dt = srs.parse_time(now_value) if now_value else srs.now_utc()
    now_iso = srs.iso_utc(now_dt)
    today = now_dt.astimezone(MOSCOW).date()
    settings = get_settings(db)
    limit = settings['new_cards_per_day']
    events = _all_events(db)
    undone = {event['target_id'] for event in events if event['kind'] == 'undo' and event['target_id']}
    started_today = 0
    for event in events:
        if event['kind'] != 'review' or event['id'] in undone:
            continue
        if srs.parse_time(event['occurred_at']).astimezone(MOSCOW).date() != today:
            continue
        before = json.loads(event['before_json']) if event['before_json'] else {}
        if before.get('reps', 0) == 0:
            started_today += 1
    rows = db.execute("""SELECT c.id,st.due_at,st.reps FROM study_cards c
        JOIN card_states st ON st.space_id=c.space_id AND st.card_id=c.id
        WHERE c.space_id=? AND c.goal=? AND c.status='active' ORDER BY c.created_at,c.id""",
        (SPACE, GOAL)).fetchall()
    due_cards = []
    new_cards = []
    for card_id, due_at, reps in rows:
        if reps == 0:
            new_cards.append(card_id)
        elif srs.parse_time(due_at) <= now_dt:
            due_cards.append(card_id)
    due_cards.sort(key=lambda cid: (srs.parse_time(db.execute(
        "SELECT due_at FROM card_states WHERE space_id=? AND card_id=?", (SPACE, cid)).fetchone()[0]), cid))
    remaining = max(0, limit - started_today)
    selected_new = new_cards[:remaining]
    selected = due_cards + selected_new
    return {
        'now': now_iso, 'today': today.isoformat(), 'settings': settings,
        'counts': {
            'due': len(due_cards), 'new_available': len(selected_new),
            'new_waiting': max(0, len(new_cards) - len(selected_new)),
            'new_started_today': started_today, 'new_limit': limit,
            'total_today': len(selected), 'debt': len(due_cards) + max(0, len(new_cards) - len(selected_new)),
        },
        'cards': [_card_view(db, card_id) for card_id in selected],
    }


def record_review(db, card_id, review_id, rating, occurred_at=None, duration_ms=0, error_kind=''):
    card_id = _ident(card_id, 'Карточка')
    review_id = _ident(review_id, 'Номер ответа')
    try:
        rating = int(str(rating))
    except (TypeError, ValueError) as exc:
        raise Problem('Оценка должна быть числом от 1 до 4.') from exc
    if rating not in srs.RESULT_NAMES:
        raise Problem('Оценка должна быть от «Снова» (1) до «Легко» (4).')
    occurred = _utc(occurred_at, 'Время ответа') if occurred_at else srs.now_iso()
    try:
        duration = int(str(duration_ms or 0))
    except (TypeError, ValueError) as exc:
        raise Problem('Длительность ответа должна быть числом миллисекунд.') from exc
    if not 0 <= duration <= 3_600_000:
        raise Problem('Длительность ответа вне диапазона.')
    error_kind = str(error_kind or '').strip()
    if len(error_kind) > 60:
        raise Problem('Код ошибки ответа слишком длинный.')
    card = _card_row(db, card_id)
    if not card or card[2] != 'active':
        raise Problem('Карточка не найдена или неактивна.')
    existing = _event_row(db, review_id)
    if existing:
        values = {'id': existing[0], 'card_id': existing[1], 'kind': existing[2], 'target_id': existing[3],
                  'rating': existing[4], 'error_kind': existing[6], 'occurred_at': existing[7],
                  'duration_ms': existing[8]}
        if values['kind'] != 'review' or values['card_id'] != card_id or values['rating'] != rating \
                or values['occurred_at'] != occurred or values['duration_ms'] != duration \
                or values['error_kind'] != error_kind:
            raise Problem('Идентификатор ответа уже использован с другими данными.')
        _state, effective, events, undone = _replay(db, card_id)
        event = next(item for item in events if item['id'] == review_id)
        return {'duplicate': True, 'event': _event_view(event, undone), 'card': _card_view(db, card_id),
                'effective_reviews': len(effective)}
    before, effective, _events, _undone = _replay(db, card_id)
    if effective:
        latest = srs.parse_time(effective[-1]['occurred_at'])
        if srs.parse_time(occurred) < latest:
            raise Problem('Время ответа раньше предыдущего ответа по карточке.')
    try:
        after = srs.apply_rating(before, rating, occurred, duration or None)
    except (ValueError, KeyError, TypeError) as exc:
        raise Problem('Не удалось рассчитать следующее повторение.') from exc
    now = srs.now_iso()
    result = srs.RESULT_NAMES[rating]
    with db:
        db.execute("""INSERT INTO review_events
            (space_id,id,card_id,kind,target_id,rating,result,error_kind,occurred_at,duration_ms,
             before_json,after_json,algorithm,algorithm_version,parameters_version,device_id,created_by,created_at)
            VALUES(?,?,?,'review',NULL,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (SPACE, review_id, card_id, rating, result, error_kind, occurred, duration,
             srs.state_json(before), srs.state_json(after), srs.ALGORITHM, srs.ALGORITHM_VERSION,
             srs.PARAMETERS_VERSION, 'demo', SPACE, now))
        _store_state(db, card_id, after, occurred, now)
    event = _event_row(db, review_id)
    return {'duplicate': False, 'event': _event_view(dict(zip(
        ('id', 'card_id', 'kind', 'target_id', 'rating', 'result', 'error_kind', 'occurred_at',
         'duration_ms', 'before_json', 'after_json', 'algorithm', 'algorithm_version',
         'parameters_version', 'created_at'), event)), set()),
        'card': _card_view(db, card_id), 'effective_reviews': len(effective) + 1}


def undo_review(db, target_id, undo_id, occurred_at=None):
    target_id = _ident(target_id, 'Номер ответа')
    undo_id = _ident(undo_id, 'Номер отмены')
    target = _event_row(db, target_id)
    if not target or target[2] != 'review':
        raise Problem('Ответ для отмены не найден.')
    card_id = target[1]
    existing = _event_row(db, undo_id)
    if existing:
        if existing[2] != 'undo' or existing[3] != target_id:
            raise Problem('Идентификатор отмены уже использован с другими данными.')
        _state, effective, events, undone = _replay(db, card_id)
        event = next(item for item in events if item['id'] == undo_id)
        return {'duplicate': True, 'event': _event_view(event, undone), 'card': _card_view(db, card_id),
                'effective_reviews': len(effective)}
    events = _card_events(db, card_id)
    undone = {event['target_id'] for event in events if event['kind'] == 'undo' and event['target_id']}
    if target_id in undone:
        raise Problem('Этот ответ уже отменён.')
    occurred = _utc(occurred_at, 'Время отмены') if occurred_at else srs.now_iso()
    before, _effective, _events, _undone = _replay(db, card_id)
    try:
        after, effective_after, _events2, _undone2 = _replay(db, card_id, extra_undone={target_id})
    except ValueError as exc:
        raise Problem('Не удалось пересчитать состояние после отмены.') from exc
    last_review = effective_after[-1]['occurred_at'] if effective_after else None
    now = srs.now_iso()
    with db:
        db.execute("""INSERT INTO review_events
            (space_id,id,card_id,kind,target_id,rating,result,error_kind,occurred_at,duration_ms,
             before_json,after_json,algorithm,algorithm_version,parameters_version,device_id,created_by,created_at)
            VALUES(?,?,?,'undo',?,NULL,'undo','',?,0,?,?,?,?,?,?,?,?)""",
            (SPACE, undo_id, card_id, target_id, occurred, srs.state_json(before),
             srs.state_json(after), srs.ALGORITHM, srs.ALGORITHM_VERSION, srs.PARAMETERS_VERSION,
             'demo', SPACE, now))
        _store_state(db, card_id, after, last_review, now)
    _state, effective, events2, undone2 = _replay(db, card_id)
    event = next(item for item in events2 if item['id'] == undo_id)
    return {'duplicate': False, 'event': _event_view(event, undone2), 'card': _card_view(db, card_id),
            'effective_reviews': len(effective)}


def rebuild(db):
    rows = db.execute("SELECT id,created_at FROM study_cards WHERE space_id=? ORDER BY id", (SPACE,)).fetchall()
    changed = 0
    total_effective = 0
    total_events = 0
    now = srs.now_iso()
    with db:
        for card_id, _created in rows:
            state, effective, events, _undone = _replay(db, card_id)
            total_effective += len(effective)
            total_events += len(events)
            desired_json = srs.state_json(state)
            due = srs.due_at(state)
            last_review = effective[-1]['occurred_at'] if effective else None
            current = db.execute("""SELECT state_json,due_at,last_review_at,reps,lapses,algorithm,
                algorithm_version,parameters_version FROM card_states WHERE space_id=? AND card_id=?""",
                (SPACE, card_id)).fetchone()
            desired = (desired_json, due, last_review, state['reps'], state['lapses'],
                       srs.ALGORITHM, srs.ALGORITHM_VERSION, srs.PARAMETERS_VERSION)
            if not current or tuple(current) != desired:
                _store_state(db, card_id, state, last_review, now)
                changed += 1
    return {'cards': len(rows), 'changed': changed, 'consistent': True,
            'events': total_events, 'effective_reviews': total_effective}


def history(db, card_id):
    card_id = _ident(card_id, 'Карточка')
    if not _card_row(db, card_id):
        raise Problem('Карточка не найдена.')
    _state, _effective, events, undone = _replay(db, card_id)
    return {'card_id': card_id, 'events': [_event_view(event, undone) for event in events]}


def _date_bounds(day, start, end):
    return f'{day}T{start}:00', f'{day}T{end}:00'


def create_block(db, date_value, start_value, minutes_value):
    day = _date(date_value)
    if not isinstance(start_value, str) or not TIME_RE.match(start_value):
        raise Problem('Укажите время начала в формате ЧЧ:ММ.')
    try:
        minutes = int(str(minutes_value))
    except (TypeError, ValueError) as exc:
        raise Problem('Длительность блока — целое число минут от 5 до 180.') from exc
    if not 5 <= minutes <= 180 or minutes % 5:
        raise Problem('Длительность блока — от 5 до 180 минут с шагом 5.')
    hours, mins = map(int, start_value.split(':'))
    total = hours * 60 + mins + minutes
    if total > 24 * 60:
        raise Problem('Блок повторения должен закончиться в тех же сутках.')
    end = f'{total // 60:02d}:{total % 60:02d}'
    start_local, end_local = _date_bounds(day.isoformat(), start_value, end)
    conflict = db.execute("""SELECT subject FROM occurrences WHERE space_id=? AND deleted_at IS NULL
        AND all_day=0 AND start_local < ? AND end_local > ? ORDER BY start_local LIMIT 1""",
        (SPACE, end_local, start_local)).fetchone()
    if conflict:
        raise Problem(f'Время пересекается с занятием «{conflict[0]}».')
    next_day = (day + timedelta(days=1)).isoformat()
    all_day = db.execute("""SELECT subject FROM occurrences WHERE space_id=? AND deleted_at IS NULL
        AND all_day=1 AND start_local < ? AND end_local > ? LIMIT 1""",
        (SPACE, next_day, day.isoformat())).fetchone()
    if all_day:
        raise Problem(f'На этот день есть событие на весь день: «{all_day[0]}».')
    overlap = db.execute("""SELECT id FROM study_blocks WHERE space_id=? AND date=? AND status='planned'
        AND start_local < ? AND end_local > ? LIMIT 1""", (SPACE, day.isoformat(), end_local, start_local)).fetchone()
    if overlap:
        raise Problem('Это время уже занято другим блоком повторения.')
    block_id = str(uuid4())
    now = srs.now_iso()
    with db:
        db.execute("""INSERT INTO study_blocks
            (space_id,id,date,start_local,end_local,minutes,status,created_at,updated_at,created_by)
            VALUES(?,?,?,?,?,?,'planned',?,?,?)""",
            (SPACE, block_id, day.isoformat(), start_local, end_local, minutes, now, now, SPACE))
    return {'id': block_id, 'date': day.isoformat(), 'start_local': start_local, 'end_local': end_local,
            'start': start_value, 'end': end, 'minutes': minutes, 'status': 'planned'}


def list_blocks(db, date_value):
    day = _date(date_value)
    rows = db.execute("""SELECT id,date,start_local,end_local,minutes,status FROM study_blocks
        WHERE space_id=? AND date=? AND status<>'cancelled' ORDER BY start_local,id""",
        (SPACE, day.isoformat())).fetchall()
    return [{'id': r[0], 'date': r[1], 'start_local': r[2], 'end_local': r[3],
             'start': r[2][11:16], 'end': r[3][11:16], 'minutes': r[4], 'status': r[5]} for r in rows]


def _contract(request, required, optional=()):
    keys = set(request)
    required = set(required) | {'action'}
    if not required <= keys or not keys <= required | set(optional):
        raise Problem('Проверьте поля запроса.')


def handle(db, request):
    action = request.get('action')
    if action == 'dictionary_search':
        _contract(request, {'query'})
        return dictionary.search(db, request['query'])
    if action == 'dictionary_import':
        _contract(request, {'data'})
        return dictionary.import_data(db, request['data'])
    if action == 'dictionary_import_demo':
        _contract(request, set())
        return dictionary.import_demo(db)
    if action == 'review_queue':
        _contract(request, set(), {'now'})
        return queue(db, request.get('now'))
    if action == 'review_answer':
        _contract(request, {'card', 'review_id', 'rating'}, {'occurred_at', 'duration_ms', 'error_kind'})
        return record_review(db, request['card'], request['review_id'], request['rating'],
                             request.get('occurred_at'), request.get('duration_ms', 0),
                             request.get('error_kind', ''))
    if action == 'review_undo':
        _contract(request, {'target', 'undo_id'}, {'occurred_at'})
        return undo_review(db, request['target'], request['undo_id'], request.get('occurred_at'))
    if action == 'reviews_rebuild':
        _contract(request, set())
        return rebuild(db)
    if action == 'review_history':
        _contract(request, {'card'})
        return history(db, request['card'])
    if action == 'study_settings':
        _contract(request, {'new_per_day'})
        return set_settings(db, request['new_per_day'])
    if action == 'study_block_create':
        _contract(request, {'date', 'start', 'minutes'})
        return create_block(db, request['date'], request['start'], request['minutes'])
    if action == 'study_plan':
        _contract(request, {'date'})
        return {'date': request['date'], 'blocks': list_blocks(db, request['date'])}
    raise Problem('Неизвестное действие словаря и повторения.')
