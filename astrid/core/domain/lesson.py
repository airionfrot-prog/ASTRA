from datetime import datetime, UTC
from zoneinfo import ZoneInfo

ZONE = ZoneInfo("Europe/Moscow")


def normalize(group, subject_id, start_local, end_local, tz, room):
    fields = [s.strip() for s in (group, subject_id, room)]
    if not all(0 < len(s) <= 100 for s in fields) or tz != ZONE.key:
        raise ValueError("Проверьте группу, предмет, аудиторию и часовой пояс")
    start, end = map(datetime.fromisoformat, (start_local, end_local))
    if start.tzinfo or end.tzinfo or start >= end or start.date() != end.date():
        raise ValueError("Укажите начало и конец одной пары в пределах дня")
    def utc(t):
        return t.replace(tzinfo=ZONE).astimezone(UTC).isoformat()
    return (*fields, start.isoformat(), end.isoformat(), tz, utc(start), utc(end))
