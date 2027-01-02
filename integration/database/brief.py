"""Small, bounded runtime snapshot for the ASTRID agent."""
from datetime import datetime
from core.domain.lesson import ZONE
import json


def brief(db):
    today=datetime.now(ZONE).date().isoformat()
    streams=dict(db.execute('SELECT name,revision FROM astrid_streams'))
    from core.application.runtime_policy import denied
    if denied(db,'brief','read'):return {'дата':today,'доступные_разделы':sorted(streams.keys()),'сводка':'Чтение закрыто настройкой пользователя'}
    from core.application.runtime_exclusion import criteria
    def clip(s,n):
        return ' '.join((s or '').split())[:n]
    tasks=[{'срок':day,'дело':clip(title,90)} for day,title in db.execute(f"""
        SELECT a.event_day,a.title FROM astrid_agenda a JOIN astrid_objects o ON o.object_id=a.object_id AND o.stream='organizer' WHERE a.status='active'
        AND coalesce(json_extract(o.payload,'$.private'),0)=0 AND coalesce(json_extract(o.payload,'$.excluded'),0)=0 AND {criteria(db,'o.payload')}
        ORDER BY CASE WHEN a.event_day=? THEN 0 WHEN a.event_day<? AND a.event_day!='' THEN 1
        WHEN a.event_day>? THEN 2 ELSE 3 END, abs(julianday(a.event_day)-julianday(?)),clock,a.object_id LIMIT 4
    """,(today,today,today,today))]
    projects=[clip(x[0],64) for x in db.execute(f"""
        SELECT collection FROM astrid_objects WHERE stream='workspace' AND status='active'
        AND coalesce(json_extract(payload,'$.private'),0)=0 AND coalesce(json_extract(payload,'$.excluded'),0)=0 AND {criteria(db,'payload')} AND collection NOT IN ('','Без проекта') GROUP BY collection ORDER BY max(modified) DESC,collection LIMIT 3
    """)]
    facts=[clip(x[0],240) for x in db.execute(f"""
        SELECT o.body FROM astrid_objects o JOIN astrid_graph g ON g.origin=o.oid
        WHERE o.stream='memory' AND o.status='active' AND coalesce(json_extract(o.payload,'$.private'),0)=0 AND coalesce(json_extract(o.payload,'$.excluded'),0)=0 AND {criteria(db,'o.payload')} AND g.relation='topic' AND g.target='#контекст'
        ORDER BY o.modified DESC,o.oid DESC LIMIT 4
    """)]
    courses=[x[0] for x in db.execute(f"""
        SELECT c.short_title FROM astrid_objects o JOIN astrid_courses c ON c.id=o.subject
        WHERE o.stream='memory' AND o.status='active' AND coalesce(json_extract(o.payload,'$.private'),0)=0 AND coalesce(json_extract(o.payload,'$.excluded'),0)=0 AND {criteria(db,'o.payload')} GROUP BY c.id ORDER BY max(o.modified) DESC,c.ordinal LIMIT 3
    """)]
    if denied(db,'memory.search','read'):facts=[]
    from core.application.runtime_entities import context
    view=context(db,model=True)
    # The model can ask for more through runtime_context. Never include a private selection.
    compact=dict(view['view']);compact['selection']=str(compact.get('selection',''))[:300] if not compact.get('private') else ''
    return {'активный_контекст':compact,'дата':today,'доступные_разделы':sorted(streams.keys()),'памятки':facts,
            'ближайшие_задачи':tasks,'недавние_проекты':projects,'дисциплины_с_записями':courses}
