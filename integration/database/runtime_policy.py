"""Owner-defined deny rules add restrictions; they cannot bypass mandatory approvals."""
import json
from core.application.runtime_entities import stop,txt,flag,enc,event,now
TIERS={'read','prepare','local','external','critical'}
def denied(db,tool,tier):
 if db is None:return False
 r=db.execute("SELECT 1 FROM rt_state WHERE k IN (?,?) AND json_extract(v,'$.deny')=1 LIMIT 1",('policy:tool:'+tool,'policy:class:'+tier)).fetchone()
 return bool(r)
def list_rules(db):
 return {'items':[json.loads(r[0]) for r in db.execute("SELECT v FROM rt_state WHERE k LIKE 'policy:%' ORDER BY k")],'default':{'external':'always_confirm','critical':'always_confirm','local':'confirm_for_agent','prepare':'local_only'}}
def settings(db,q,tools):
 scope=q.get('scope');name=txt(q.get('name'),90,True);deny=flag(q.get('deny'))
 if scope not in ('class','tool') or (name not in (TIERS if scope=='class' else tools)):stop('invalid_scope')
 key='policy:'+scope+':'+name
 v={'name':name,'scope':scope,'deny':deny,'updated':now()}
 db.execute('INSERT INTO rt_state VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v',(key,enc(v)));event(db,'permission.changed',data={'name':name,'scope':scope,'deny':deny})
 return v

# Preserve legacy UX; model-facing tools still honour canonical permission
# classes. Owner forms use their own protected route.
def legacy_gate(db,q):
    name=q.get('action')
    alias={'agenda':'organizer.tomorrow','calendar_range':'calendar.find_events','calendar_event_create':'calendar.create_event',
           'calendar_event_update':'calendar.create_event','calendar_event_delete':'calendar.create_event','calendar_task_create':'organizer.tomorrow',
           'calendar_task_update':'organizer.tomorrow','calendar_task_delete':'organizer.tomorrow','office_create':'slides.create' if q.get('format')=='slides' else 'document.create',
           'document_create':'document.create','document_replace':'document.edit','slide_write':'document.edit','cell_write':'document.edit',
           'office_read':'workspace.open_file','search':'memory.search','list':'memory.search','read':'memory.search','study_progress':'study.get_subject'}
    from core.application.agent_reliability import is_mutation
    known={'agenda','calendar_range','calendar_event_create','calendar_event_update','calendar_event_delete','calendar_task_create','calendar_task_update','calendar_task_delete','office_create','office_read','document_replace','slide_write','cell_write','grade_add','study_progress','memory_save','document_create','folders','courses','list','search','read','create','update','delete','restore','widgets'}
    if name not in known:stop('permission_denied')
    local='local' if is_mutation(q) else 'read'
    if denied(db,alias.get(name,name),local):stop('permission_denied')
    if name=='office_read' and denied(db,'workspace.open_file','prepare'):stop('permission_denied')
def agent_read_gate(db,action):
    aliases={'context.get':'memory.search','memory.search':'memory.search','run.get':'run.get','plan.get':'plan.get','model.select':'model.select'}
    if action in aliases and denied(db,aliases[action],'read'):stop('permission_denied')
