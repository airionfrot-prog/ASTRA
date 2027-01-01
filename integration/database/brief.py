"""Small, bounded runtime snapshot for the ASTRID agent."""
from datetime import datetime
from core.domain.lesson import ZONE
import json


def brief(db):
    today=datetime.now(ZONE).date().isoformat()
    streams=dict(db.execute('SELECT name,revision FROM astrid_streams'))
    def clip(s,n):
        return ' '.join((s or '').split())[:n]
    tasks=[{'срок':day,'дело':clip(title,90)} for day,title in db.execute("""
        SELECT event_day,title FROM astrid_agenda WHERE status='active'
        ORDER BY CASE WHEN event_day=? THEN 0 WHEN event_day<? AND event_day!='' THEN 1
        WHEN event_day>? THEN 2 ELSE 3 END, abs(julianday(event_day)-julianday(?)),clock,object_id LIMIT 4
    """,(today,today,today,today))]
    projects=[clip(x[0],64) for x in db.execute("""
        SELECT collection FROM astrid_objects WHERE stream='workspace' AND status='active'
        AND collection NOT IN ('','Без проекта') GROUP BY collection ORDER BY max(modified) DESC,collection LIMIT 3
    """)]
    facts=[clip(x[0],240) for x in db.execute("""
        SELECT o.body FROM astrid_objects o JOIN astrid_graph g ON g.origin=o.oid
        WHERE o.stream='memory' AND o.status='active' AND g.relation='topic' AND g.target='#контекст'
        ORDER BY o.modified DESC,o.oid DESC LIMIT 4
    """)]
    courses=[x[0] for x in db.execute("""
        SELECT c.short_title FROM astrid_objects o JOIN astrid_courses c ON c.id=o.subject
        WHERE o.stream='memory' AND o.status='active' GROUP BY c.id ORDER BY max(o.modified) DESC,c.ordinal LIMIT 3
    """)]
    return {'дата':today,'доступные_разделы':sorted(streams.keys()),'памятки':facts,
            'ближайшие_задачи':tasks,'недавние_проекты':projects,'дисциплины_с_записями':courses}
