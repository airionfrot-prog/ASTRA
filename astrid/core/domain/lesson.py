from datetime import datetime
from zoneinfo import ZoneInfo
from core.application.calendar_time import tz as zone_for, time_fields

ZONE = ZoneInfo("Europe/Moscow")


def normalize(group, subject_id, start_local, end_local, tz, room):
    fields = [s.strip() for s in (group, subject_id, room)]
    if not all(0 < len(s) <= 100 for s in fields):
        raise ValueError("Проверьте группу, предмет, аудиторию и часовой пояс")
    start, end = map(datetime.fromisoformat, (start_local, end_local))
    if start.tzinfo or end.tzinfo or start >= end or start.date() != end.date():
        raise ValueError("Укажите начало и конец одной пары в пределах дня")
    start_s,end_s,a,b=time_fields(start.isoformat(),end.isoformat(),zone_for(tz),False)
    return (*fields,start_s,end_s,tz,a,b)
