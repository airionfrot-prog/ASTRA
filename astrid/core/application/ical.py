"""Bounded local recurrence model and the ICS interchange boundary."""
from datetime import date, datetime, timedelta, UTC
from pathlib import Path
import sys
from core.domain.lesson import ZONE
from core.application.imports import Problem
from core.application.calendar_time import DEFAULT_ZONE, CalendarError, day, tz, localize, time_fields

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


def local(value,zone=ZONE):
    if isinstance(value,datetime):
        if value.tzinfo:
            value = value.astimezone(zone).replace(tzinfo=None)
        return value.replace(microsecond=0).isoformat()
    if isinstance(value,date):
        return value.isoformat()
    raise Problem('Некорректная дата в событии.')


def parse(s):
    return date.fromisoformat(s) if len(s)==10 else datetime.fromisoformat(s)


def validate(slot, timezone=DEFAULT_ZONE):
    start,end = parse(slot['start']),parse(slot['end'])
    if type(start)!=type(end) or (isinstance(start,datetime) and (start.tzinfo or end.tzinfo)):
        raise Problem('Даты серии должны иметь одинаковый тип и местное время.')
    try:
        time_fields(slot['start'],slot['end'],tz(timezone),type(start)==date,
                    slot.get('startFold'),slot.get('endFold'))
    except CalendarError as exc:
        raise Problem(exc.detail) from exc
    if not slot['name']:
        raise Problem('Заполните название события.')
    return start,end


def expand(spec):
    timezone=spec.get('tz',DEFAULT_ZONE)
    start,end = validate(spec,timezone)
    rule = spec['rule']
    if spec['anchor'] and date.fromisoformat(spec['anchor']).weekday()!=0:
        raise Problem('Первый день учебной недели должен быть понедельником.')
    duration = end-start
    if not rule:
        if spec['except'] or spec['moves']:
            raise Problem('Исключение требует серии.')
        return {start.isoformat():{k:spec[k] for k in ('start','end','name','room','description','startFold','endFold') if k in spec}}
    if duration<=timedelta(0):
        raise Problem('Повторяющееся событие должно иметь положительную местную длительность.')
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
                                               name=spec['name'],room=spec['room'],description=spec.get('description',''),
                                               **{k:spec[k] for k in ('startFold','endFold') if k in spec}))
            moved,_ = validate(slot,timezone)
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


def description(value):
    value=str(value).strip()
    if len(value)>12000 or any(ord(c)<32 and c not in '\r\n\t' for c in value):
        raise Problem('Слишком длинное или недопустимое описание.')
    return value


def event_zone(event):
    # IANA identity is preserved, rather than flattening every imported
    # recurrence to Moscow. Floating local events retain the legacy default.
    explicit=event.get('X-ASTRID-TZ')
    if explicit:
        return tz(str(explicit))
    prop=event['DTSTART']
    key=prop.params.get('TZID')
    if key:
        return tz(str(key))
    dt=event.decoded('DTSTART')
    return tz('UTC') if isinstance(dt,datetime) and dt.tzinfo else ZONE


def event_slot(event, base=None, zone=None):
    if 'DTSTART' not in event:
        raise Problem('Нет даты начала события.')
    zone=zone or event_zone(event)
    dt = event.decoded('DTSTART')
    if 'DTEND' in event:
        end = event.decoded('DTEND')
    elif 'DURATION' in event:
        duration=event.decoded('DURATION')
        end=(dt.astimezone(UTC)+duration).astimezone(zone) if isinstance(dt,datetime) and dt.tzinfo else dt+duration
    elif type(dt)==date:
        end = dt+timedelta(days=1)
    else:
        raise Problem('Укажите время окончания занятия в ICS.')
    slot=dict(start=local(dt,zone),end=local(end,zone),name=clean(event.get('SUMMARY',(base or {}).get('name','')),200),
                room=clean(event.get('LOCATION',(base or {}).get('room','')),200),
                description=description(event.get('DESCRIPTION',(base or {}).get('description',''))))
    for label,value in [('start',dt),('end',end)]:
        if isinstance(value,datetime):
            # Zoned ICS admits the first fold by default. Explicit UTC instants
            # and ASTRID's own fold marker preserve the otherwise ambiguous time.
            fold=0
            if value.tzinfo:
                fold=value.astimezone(UTC).astimezone(zone).fold
            marker=event.get('X-ASTRID-'+label.upper()+'-FOLD')
            if marker is not None:
                fold=int(marker)
                if fold not in (0,1):raise Problem('Неверный выбор повторённого часа.')
            slot[label+'Fold']=fold
    return slot


def recurrence(rule,zone=ZONE):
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
        out['until'] = local(rule['UNTIL'][0],zone)
    if 'BYDAY' in rule:
        out['days'] = [str(d) for d in rule['BYDAY']]
    return out


def decode(text):
    try:
        return decode_calendar(text)
    except Problem:
        raise
    except CalendarError as exc:
        raise Problem(exc.detail) from exc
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
            if field in event and event[field].params.get('TZID'):
                tz(str(event[field].params['TZID']))
                if not event.decoded(field).tzinfo:
                    raise Problem('Неизвестный часовой пояс.')
        if 'RECURRENCE-ID' in event:
            overrides.append((uid,event))
            continue
        if uid in masters or str(event.get('STATUS',''))=='CANCELLED':
            raise Problem('Повторяется UID или отменена вся серия. Проверьте файл.')
        zone=event_zone(event)
        slot = event_slot(event,zone=zone)
        rule = recurrence(event.get('RRULE'),zone)
        excluded = event.get('EXDATE',[])
        if not isinstance(excluded,list):
            excluded = [excluded]
        exclusions = sorted({local(d.dt,zone) for prop in excluded for d in prop.dts})
        masters[uid] = dict(**slot,tz=zone.key,uid=uid,seq=int(event.get('SEQUENCE',0)),rule=rule,
            group=clean(event.get('X-ASTRID-GROUP','')),subgroup=clean(event.get('X-ASTRID-SUBGROUP',''),50),
            anchor=clean(event.get('X-ASTRID-ANCHOR',''),10),moves={},**{'except':exclusions})
    for uid,event in overrides:
        spec = masters.get(uid)
        if not spec or not spec['rule'] or 'RANGE' in event['RECURRENCE-ID'].params:
            raise Problem('Для переноса нужна исходная серия в том же файле.')
        zone=tz(spec.get('tz',DEFAULT_ZONE))
        key = local(event.decoded('RECURRENCE-ID'),zone)
        if key in spec['moves']:
            raise Problem('Одна дата перенесена дважды.')
        spec['seq'] = max(spec['seq'],int(event.get('SEQUENCE',0)))
        if str(event.get('STATUS',''))=='CANCELLED':
            spec['except'] = sorted(set(spec['except'])|{key})
        else:
            spec['moves'][key] = event_slot(event,spec,zone)
    if not masters:
        raise Problem('В файле нет событий. Календарь не изменён.')
    return list(masters.values())


def zoned(value,zone=ZONE,fold=0):
    dt = parse(value)
    return localize(dt,zone,fold) if isinstance(dt,datetime) else dt


def encode(specs):
    cal = Calendar()
    cal.add('prodid','-//ASTRID//Local calendar//RU')
    cal.add('version','2.0')
    stamp = datetime.now(UTC)
    zones={}
    for spec in specs:
        if len(spec['start'])>10:
            key=spec.get('tz',DEFAULT_ZONE)
            years=zones.setdefault(key,[])
            years.extend(int(x[:4]) for x in [spec['start'],spec['end'],*spec['moves']])
    for key,years in zones.items():
        zone=tz(key)
        if key!='UTC':
            cal.add_component(Timezone.from_tzinfo(zone, first_date=date(max(2,min(years)-1),1,1),
                                                   last_date=date(min(9998,max(years)+7),1,1)))
    for spec in specs:
        zone=tz(spec.get('tz',DEFAULT_ZONE))
        for key,slot in [(None,spec),*spec['moves'].items()]:
            event = Event()
            event.add('uid',spec['uid'])
            event.add('sequence',spec['seq'])
            event.add('dtstamp',stamp)
            event.add('summary',slot['name'])
            if slot['room'] or key:
                event.add('location',slot['room'])
            if slot.get('description') or key:
                event.add('description',slot.get('description',''))
            event.add('X-ASTRID-TZ',zone.key)
            for label,field in [('start','dtstart'),('end','dtend')]:
                val=zoned(slot[label],zone,slot.get(label+'Fold',0))
                if isinstance(val,datetime):
                    if val.fold:
                        event.add('X-ASTRID-'+label.upper()+'-FOLD',1)
                        if not spec['rule']:
                            val=val.astimezone(UTC)
                event.add(field,val)
            if key:
                event.add('recurrence-id',zoned(key,zone,spec.get('startFold',0)))
            else:
                for field in ('group','subgroup','anchor'):
                    if spec[field]:
                        event.add('X-ASTRID-'+field.upper(),spec[field])
                if spec['rule']:
                    rule = spec['rule'].copy()
                    if 'days' in rule:
                        rule['byday'] = rule.pop('days')
                    if 'until' in rule:
                        limit = zoned(rule['until'],zone)
                        rule['until'] = limit.astimezone(UTC) if isinstance(limit,datetime) else limit
                    event.add('rrule',rule)
                for excluded in spec['except']:
                    event.add('exdate',zoned(excluded,zone,spec.get('startFold',0)))
            cal.add_component(event)
    return cal.to_ical()
