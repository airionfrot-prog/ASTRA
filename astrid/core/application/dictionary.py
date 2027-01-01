"""Local dictionary: concept -> sense -> lexeme -> grammatical form.

The import format is UTF-8 JSON (schema_version 1). Imported bytes are data, not
code; every value is validated and stored as plain text. Demo cards are generated
from the dictionary with stable content keys, so repeated imports never duplicate
active cards.
"""
from hashlib import sha256
import json
from pathlib import Path
import re
from uuid import uuid4

from core.application import srs
from core.application.imports import Problem, read_bytes

SPACE = 'demo'
GOAL = 'demo:dictionary'
STATUSES = ('verified', 'needs_review', 'unverified')
ID_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$')
LANG_RE = re.compile(r'^[a-z]{2,3}(?:-[A-Za-z]{2,4})?$')
EXTERNAL_RE = re.compile(r'^[A-Za-z0-9_.:-]{1,128}$')
CASE_SHORT = {'nom': 'Nom.', 'gen': 'Gen.', 'dat': 'Dat.', 'acc': 'Acc.', 'abl': 'Abl.', 'voc': 'Voc.'}
CASE_RU = {'nom': 'именительный падеж', 'gen': 'родительный падеж', 'dat': 'дательный падеж',
           'acc': 'винительный падеж', 'abl': 'творительный (отложительный) падеж', 'voc': 'звательный падеж'}
NUMBER_SHORT = {'sg': 'sg.', 'pl': 'pl.'}
NUMBER_RU = {'sg': 'единственное число', 'pl': 'множественное число'}
TEMPLATES = (
    ('translation', 'Перевод', 'Термин', 'Значение'),
    ('form', 'Грамматическая форма', 'Словарная форма → форма', 'Форма и разбор'),
)


def _ident(value, where):
    if not isinstance(value, str) or not ID_RE.match(value):
        raise Problem(f'{where}: идентификатор должен состоять из латиницы, цифр, _ или - (до 64 символов).')
    return value


def _text(value, where, limit=2000, required=True):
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


def _status(value, where):
    value = value or 'verified'
    if value not in STATUSES:
        raise Problem(f'{where}: допустимы verified, needs_review, unverified.')
    return value


def _features(raw, where):
    if not isinstance(raw, dict) or not raw:
        raise Problem(f'{where}: укажите признаки формы (case, number).')
    clean = {}
    for key, value in raw.items():
        if key == 'case':
            if value not in CASE_SHORT:
                raise Problem(f'{where}: неизвестный падеж {value!r}.')
            clean['case'] = value
        elif key == 'number':
            if value not in NUMBER_SHORT:
                raise Problem(f'{where}: число должно быть sg или pl.')
            clean['number'] = value
        else:
            raise Problem(f'{where}: неизвестный признак формы {key!r}.')
    if not clean:
        raise Problem(f'{where}: признаки формы пусты.')
    return clean


def feature_short(features):
    parts = []
    if features.get('case') in CASE_SHORT:
        parts.append(CASE_SHORT[features['case']])
    if features.get('number') in NUMBER_SHORT:
        parts.append(NUMBER_SHORT[features['number']])
    return ' '.join(parts)


def feature_ru(features):
    parts = []
    if features.get('number') in NUMBER_RU:
        parts.append(NUMBER_RU[features['number']])
    if features.get('case') in CASE_RU:
        parts.append(CASE_RU[features['case']])
    return ', '.join(parts)


def language_label(language):
    return language.split('-')[0].upper()


def validate_payload(raw):
    if not isinstance(raw, dict) or raw.get('schema_version') != 1:
        raise Problem('Словарь: нужен JSON schema_version = 1.')
    allowed_top = {'schema_version', 'label', 'concepts'}
    if set(raw) - allowed_top:
        raise Problem('Словарь: лишние поля верхнего уровня.')
    concepts = raw.get('concepts')
    if not isinstance(concepts, list) or not 1 <= len(concepts) <= 200:
        raise Problem('Словарь: ожидается от 1 до 200 понятий.')
    seen = {'concepts': set(), 'senses': set(), 'lexemes': set(), 'forms': set(), 'contexts': set()}
    clean_concepts = []
    for ci, concept in enumerate(concepts):
        where = f'concepts[{ci}]'
        if not isinstance(concept, dict) or set(concept) - {'id', 'title', 'summary', 'senses'}:
            raise Problem(f'{where}: неверный набор полей.')
        cid = _ident(concept.get('id'), f'{where}.id')
        if cid in seen['concepts']:
            raise Problem(f'{where}.id: повтор кода {cid}.')
        seen['concepts'].add(cid)
        title = _text(concept.get('title'), f'{where}.title', 200)
        summary = _text(concept.get('summary'), f'{where}.summary', 2000, required=False)
        senses_raw = concept.get('senses')
        if not isinstance(senses_raw, list) or not 1 <= len(senses_raw) <= 100:
            raise Problem(f'{where}.senses: ожидается от 1 до 100 значений.')
        clean_senses = []
        for si, sense in enumerate(senses_raw):
            swhere = f'{where}.senses[{si}]'
            if not isinstance(sense, dict) or set(sense) - {'id', 'gloss_ru', 'definition', 'status', 'contexts', 'lexemes'}:
                raise Problem(f'{swhere}: неверный набор полей.')
            sid = _ident(sense.get('id'), f'{swhere}.id')
            if sid in seen['senses']:
                raise Problem(f'{swhere}.id: повтор кода {sid}.')
            seen['senses'].add(sid)
            gloss = _text(sense.get('gloss_ru'), f'{swhere}.gloss_ru', 200)
            definition = _text(sense.get('definition'), f'{swhere}.definition', 4000, required=False)
            status = _status(sense.get('status'), f'{swhere}.status')
            contexts_raw = sense.get('contexts') or []
            if not isinstance(contexts_raw, list) or len(contexts_raw) > 50:
                raise Problem(f'{swhere}.contexts: не более 50 фрагментов.')
            clean_contexts = []
            for xi, context in enumerate(contexts_raw):
                xwhere = f'{swhere}.contexts[{xi}]'
                allowed = {'id', 'snippet', 'source_label', 'lesson_external_key', 'item_id', 'block_id'}
                if not isinstance(context, dict) or set(context) - allowed:
                    raise Problem(f'{xwhere}: неверный набор полей.')
                xid = _ident(context.get('id'), f'{xwhere}.id')
                if xid in seen['contexts']:
                    raise Problem(f'{xwhere}.id: повтор кода {xid}.')
                seen['contexts'].add(xid)
                snippet = _text(context.get('snippet'), f'{xwhere}.snippet', 1000)
                source_label = _text(context.get('source_label'), f'{xwhere}.source_label', 200, required=False)
                ext = _text(context.get('lesson_external_key'), f'{xwhere}.lesson_external_key', 128, required=False)
                if ext and not EXTERNAL_RE.match(ext):
                    raise Problem(f'{xwhere}.lesson_external_key: неверный ключ занятия.')
                item_id = _text(context.get('item_id'), f'{xwhere}.item_id', 100, required=False)
                block_id = _text(context.get('block_id'), f'{xwhere}.block_id', 100, required=False)
                clean_contexts.append({'id': xid, 'snippet': snippet, 'source_label': source_label,
                                       'lesson_external_key': ext, 'item_id': item_id, 'block_id': block_id})
            lexemes_raw = sense.get('lexemes')
            if not isinstance(lexemes_raw, list) or not 1 <= len(lexemes_raw) <= 20:
                raise Problem(f'{swhere}.lexemes: ожидается от 1 до 20 лемм.')
            clean_lexemes = []
            for li, lexeme in enumerate(lexemes_raw):
                lwhere = f'{swhere}.lexemes[{li}]'
                allowed = {'id', 'language', 'lemma', 'dictionary_form', 'part_of_speech', 'gender',
                           'pronunciation', 'variants', 'source', 'status', 'forms'}
                if not isinstance(lexeme, dict) or set(lexeme) - allowed:
                    raise Problem(f'{lwhere}: неверный набор полей.')
                lid = _ident(lexeme.get('id'), f'{lwhere}.id')
                if lid in seen['lexemes']:
                    raise Problem(f'{lwhere}.id: повтор кода {lid}.')
                seen['lexemes'].add(lid)
                language = lexeme.get('language')
                if not isinstance(language, str) or not LANG_RE.match(language):
                    raise Problem(f'{lwhere}.language: ожидается код языка, например la, en, ru.')
                lemma = _text(lexeme.get('lemma'), f'{lwhere}.lemma', 200)
                dictionary_form = _text(lexeme.get('dictionary_form'), f'{lwhere}.dictionary_form', 300)
                part_of_speech = _text(lexeme.get('part_of_speech'), f'{lwhere}.part_of_speech', 60, required=False)
                gender = _text(lexeme.get('gender'), f'{lwhere}.gender', 20, required=False)
                pronunciation = _text(lexeme.get('pronunciation'), f'{lwhere}.pronunciation', 200, required=False)
                variants = lexeme.get('variants') or []
                if not isinstance(variants, list) or len(variants) > 10 or not all(
                        isinstance(v, str) and 0 < len(v.strip()) <= 100 for v in variants):
                    raise Problem(f'{lwhere}.variants: до 10 вариантов написания.')
                source = _text(lexeme.get('source'), f'{lwhere}.source', 300, required=False)
                lstatus = _status(lexeme.get('status'), f'{lwhere}.status')
                forms_raw = lexeme.get('forms')
                if not isinstance(forms_raw, list) or not 1 <= len(forms_raw) <= 100:
                    raise Problem(f'{lwhere}.forms: ожидается от 1 до 100 форм.')
                clean_forms = []
                lemma_seen = 0
                for fi, form in enumerate(forms_raw):
                    fwhere = f'{lwhere}.forms[{fi}]'
                    allowed_f = {'id', 'form', 'features', 'gloss_ru', 'is_lemma', 'status'}
                    if not isinstance(form, dict) or set(form) - allowed_f:
                        raise Problem(f'{fwhere}: неверный набор полей.')
                    fid = _ident(form.get('id'), f'{fwhere}.id')
                    if fid in seen['forms']:
                        raise Problem(f'{fwhere}.id: повтор кода {fid}.')
                    seen['forms'].add(fid)
                    text = _text(form.get('form'), f'{fwhere}.form', 200)
                    features = _features(form.get('features'), f'{fwhere}.features')
                    gloss_form = _text(form.get('gloss_ru'), f'{fwhere}.gloss_ru', 200, required=False)
                    is_lemma = form.get('is_lemma', False)
                    if type(is_lemma) is not bool:
                        raise Problem(f'{fwhere}.is_lemma: ожидается true или false.')
                    if is_lemma:
                        lemma_seen += 1
                        if text.casefold() != lemma.casefold():
                            raise Problem(f'{fwhere}: форма с is_lemma должна совпадать с леммой.')
                    clean_forms.append({'id': fid, 'form': text, 'features': features, 'gloss_ru': gloss_form,
                                        'is_lemma': is_lemma, 'status': _status(form.get('status'), f'{fwhere}.status')})
                if lemma_seen != 1:
                    raise Problem(f'{lwhere}.forms: ровно одна форма должна быть помечена is_lemma.')
                clean_lexemes.append({'id': lid, 'language': language, 'lemma': lemma,
                                      'dictionary_form': dictionary_form, 'part_of_speech': part_of_speech,
                                      'gender': gender, 'pronunciation': pronunciation, 'variants': variants,
                                      'source': source, 'status': lstatus, 'forms': clean_forms})
            clean_senses.append({'id': sid, 'gloss_ru': gloss, 'definition': definition, 'status': status,
                                 'contexts': clean_contexts, 'lexemes': clean_lexemes})
        clean_concepts.append({'id': cid, 'title': title, 'summary': summary, 'senses': clean_senses})
    return {'schema_version': 1, 'label': _text(raw.get('label'), 'label', 200, required=False),
            'concepts': clean_concepts}


def _contexts(db, sense_id):
    rows = db.execute("""SELECT c.id,c.snippet,c.source_label,c.lesson_id,c.item_id,c.block_id,o.start_local
        FROM study_contexts c LEFT JOIN occurrences o
          ON o.space_id=c.space_id AND o.id=c.lesson_id
        WHERE c.space_id=? AND c.sense_id=? AND c.deleted_at IS NULL ORDER BY c.id""",
        (SPACE, sense_id)).fetchall()
    return [{'id': r[0], 'snippet': r[1], 'source_label': r[2], 'lesson_id': r[3],
             'lesson_date': r[6][:10] if r[6] else None, 'item_id': r[4], 'block_id': r[5]}
            for r in rows]


def _content_hash(template_id, direction, concept_id, front, back, explanation, context_json, source_ref):
    payload = [template_id, direction, concept_id, front, back, explanation, context_json, source_ref]
    return sha256(json.dumps(payload, ensure_ascii=False, separators=(',', ':')).encode('utf8')).hexdigest()


def sync_cards(db, now=None):
    """Create/refresh cards from the dictionary without duplicating active cards."""
    now = srs.iso_utc(now) if now else srs.now_iso()
    for template_id, name, front_label, back_label in TEMPLATES:
        db.execute("""INSERT INTO card_templates(space_id,id,name_ru,front_label,back_label,created_at)
            VALUES(?,?,?,?,?,?) ON CONFLICT(space_id,id) DO NOTHING""",
            (SPACE, template_id, name, front_label, back_label, now))
    senses = db.execute("""SELECT s.id,s.concept_id,s.gloss_ru,s.definition,c.title,s.status
        FROM study_senses s JOIN study_concepts c ON c.space_id=s.space_id AND c.id=s.concept_id
        WHERE s.space_id=? AND s.deleted_at IS NULL AND c.deleted_at IS NULL
        ORDER BY c.id,s.id""", (SPACE,)).fetchall()
    specs = {}
    for sense_id, concept_id, gloss, definition, concept_title, _sense_status in senses:
        lexeme_rows = db.execute("""SELECT id,language,lemma,dictionary_form,part_of_speech,gender,
            pronunciation,variants,source,status FROM study_lexemes
            WHERE space_id=? AND sense_id=? AND deleted_at IS NULL ORDER BY id""", (SPACE, sense_id)).fetchall()
        contexts = _contexts(db, sense_id)
        context_json = json.dumps(contexts, ensure_ascii=False, separators=(',', ':'))
        lexemes = []
        for row in lexeme_rows:
            lid = row[0]
            forms = db.execute("""SELECT id,form,features,gloss_ru,is_lemma,status FROM study_forms
                WHERE space_id=? AND lexeme_id=? AND deleted_at IS NULL ORDER BY id""", (SPACE, lid)).fetchall()
            lexemes.append({'id': lid, 'language': row[1], 'lemma': row[2], 'dictionary_form': row[3],
                            'part_of_speech': row[4], 'gender': row[5], 'pronunciation': row[6],
                            'variants': json.loads(row[7] or '[]'), 'source': row[8], 'status': row[9],
                            'forms': [{'id': f[0], 'form': f[1], 'features': json.loads(f[2] or '{}'),
                                       'gloss_ru': f[3], 'is_lemma': bool(f[4]), 'status': f[5]} for f in forms]})
        linked = '; '.join(f"{lex['dictionary_form']}" for lex in lexemes)
        base_explanation = (definition or concept_title).strip()
        for lex in lexemes:
            language = lex['language']
            # Translation card: dictionary form -> Russian meaning and linked languages.
            if language == 'ru':
                back = ' · '.join(other['dictionary_form'] for other in lexemes if other['language'] != 'ru')
            elif language == 'en':
                back = gloss + (' · ' + '; '.join(other['dictionary_form'] for other in lexemes
                                                    if other['language'] == 'la') if any(
                    other['language'] == 'la' for other in lexemes) else '')
            else:
                back = gloss + (' · ' + '; '.join(other['dictionary_form'] for other in lexemes
                                                    if other['language'] == 'en') if any(
                    other['language'] == 'en' for other in lexemes) else '')
            front = f"{lex['dictionary_form'] or lex['lemma']} · {language_label(language)}"
            source_ref = lex['source'] or (contexts[0]['source_label'] if contexts else '') or 'Демо-словарь'
            explanation = base_explanation
            if linked and linked != lex['dictionary_form']:
                explanation += f' Связанные формы: {linked}.'
            template_id, direction = 'translation', f'translate:{language}->meaning'
            digest = _content_hash(template_id, direction, concept_id, front, back, explanation,
                                   context_json, source_ref)
            specs[(template_id, direction, concept_id, digest)] = {
                'template_id': template_id, 'direction': direction, 'concept_id': concept_id,
                'sense_id': sense_id, 'front': front, 'back': back, 'explanation': explanation,
                'context_json': context_json, 'source_ref': source_ref, 'content_hash': digest,
            }
            # Form cards: only non-lemma forms with grammar features.
            for form in lex['forms']:
                if form['is_lemma']:
                    continue
                short = feature_short(form['features'])
                if not short:
                    continue
                front = f"{lex['dictionary_form']} → {short}"
                back = f"{form['form']} — {feature_ru(form['features'])} ({short})"
                if form['gloss_ru']:
                    back += f" — {form['gloss_ru']}"
                explanation_form = f"{lex['dictionary_form']}: {feature_ru(form['features'])} ({short})."
                if base_explanation:
                    explanation_form += f' {base_explanation}'
                direction_form = f"form:{language}:{short}"
                digest_form = _content_hash('form', direction_form, concept_id, front, back,
                                            explanation_form, context_json, source_ref)
                specs[('form', direction_form, concept_id, digest_form)] = {
                    'template_id': 'form', 'direction': direction_form, 'concept_id': concept_id,
                    'sense_id': sense_id, 'front': front, 'back': back,
                    'explanation': explanation_form, 'context_json': context_json,
                    'source_ref': source_ref, 'content_hash': digest_form,
                }
    existing = db.execute("""SELECT id,sense_id,concept_id,template_id,direction,content_hash,status
        FROM study_cards WHERE space_id=? AND goal=? ORDER BY id""", (SPACE, GOAL)).fetchall()
    by_key = {(r[3], r[4], r[2], r[5]): r for r in existing}
    matched_ids = set()
    created = reactivated = marked = 0
    for key, spec in specs.items():
        row = by_key.get(key)
        if row:
            matched_ids.add(row[0])
            if row[6] != 'active':
                db.execute("""UPDATE study_cards SET status='active',updated_at=?,revision=revision+1
                    WHERE space_id=? AND id=?""", (now, SPACE, row[0]))
                reactivated += 1
            continue
        card_id = str(uuid4())
        db.execute("""INSERT INTO study_cards
            (space_id,id,sense_id,concept_id,template_id,goal,direction,content_hash,front,back,
             explanation,context_json,source_ref,status,revision,created_at,updated_at,created_by)
            VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,'active',1,?,?,?)""",
            (SPACE, card_id, spec['sense_id'], spec['concept_id'], spec['template_id'], GOAL,
             spec['direction'], spec['content_hash'], spec['front'], spec['back'],
             spec['explanation'], spec['context_json'], spec['source_ref'], now, now, SPACE))
        state = srs.new_state(now)
        db.execute("""INSERT OR IGNORE INTO card_states
            (space_id,card_id,state_json,due_at,last_review_at,reps,lapses,algorithm,algorithm_version,
             parameters_version,updated_at,revision)
            VALUES(?,?,?,?,NULL,0,0,?,?,?,?,1)""",
            (SPACE, card_id, srs.state_json(state), srs.due_at(state), srs.ALGORITHM,
             srs.ALGORITHM_VERSION, srs.PARAMETERS_VERSION, now))
        created += 1
    desired_directions = {(spec['template_id'], spec['direction'], spec['concept_id'])
                          for spec in specs.values()}
    for row in existing:
        if row[6] == 'active' and row[0] not in matched_ids:
            status = 'needs_review' if (row[3], row[4], row[2]) in desired_directions else 'archived'
            db.execute("""UPDATE study_cards SET status=?,updated_at=?,revision=revision+1
                WHERE space_id=? AND id=?""", (status, now, SPACE, row[0]))
            marked += 1
    active = db.execute("SELECT count(*) FROM study_cards WHERE space_id=? AND goal=? AND status='active'",
                        (SPACE, GOAL)).fetchone()[0]
    return {'created': created, 'reactivated': reactivated, 'marked': marked, 'active': active}


def import_payload(db, raw):
    data = validate_payload(raw)
    now = srs.now_iso()
    counts = {'concepts': 0, 'senses': 0, 'lexemes': 0, 'forms': 0, 'contexts': 0}
    with db:
        for concept in data['concepts']:
            db.execute("""INSERT INTO study_concepts
                (space_id,id,title,summary,revision,created_at,updated_at,created_by,deleted_at)
                VALUES(?,?,?,?,1,?,?,?,NULL)
                ON CONFLICT(space_id,id) DO UPDATE SET title=excluded.title,summary=excluded.summary,
                    updated_at=excluded.updated_at,revision=study_concepts.revision+1,deleted_at=NULL""",
                (SPACE, concept['id'], concept['title'], concept['summary'], now, now, SPACE))
            counts['concepts'] += 1
            for sense in concept['senses']:
                db.execute("""INSERT INTO study_senses
                    (space_id,id,concept_id,gloss_ru,definition,status,revision,created_at,updated_at,created_by,deleted_at)
                    VALUES(?,?,?,?,?,?,1,?,?,?,NULL)
                    ON CONFLICT(space_id,id) DO UPDATE SET concept_id=excluded.concept_id,
                        gloss_ru=excluded.gloss_ru,definition=excluded.definition,status=excluded.status,
                        updated_at=excluded.updated_at,revision=study_senses.revision+1,deleted_at=NULL""",
                    (SPACE, sense['id'], concept['id'], sense['gloss_ru'], sense['definition'],
                     sense['status'], now, now, SPACE))
                counts['senses'] += 1
                for context in sense['contexts']:
                    lesson_id = None
                    ext = context.get('lesson_external_key')
                    if ext:
                        found = db.execute("""SELECT id FROM occurrences WHERE space_id=? AND external_key=?
                            AND deleted_at IS NULL ORDER BY start_local LIMIT 1""", (SPACE, ext)).fetchone()
                        lesson_id = found[0] if found else None
                    db.execute("""INSERT INTO study_contexts
                        (space_id,id,sense_id,snippet,source_label,lesson_id,item_id,block_id,revision,created_at,updated_at,created_by,deleted_at)
                        VALUES(?,?,?,?,?,?,?,?,1,?,?,?,NULL)
                        ON CONFLICT(space_id,id) DO UPDATE SET snippet=excluded.snippet,
                            source_label=excluded.source_label,lesson_id=COALESCE(excluded.lesson_id,study_contexts.lesson_id),
                            item_id=COALESCE(NULLIF(excluded.item_id,''),study_contexts.item_id),
                            block_id=COALESCE(NULLIF(excluded.block_id,''),study_contexts.block_id),
                            updated_at=excluded.updated_at,revision=study_contexts.revision+1,deleted_at=NULL""",
                        (SPACE, context['id'], sense['id'], context['snippet'], context['source_label'],
                         lesson_id, context['item_id'], context['block_id'], now, now, SPACE))
                    counts['contexts'] += 1
                for lexeme in sense['lexemes']:
                    db.execute("""INSERT INTO study_lexemes
                        (space_id,id,sense_id,language,lemma,dictionary_form,part_of_speech,gender,pronunciation,
                         variants,source,status,revision,created_at,updated_at,created_by,deleted_at)
                        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,1,?,?,?,NULL)
                        ON CONFLICT(space_id,id) DO UPDATE SET sense_id=excluded.sense_id,language=excluded.language,
                            lemma=excluded.lemma,dictionary_form=excluded.dictionary_form,
                            part_of_speech=excluded.part_of_speech,gender=excluded.gender,
                            pronunciation=excluded.pronunciation,variants=excluded.variants,source=excluded.source,
                            status=excluded.status,updated_at=excluded.updated_at,
                            revision=study_lexemes.revision+1,deleted_at=NULL""",
                        (SPACE, lexeme['id'], sense['id'], lexeme['language'], lexeme['lemma'],
                         lexeme['dictionary_form'], lexeme['part_of_speech'], lexeme['gender'],
                         lexeme['pronunciation'], json.dumps(lexeme['variants'], ensure_ascii=False),
                         lexeme['source'], lexeme['status'], now, now, SPACE))
                    counts['lexemes'] += 1
                    for form in lexeme['forms']:
                        db.execute("""INSERT INTO study_forms
                            (space_id,id,lexeme_id,form,features,gloss_ru,is_lemma,status,revision,created_at,updated_at,created_by,deleted_at)
                            VALUES(?,?,?,?,?,?,?,?,1,?,?,?,NULL)
                            ON CONFLICT(space_id,id) DO UPDATE SET lexeme_id=excluded.lexeme_id,form=excluded.form,
                                features=excluded.features,gloss_ru=excluded.gloss_ru,is_lemma=excluded.is_lemma,
                                status=excluded.status,updated_at=excluded.updated_at,
                                revision=study_forms.revision+1,deleted_at=NULL""",
                            (SPACE, form['id'], lexeme['id'], form['form'],
                             json.dumps(form['features'], ensure_ascii=False, sort_keys=True),
                             form['gloss_ru'], 1 if form['is_lemma'] else 0, form['status'], now, now, SPACE))
                        counts['forms'] += 1
        cards = sync_cards(db, now)
    return {'counts': counts, 'cards': cards, 'label': data['label']}


def import_demo(db):
    path = Path(__file__).resolve().parents[2] / 'tests' / 'fixtures' / 'dictionary-demo.json'
    try:
        raw = json.loads(path.read_text(encoding='utf8'))
    except (OSError, json.JSONDecodeError) as exc:
        raise Problem('Демо-словарь недоступен. Проверьте тестовые данные.') from exc
    return import_payload(db, raw)


def import_data(db, encoded):
    raw = read_bytes(encoded)
    try:
        payload = json.loads(raw.decode('utf-8-sig'))
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise Problem('Словарь: нужен корректный UTF-8 JSON.') from exc
    return import_payload(db, payload)


def search(db, query):
    query = (query or '').strip()
    if len(query) > 100:
        raise Problem('Строка поиска длиннее 100 символов.')
    needle = query.casefold()
    concept_rows = db.execute("""SELECT id,title,summary FROM study_concepts
        WHERE space_id=? AND deleted_at IS NULL ORDER BY id""", (SPACE,)).fetchall()
    items = []
    for concept_id, concept_title, concept_summary in concept_rows:
        sense_rows = db.execute("""SELECT id,gloss_ru,definition,status FROM study_senses
            WHERE space_id=? AND concept_id=? AND deleted_at IS NULL ORDER BY id""",
            (SPACE, concept_id)).fetchall()
        for sense_id, gloss, definition, sense_status in sense_rows:
            lexeme_rows = db.execute("""SELECT id,language,lemma,dictionary_form,part_of_speech,gender,
                pronunciation,variants,source,status FROM study_lexemes
                WHERE space_id=? AND sense_id=? AND deleted_at IS NULL ORDER BY language,id""",
                (SPACE, sense_id)).fetchall()
            contexts = _contexts(db, sense_id)
            lexemes = []
            for row in lexeme_rows:
                form_rows = db.execute("""SELECT id,form,features,gloss_ru,is_lemma,status FROM study_forms
                    WHERE space_id=? AND lexeme_id=? AND deleted_at IS NULL ORDER BY id""", (SPACE, row[0])).fetchall()
                forms = []
                for fr in form_rows:
                    features = json.loads(fr[2] or '{}')
                    forms.append({'id': fr[0], 'form': fr[1], 'features': features,
                                  'features_short': feature_short(features), 'features_ru': feature_ru(features),
                                  'gloss_ru': fr[3], 'is_lemma': bool(fr[4]), 'status': fr[5]})
                lexemes.append({'id': row[0], 'language': row[1], 'language_label': language_label(row[1]),
                                'lemma': row[2], 'dictionary_form': row[3], 'part_of_speech': row[4],
                                'gender': row[5], 'pronunciation': row[6], 'variants': json.loads(row[7] or '[]'),
                                'source': row[8], 'status': row[9], 'forms': forms})
            searchable = [concept_title, concept_summary, gloss, definition]
            searchable += [c['snippet'] for c in contexts] + [c['source_label'] for c in contexts]
            for lex in lexemes:
                searchable += [lex['lemma'], lex['dictionary_form'], lex['part_of_speech']]
                searchable += [form['form'] for form in lex['forms']]
            matches = []
            if needle:
                for lex in lexemes:
                    if needle in lex['lemma'].casefold() or needle in lex['dictionary_form'].casefold():
                        matches.append(f"словарная форма · {lex['lemma']}")
                    for form in lex['forms']:
                        if needle in form['form'].casefold():
                            matches.append(f"форма · {form['form']}")
                if needle in gloss.casefold():
                    matches.append('значение (RU)')
                if any(needle in c['snippet'].casefold() for c in contexts):
                    matches.append('контекст')
                if needle in concept_title.casefold() or needle in concept_summary.casefold():
                    matches.append('понятие')
                if not matches and not any(needle in (text or '').casefold() for text in searchable):
                    continue
                if not matches:
                    matches.append('описание')
            items.append({
                'concept': {'id': concept_id, 'title': concept_title, 'summary': concept_summary},
                'sense': {'id': sense_id, 'gloss_ru': gloss, 'definition': definition, 'status': sense_status},
                'lexemes': lexemes, 'contexts': contexts, 'matches': matches,
            })
    return {'query': query, 'total': len(items), 'items': items[:50]}
