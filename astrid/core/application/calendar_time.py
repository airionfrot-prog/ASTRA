"""Date, clock and IANA-zone normalization used by both local calendar channels."""
from datetime import date, datetime, time, timedelta, UTC
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import re

DEFAULT_ZONE = 'Europe/Moscow'


class CalendarError(ValueError):
    """Expected invalid request, with a stable wire error and a safe detail."""
    def __init__(self, detail, code='calendar_invalid'):
        super().__init__(detail)
        self.code = code
        self.detail = detail


def need(condition, detail, code='calendar_invalid'):
    if not condition:
        raise CalendarError(detail, code)


def day(value):
    need(isinstance(value, str) and bool(re.fullmatch(r'\d{4}-\d{2}-\d{2}', value)), 'Дата должна быть YYYY-MM-DD.')
    try:
        result = date.fromisoformat(value)
    except ValueError as exc:
        raise CalendarError('Некорректная дата.') from exc
    # Keep conversions in every IANA zone within the datetime representable range.
    need(2 <= result.year <= 9998, 'Год за пределами календаря (0002–9998).')
    return result


def tz(value=DEFAULT_ZONE):
    need(isinstance(value, str) and 1 <= len(value) <= 100 and not value.startswith(('/', '.')), 'Нужен часовой пояс IANA.')
    try:
        return ZoneInfo(value)
    except (ValueError, ZoneInfoNotFoundError) as exc:
        raise CalendarError('Неизвестный часовой пояс IANA: '+value) from exc


def localize(naive, zone, fold=None):
    """Resolve real wall time. DST gaps and unspecified folds fail explicitly."""
    candidates = []
    for f in (0, 1):
        instant = naive.replace(tzinfo=zone, fold=f)
        if instant.astimezone(UTC).astimezone(zone).replace(tzinfo=None) == naive:
            if all(instant.astimezone(UTC) != x.astimezone(UTC) for x in candidates):
                candidates.append(instant)
    need(bool(candidates), 'Местное время не существует (переход часового пояса).')
    if len(candidates) == 1:
        return candidates[0]
    need(fold in (0, 1), 'Местное время повторяется (переход часового пояса); укажите ISO-смещение, например +02:00.')
    return candidates[fold]


def instant(value, zone, fold=None):
    """ISO with offset is an instant; without offset it is a wall time in zone."""
    need(isinstance(value, str) and len(value)<=40 and bool(re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?(?:Z|[+-]\d{2}:\d{2}(?::\d{2})?)?', value)),
         'Время: YYYY-MM-DDTHH:MM[:SS] и, при необходимости, ISO-смещение.')
    day(value[:10])
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise CalendarError('Некорректное время.') from exc
    if parsed.tzinfo is not None:
        return parsed.astimezone(zone)
    return localize(parsed, zone, fold)


def utc_string(instant):
    return instant.astimezone(UTC).isoformat()


def wall_string(instant):
    return instant.replace(tzinfo=None).isoformat()


def time_fields(start, end, zone, all_day, start_fold=None, end_fold=None):
    """Canonical SQL interval: local dates/wall clocks plus absolute UTC keys."""
    if all_day:
        first,last = day(start),day(end)
        need(first < last and last-first <= timedelta(days=366), 'Последний день не включается; длительность от 1 до 366 дней.')
        # All-day dates float independently of timezone in views/export; UTC
        # columns only satisfy the legacy SQL interval invariant.
        return first.isoformat(),last.isoformat(),utc_string(datetime.combine(first,time.min,UTC)),utc_string(datetime.combine(last,time.min,UTC))
    a,b = instant(start,zone,start_fold),instant(end,zone,end_fold)
    left,right = a.astimezone(UTC),b.astimezone(UTC)
    need(left < right and right-left <= timedelta(days=366), 'Конец должен быть после начала и в пределах 366 дней.')
    return wall_string(a),wall_string(b),utc_string(a),utc_string(b)


def boundary(d, zone):
    # At local midnight transitions, choose the earliest valid instant of that
    # calendar day. A skipped day has a zero-width interval anchored to its
    # successor. Real event timestamps still require strict validation.
    naive = datetime.combine(d, time.min)
    for i in range(1441):
        candidate = naive + timedelta(minutes=i)
        try:
            return utc_string(localize(candidate,zone,0))
        except CalendarError:
            pass
    raise CalendarError('Не удалось определить границы календарного дня.')


def bounds(start, end, timezone=DEFAULT_ZONE):
    first,last = day(start),day(end)
    need(0 < (last-first).days <= 366, 'Диапазон календаря: от 1 до 366 дней, конец не включается.')
    zone = tz(timezone)
    return zone,boundary(first,zone),boundary(last,zone)

