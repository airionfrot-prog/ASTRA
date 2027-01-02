"""Calendar regression coverage; every test uses an isolated SQLite profile."""
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from core.adapters.storage import profile, check
from core.application.calendar import apply, snapshot as csv_snapshot
from core.application.calendar_api import handle, calendar_range, CalendarError
from core.application.agent import agent
from core.application.universe import snapshot, sync

ROOT=Path(__file__).parents[1]
def event(**fields):
    return {'title':'Конспект', 'start':'2027-01-03T08:30', 'end':'2027-01-03T09:30', **fields}


class CalendarApi(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(prefix='ASTRID calendar ')
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name)
        self.enter=profile(self.folder)
        self.db=self.enter.__enter__()
        self.addCleanup(lambda:self.enter.__exit__(None,None,None))

    def call(self,action,**kw):
        return handle(self.db,self.folder,dict(op='calendar',action=action,**kw))

    def error(self,code,action,**kw):
        with self.assertRaises(CalendarError) as got:
            self.call(action,**kw)
        self.assertEqual(got.exception.code,code)

    def test_persistent_crud_and_import_protection(self):
        made=self.call('event_create',fields=event(description='Перенести\nконспект'),request_id='same')
        retry=self.call('event_create',fields=event(description='Перенести\nконспект'),request_id='same')
        self.assertEqual(made,retry)
        ident=made['id']
        self.error('conflict','event_create',fields=event(title='Другая запись'),request_id='same')
        self.assertEqual(self.call('event_update',id=ident,revision=1,fields={'title':'Конспект'})['revision'],1)
        updated=self.call('event_update',id=ident,revision=1,fields={'title':'Перенос','location':'Кабинет 3'})
        self.assertEqual(updated['revision'],2)
        self.error('conflict','event_delete',id=ident,revision=1)
        self.assertEqual(updated['event']['description'],'Перенести\nконспект')
        apply(self.db,csv_snapshot(ROOT/'tests/fixtures/first.csv'))
        lesson=calendar_range(self.db,'2027-02-01','2027-02-02')['events'][0]
        self.assertFalse(lesson['editable'])
        self.error('protected','event_update',id=lesson['id'],revision=lesson['revision'],fields={'title':'Нельзя'})
        self.error('protected','event_delete',id=lesson['id'],revision=lesson['revision'])
        # Close and reopen the same profile to prove durable storage.
        self.enter.__exit__(None,None,None);self.enter=profile(self.folder);self.db=self.enter.__enter__()
        self.assertEqual(calendar_range(self.db,'2027-01-03','2027-01-04')['events'][0]['title'],'Перенос')
        self.assertEqual(self.call('event_delete',id=ident,revision=2),dict(id=ident,revision=3,deleted=True))
        self.assertEqual(calendar_range(self.db,'2027-01-03','2027-01-04')['events'],[])
        self.assertEqual(self.db.execute("SELECT revision FROM occurrences WHERE id=? AND deleted_at IS NOT NULL",(ident,)).fetchone(),(3,))
        check(self.db)

    def test_range_overlap_ianna_and_floating_all_day(self):
        made=self.call('event_create',fields=event(timezone='Asia/Tokyo',start='2027-01-04T00:30',end='2027-01-04T01:30'))
        holiday=self.call('event_create',fields=event(title='Каникулы',allDay=True,start='2027-01-04',end='2027-01-06',timezone='Asia/Tokyo'))
        overnight=self.call('event_create',fields=event(title='Ночью',start='2027-01-04T23:30',end='2027-01-05T00:30'))
        self.assertEqual(made['event']['startUtc'],'2027-01-03T15:30:00+00:00')
        self.assertIsNone(holiday['event']['startUtc'])
        moscow=calendar_range(self.db,'2027-01-03','2027-01-04')
        self.assertEqual([e['id'] for e in moscow['events']],[made['id']])
        self.assertEqual(moscow['events'][0]['start'],'2027-01-03T18:30:00')
        self.assertEqual(moscow['events'][0]['originalStart'],'2027-01-04T00:30:00+09:00')
        self.assertEqual(moscow['events'][0]['eventTimezone'],'Asia/Tokyo')
        self.assertEqual({e['id'] for e in calendar_range(self.db,'2027-01-05','2027-01-06')['events']},
                         {holiday['id'],overnight['id']})
        self.assertEqual(calendar_range(self.db,'2027-01-06','2027-01-07')['events'],[])
        paris=calendar_range(self.db,'2027-01-04','2027-01-05','Europe/Paris')
        self.assertEqual(next(e for e in paris['events'] if e['id']==holiday['id'])['start'],'2027-01-04')
        self.error('calendar_invalid','range',start='2027-01-03',end='2027-01-03')
        self.error('calendar_invalid','range',start='2027-01-03',end='2027-01-04',timezone='Mars/Olympus')
        self.error('calendar_invalid','event_create',fields=event(allDay=True,start='2027-01-04',end='2027-01-04'))

    def test_dst_reject_missing_clock_and_preserve_explicit_second_fold(self):
        self.error('calendar_invalid','event_create',fields=event(timezone='America/New_York',start='2027-03-14T02:30',end='2027-03-14T03:30'))
        self.error('calendar_invalid','event_create',fields=event(timezone='America/New_York',start='2027-11-07T01:30',end='2027-11-07T02:30'))
        made=self.call('event_create',fields=event(timezone='America/New_York',start='2027-11-07T01:30:00-05:00',end='2027-11-07T02:30:00-05:00'))
        self.assertEqual(made['event']['startUtc'],'2027-11-07T06:30:00+00:00')
        edited=self.call('event_update',id=made['id'],revision=1,fields={'title':'После перевода часов'})
        self.assertEqual(edited['event']['originalStart'],'2027-11-07T01:30:00-05:00')
        self.assertEqual(edited['event']['startUtc'],made['event']['startUtc'])
        newzone=self.call('event_update',id=made['id'],revision=2,fields={'timezone':'UTC'})
        self.assertEqual(newzone['event']['start'],'2027-11-07T06:30:00')

    def test_shared_organizer_and_agent_actions(self):
        sync(self.db,{'organizer':dict(rev=0,data=[{'id':'legacy','kind':2,'text':'Старая задача','date':'2027-01-03','project':'учеба'},
            {'id':'note','kind':3,'text':'Не задача','date':'2027-01-03'},
            {'id':'undated','text':'Без срока'}])})
        val=agent(self.db,dict(action='calendar_range',start='2027-01-03',end='2027-01-04'))
        self.assertEqual([t['title'] for t in val['tasks']],['Старая задача'])
        done=agent(self.db,dict(action='calendar_task_update',id='legacy',revision=1,fields={'done':True,'time':'14:00','minutes':45}))
        self.assertTrue(done['task']['done'])
        organizer=snapshot(self.db,'organizer')
        self.assertEqual(organizer['data'][0]['project'],'учеба')
        self.assertTrue(organizer['data'][0]['done'])
        self.assertEqual(organizer['data'][0]['time'],'14:00')
        made=agent(self.db,dict(action='calendar_task_create',fields={'title':'Новая','date':'2027-01-03','time':'','minutes':None},request_id='once'))
        repeat=agent(self.db,dict(action='calendar_task_create',fields={'title':'Новая','date':'2027-01-03','time':'','minutes':None},request_id='once'))
        self.assertEqual(made,repeat)
        self.error('conflict','task_delete',id='legacy',revision=1)
        self.error('calendar_invalid','task_update',id='legacy',revision=2,fields={'done':'true'})
        self.call('task_delete',id='legacy',revision=2)
        self.assertEqual(set(x['id'] for x in snapshot(self.db,'organizer')['data']),{'note','undated',made['id']})
        self.assertEqual([t['id'] for t in agent(self.db,dict(action='agenda',date='2027-01-03'))['tasks']],[made['id']])

    def series(self,form):
        payload=json.dumps(form)
        preview=self.call('series_preview',payload=payload)
        return preview,self.call('series_commit',payload=payload,token=preview['token'])

    def test_ics_weekly_dst_reimport_and_export(self):
        from core.application.ical import decode,expand
        from core.application.schedules import occurrence_values
        ics='\r\n'.join(['BEGIN:VCALENDAR','VERSION:2.0','BEGIN:VEVENT','UID:dst-test','SUMMARY:Семинар',
            'DTSTART;TZID=America/New_York:20270307T090000','DTEND;TZID=America/New_York:20270307T100000',
            'RRULE:FREQ=WEEKLY;COUNT=3','DESCRIPTION:Практика','END:VEVENT','END:VCALENDAR',''])
        form=dict(mode='import',feed='lectures',text=ics)
        self.series(form)
        rows=calendar_range(self.db,'2027-03-01','2027-04-01')['events']
        self.assertEqual([x['startUtc'][11:16] for x in rows],['14:00','13:00','13:00'])
        self.assertTrue(all(x['eventTimezone']=='America/New_York' and x['description']=='Практика' and not x['editable'] for x in rows))
        preview,_=self.series(form)
        self.assertEqual(preview['count'],0)
        self.assertEqual(calendar_range(self.db,'2027-03-01','2027-04-01')['events'],rows)
        output=self.call('ics_export',source='ics:lectures')
        spec,=decode(Path(output['path']).read_text())
        self.assertEqual(spec['tz'],'America/New_York')
        self.assertEqual([occurrence_values(spec,s)[-2][11:16] for s in expand(spec).values()],['14:00','13:00','13:00'])
        preview=self.call('series_preview',payload=json.dumps(form))
        self.call('event_create',fields=event())
        self.error('calendar_invalid','series_commit',payload=json.dumps(form),token=preview['token'])

    def test_edit_and_skip_existing_manual_series_without_losing_identity(self):
        from core.application.ical import decode,expand
        form=dict(mode='create',name='Урок',day='2027-01-03',start='09:00',end='10:00',
                  frequency='WEEKLY',count='3',room='403',group='6',subgroup='',anchor='')
        self.series(form)
        before=calendar_range(self.db,'2027-01-01','2027-02-01')['events']
        edited=self.call('event_update',id=before[1]['id'],revision=1,fields=dict(title='Новая встреча',description='детали',start='2027-01-11T09:00',end='2027-01-11T10:00'))
        self.assertEqual(edited['id'],before[1]['id'])
        self.assertTrue(edited['event']['recurring'])
        self.call('event_delete',id=before[2]['id'],revision=1)
        exported=self.call('ics_export',source='manual')
        spec,=decode(Path(exported['path']).read_text())
        slots=expand(spec)
        self.assertEqual(len(slots),2)
        self.assertEqual(slots['2027-01-10T09:00:00']['start'],'2027-01-11T09:00:00')
        self.assertEqual(slots['2027-01-10T09:00:00']['description'],'детали')
        self.assertIn('2027-01-17T09:00:00',spec['except'])

    def test_deleted_single_excluded_from_export_and_legacy_source(self):
        form=dict(mode='create',name='Одиночное',day='2027-01-03',start='09:00',end='10:00',
                  frequency='',count='1',room='',group='',subgroup='',anchor='')
        self.series(form)
        e,=calendar_range(self.db,'2027-01-03','2027-01-04')['events']
        self.call('event_delete',id=e['id'],revision=e['revision'])
        self.error('calendar_invalid','ics_export',source='manual')
        self.assertEqual(self.call('calendar_sources')['sources'],[])


class CalendarMigrationAndIPC(unittest.TestCase):
    def test_v10_upgrade_and_backup(self):
        with tempfile.TemporaryDirectory() as folder:
            folder=Path(folder)
            conn=sqlite3.connect(folder/'calendar.sqlite')
            for n in range(1,11):
                conn.executescript((ROOT/'core/migrations'/f'{n:03}.sql').read_text())
            conn.execute("""INSERT INTO occurrences(space_id,id,origin,external_key,recurrence_key,cohort,subject,room,
              start_local,end_local,tz,starts_at,ends_at,created_at,updated_at,created_by)
              VALUES('demo','old','fixture','x','k','6','Старое','41','2027-01-03T08:00:00','2027-01-03T09:00:00',
                     'Europe/Moscow','2027-01-03T05:00:00+00:00','2027-01-03T06:00:00+00:00','x','x','demo')""")
            conn.commit();conn.close()
            with profile(folder) as db:
                self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0],12)
                old,=calendar_range(db,'2027-01-03','2027-01-04')['events']
                self.assertEqual((old['id'],old['description']),('old',''))
            b,=folder.glob('backup-*.sqlite')
            c=sqlite3.connect(b);self.assertEqual(c.execute('PRAGMA user_version').fetchone()[0],10);c.close()

    def test_actual_bridge_and_standalone_json_lines(self):
        with tempfile.TemporaryDirectory() as folder:
            env={**os.environ,'ASTRID_DATA_DIR':folder}
            req={'op':'calendar','action':'event_create','fields':event()}
            result=subprocess.run([sys.executable,'-m','core.api.bridge'],input=json.dumps(req),text=True,
                                  cwd=ROOT,env=env,capture_output=True,check=True)
            data=json.loads(result.stdout);self.assertTrue(data['ok'],data)
            edited={'op':'calendar','action':'event_update','id':data['value']['id'],'revision':1,'fields':{'title':'По IPC'}}
            got=subprocess.run([sys.executable,'-c','import sys;from core.api.desktop import serve;serve(sys.argv[1])',folder],
                               input=json.dumps(edited)+'\n'+json.dumps(edited)+'\n',text=True,cwd=ROOT,
                               env=env,capture_output=True,check=True)
            first,second=map(json.loads,got.stdout.splitlines())
            self.assertEqual(first['event']['title'],'По IPC')
            self.assertEqual(second['error'],'conflict')
            r=subprocess.run([sys.executable,'-m','core.api.bridge'],input=json.dumps(dict(op='agent',action='calendar_range',start='2027-01-03',end='2027-01-04')),
                              text=True,cwd=ROOT,env=env,capture_output=True,check=True)
            output=json.loads(r.stdout);self.assertEqual(output['value']['events'][0]['title'],'По IPC')

if __name__=='__main__':
    unittest.main()
