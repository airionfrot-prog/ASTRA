"""Bounded local recurrence model and the ICS interchange boundary."""
from datetime import date, datetime, timedelta, UTC
from pathlib import Path
import sys
from core.domain.lesson import ZONE
from core.application.imports import Problem

# An optional project-local installation takes precedence over system packages.
deps = Path(__file__).resolve().parents[2] / '.deps'
if deps.is_dir() and str(deps) not in sys.path:
    sys.path.insert(0,str(deps))

from icalendar import Calendar, Event, Timezone

DAYS = ('MO','TU','WE','TH','FR','SA','SU')
LIMIT = 500


def clean(value, size=100):
    value = str(value).strip()
    if len(value)>size or any(ord(c)<32 for c in value):
        raise Problem('Слишком длинное поле или перенос строки в названии.')
    return value


def local(value):
    if isinstance(value,datetime):
        if value.tzinfo:
            value = value.astimezone(ZONE).replace(tzinfo=None)
        return value.replace(microsecond=0).isoformat()
    if isinstance(value,date):
        return value.isoformat()
    raise Problem('Некорректная дата в событии.')


def parse(s):
    return date.fromisoformat(s) if len(s)==10 else datetime.fromisoformat(s)


def validate(slot):
    start,end = parse(slot['start']),parse(slot['end'])
    if type(start)!=type(end) or start>=end or end-start>timedelta(days=366):
        raise Problem('Укажите окончание после начала, в пределах одного года.')
    if isinstance(start,datetime) and (start.tzinfo or end.tzinfo or start.date()!=end.date()):
        raise Problem('Занятие со временем должно закончиться в тот же день по Москве.')
    if not slot['name']:
        raise Problem('Заполните название события.')
    return start,end


def expand(spec):
    start,end = validate(spec)
    rule = spec['rule']
    if spec['anchor'] and date.fromisoformat(spec['anchor']).weekday()!=0:
        raise Problem('Первый день учебной недели должен быть понедельником.')
    duration = end-start
    freq = rule.get('freq')
    interval = rule.get('interval',1)
    count = rule.get('count',1 if not freq else None)
    until = rule.get('until')
    if not 1<=interval<=104 or (count is not None and not 1<=count<=LIMIT):
        raise Problem('Слишком большой интервал или число повторений.')
    if freq not in (None,'WEEKLY','DAILY') or (not count and not until):
        raise Problem('Поддерживаются ограниченные серии по дням или неделям с COUNT или UNTIL.')
    weekdays = rule.get('days') or [DAYS[start.weekday()]]
    if any(d not in DAYS for d in weekdays) or (rule.get('days') and DAYS[start.weekday()] not in weekdays):
        raise Problem('Проверьте дни недели и первую дату серии.')
    if until and (len(until)!=len(spec['start']) or until<spec['start']):
        raise Problem('Проверьте конец серии.')
    result = {}
    seen = set()
    for delta in range(1827):
        current = start+timedelta(days=delta)
        key = current.isoformat()
        if until and key>until:
            break
        if freq=='WEEKLY':
            if ((delta+start.weekday())//7)%interval or DAYS[current.weekday()] not in weekdays:
                continue
        elif freq=='DAILY' and (delta%interval or (rule.get('days') and DAYS[current.weekday()] not in weekdays)):
            continue
        seen.add(key)
        if len(seen)>LIMIT:
            raise Problem('В серии больше 500 экземпляров.')
        if key not in spec['except']:
            slot = spec['moves'].get(key,dict(start=key,end=(current+duration).isoformat(),
                                               name=spec['name'],room=spec['room']))
            moved,_ = validate(slot)
            if type(moved)!=type(start):
                raise Problem('Тип даты переноса отличается от исходной даты.')
            result[key] = slot
        if count and len(seen)>=count:
            break
    else:
        raise Problem('Окно серии ограничено пятью годами.')
    if (set(spec['except'])|set(spec['moves']))-seen or set(spec['except'])&set(spec['moves']):
        raise Problem('Дата исключения или переноса не соответствует серии.')
    return result


def event_slot(event, base=None):
    if 'DTSTART' not in event:
        raise Problem('Нет даты начала события.')
    dt = event.decoded('DTSTART')
    if 'DTEND' in event:
        end = event.decoded('DTEND')
    elif 'DURATION' in event:
        end = dt+event.decoded('DURATION')
    elif type(dt)==date:
        end = dt+timedelta(days=1)
    else:
        raise Problem('Укажите время окончания занятия в ICS.')
    return dict(start=local(dt),end=local(end),name=clean(event.get('SUMMARY',(base or {}).get('name',''))),
                room=clean(event.get('LOCATION',(base or {}).get('room',''))))


def recurrence(rule):
    if not rule:
        return {}
    if set(rule)-{'FREQ','INTERVAL','COUNT','UNTIL','BYDAY','WKST'} or str(rule.get('WKST',['MO'])[0])!='MO':
        raise Problem('Это правило повторения пока не поддерживается.')
    if 'COUNT' in rule and 'UNTIL' in rule:
        raise Problem('Укажите только одно ограничение серии.')
    out = dict(freq=str(rule['FREQ'][0]),interval=int(rule.get('INTERVAL',[1])[0]))
    if 'COUNT' in rule:
        out['count'] = int(rule['COUNT'][0])
    if 'UNTIL' in rule:
        out['until'] = local(rule['UNTIL'][0])
    if 'BYDAY' in rule:
        out['days'] = [str(d) for d in rule['BYDAY']]
    return out


def decode(text):
    try:
        return decode_calendar(text)
    except Problem:
        raise
    except Exception as exc:
        # Keep parser errors from an untrusted file inside this single IPC request.
        raise Problem('Файл ICS повреждён или содержит неподдерживаемые параметры.') from exc


def decode_calendar(text):
    if len(text.encode('utf8'))>262144:
        raise Problem('Файл больше 256 КиБ.')
    cal = Calendar.from_ical(text.lstrip('\ufeff'))
    if cal.name!='VCALENDAR' or str(cal.get('METHOD','PUBLISH')).upper()!='PUBLISH':
        raise Problem('Выберите выгрузку календаря без запросов приглашения.')
    masters, overrides = {}, []
    for event in cal.walk('VEVENT'):
        uid = clean(event.get('UID',''),255)
        if not uid or event.errors or 'RDATE' in event or 'EXRULE' in event:
            raise Problem('Нужны корректный UID и поддерживаемые даты события.')
        for field in ('DTSTART','DTEND','RECURRENCE-ID'):
            if field in event and event[field].params.get('TZID') and not event.decoded(field).tzinfo:
                raise Problem('Неизвестный часовой пояс.')
        if 'RECURRENCE-ID' in event:
            overrides.append((uid,event))
            continue
        if uid in masters or str(event.get('STATUS',''))=='CANCELLED':
            raise Problem('Повторяется UID или отменена вся серия. Проверьте файл.')
        slot = event_slot(event)
        rule = recurrence(event.get('RRULE'))
        if rule and event['DTSTART'].params.get('TZID',ZONE.key) not in (ZONE.key,'UTC','Etc/UTC'):
            raise Problem('Серии поддерживаются для Москвы и UTC.')
        excluded = event.get('EXDATE',[])
        if not isinstance(excluded,list):
            excluded = [excluded]
        exclusions = sorted({local(d.dt) for prop in excluded for d in prop.dts})
        masters[uid] = dict(**slot,uid=uid,seq=int(event.get('SEQUENCE',0)),rule=rule,
            group=clean(event.get('X-ASTRID-GROUP','')),subgroup=clean(event.get('X-ASTRID-SUBGROUP',''),50),
            anchor=clean(event.get('X-ASTRID-ANCHOR',''),10),moves={},**{'except':exclusions})
    for uid,event in overrides:
        spec = masters.get(uid)
        if not spec or not spec['rule'] or 'RANGE' in event['RECURRENCE-ID'].params:
            raise Problem('Для переноса нужна исходная серия в том же файле.')
        key = local(event.decoded('RECURRENCE-ID'))
        if key in spec['moves']:
            raise Problem('Одна дата перенесена дважды.')
        spec['seq'] = max(spec['seq'],int(event.get('SEQUENCE',0)))
        if str(event.get('STATUS',''))=='CANCELLED':
            spec['except'] = sorted(set(spec['except'])|{key})
        else:
            spec['moves'][key] = event_slot(event,spec)
    if not masters:
        raise Problem('В файле нет событий. Календарь не изменён.')
    return list(masters.values())


def zoned(value):
    dt = parse(value)
    return dt.replace(tzinfo=ZONE) if isinstance(dt,datetime) else dt


def encode(specs):
    cal = Calendar()
    cal.add('prodid','-//ASTRID//Local calendar//RU')
    cal.add('version','2.0')
    stamp = datetime.now(UTC)
    if any(len(s['start'])>10 for s in specs):
        years = [int(s['start'][:4]) for s in specs]
        cal.add_component(Timezone.from_tzinfo(ZONE, first_date=date(max(2,min(years)-1),1,1),
                                               last_date=date(min(9998,max(years)+7),1,1)))
    for spec in specs:
        for key,slot in [(None,spec),*spec['moves'].items()]:
            event = Event()
            event.add('uid',spec['uid'])
            event.add('sequence',spec['seq'])
            event.add('dtstamp',stamp)
            event.add('summary',slot['name'])
            if slot['room'] or key:
                event.add('location',slot['room'])
            event.add('dtstart',zoned(slot['start']))
            event.add('dtend',zoned(slot['end']))
            if key:
                event.add('recurrence-id',zoned(key))
            else:
                for field in ('group','subgroup','anchor'):
                    if spec[field]:
                        event.add('X-ASTRID-'+field.upper(),spec[field])
                if spec['rule']:
                    rule = spec['rule'].copy()
                    if 'days' in rule:
                        rule['byday'] = rule.pop('days')
                    if 'until' in rule:
                        limit = zoned(rule['until'])
                        rule['until'] = limit.astimezone(UTC) if isinstance(limit,datetime) else limit
                    event.add('rrule',rule)
                for excluded in spec['except']:
                    event.add('exdate',zoned(excluded))
            cal.add_component(event)
    return cal.to_ical()
