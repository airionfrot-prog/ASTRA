import os,tempfile,unittest
from pathlib import Path
from uuid import uuid4
from core.application.runtime import handle
from core.application.runtime_entities import RuntimeProblem
from core.adapters.storage import profile
class Resource(unittest.TestCase):
 def test_internal_only_slot_and_recovery(self):
  with tempfile.TemporaryDirectory() as d,profile(Path(d)) as db:
   f=Path(d)
   def rpc(a,inside=False,**kw):return handle(db,f,dict(action=a,requestId=str(uuid4()),**kw),internal=inside)
   with self.assertRaises(RuntimeProblem):rpc('lease.acquire',kind='chat',seconds=15)
   t=rpc('lease.acquire',True,kind='chat',seconds=15)['token']
   with self.assertRaisesRegex(RuntimeProblem,'resource_busy'):rpc('lease.acquire',True,kind='reason',seconds=10)
   rpc('lease.release',True,token=str(uuid4()));self.assertEqual(rpc('system.status')['activeLocalInference']['engine'],'chat')
   j=rpc('run.enqueue',tool='photo.ocr',args={'id':'not-there'})['run']
   self.assertEqual(rpc('scheduler.tick',True)['deferred'],'resource_busy');self.assertEqual(rpc('run.get',id=j['id'])['run']['attempts'],0)
   j2=rpc('run.enqueue',tool='system.health',args={})['run']
   self.assertEqual(rpc('scheduler.tick',True)['run']['id'],j2['id']);self.assertEqual(rpc('run.get',id=j2['id'])['run']['state'],'completed')
   rpc('lease.release',True,token=t);self.assertIsNone(rpc('system.status')['activeLocalInference'])
   self.assertEqual(rpc('scheduler.tick',True)['run']['error'],'not_found')

 def test_attention_references_and_daily_dedup(self):
  from datetime import date,datetime,timedelta,timezone
  from core.application.runtime import perform,enqueue
  from core.application.runtime_flows import automation,evaluate
  from core.application.runtime_entities import save
  from core.application.calendar_api import handle as calendar
  import json
  with tempfile.TemporaryDirectory() as d,profile(Path(d)) as db:
   f=Path(d);day=datetime.now(timezone.utc).date();a=day.isoformat()
   def ev(t,st,end):return calendar(db,f,dict(op='calendar',action='event_create',fields=dict(title=t,start=a+'T'+st,end=a+'T'+end,timezone='UTC')))['id']
   e1=ev('Чтение','10:00','11:00');e2=ev('Лекция','10:30','11:30');ev('После','11:30','12:00')
   due=save(db,dict(kind='Task',title='Тетрадь',meta={'due':(day-timedelta(days=1)).isoformat()}))
   hidden=save(db,dict(kind='Task',title='Скрытое',private=True,meta={'due':a}))
   src=save(db,dict(kind='Source',title='Новый учебник'))
   # Ensure an inserted source is strictly before the instant under review.
   db.execute('UPDATE rt_entity SET created=? WHERE id=?',((datetime.now(timezone.utc)-timedelta(seconds=5)).isoformat(timespec='milliseconds'),src['id']))
   s={'date':a,'timezone':'UTC'};r=perform(db,f,'attention.review',s)
   self.assertEqual(len([x for x in r['items'] if x['kind']=='calendar_overlap']),1)
   self.assertEqual(set(r['items'][0]['ids']),{e1,e2})
   self.assertTrue(any(x['kind']=='past_due' and due['id'] in x['ids'] for x in r['items']))
   self.assertTrue(any(x['kind']=='material_added' and src['id'] in x['ids'] for x in r['items']))
   self.assertNotIn(hidden['id'],str(r));self.assertFalse(r['sent'])
   m=automation(db,{'title':'Локальный обзор','trigger':'daily_review','timezone':'UTC','hour':0})
   self.assertTrue(evaluate(db,enqueue));self.assertIsNone(evaluate(db,enqueue))
   self.assertEqual(db.execute('SELECT tool FROM rt_run WHERE parent=?',(m['id'],)).fetchall(),[('attention.review',)])
