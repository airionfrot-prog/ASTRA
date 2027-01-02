import tempfile,unittest
from uuid import uuid4
from pathlib import Path
from core.adapters.storage import profile
from core.application.runtime import handle
from core.application.runtime_entities import RuntimeProblem
from core.application.runtime_rrule import day,occurrences

def preview(rule,start,end):
    return occurrences(rule,day(start),day(end))[0]
class Recurrence(unittest.TestCase):
    def test_monthly_exceptions_and_count(self):
        r=dict(rrule='FREQ=MONTHLY;BYDAY=MO;BYSETPOS=1;COUNT=4',dtstart='2027-01-04T10:00',timezone='Europe/Moscow',exdates=['2027-02-01'],rdates=['2027-02-12T10:00'])
        self.assertEqual([x['localStart'] for x in preview(r,'2027-01-01','2027-06-01')],['2027-01-04T10:00:00','2027-02-12T10:00:00','2027-03-01T10:00:00','2027-04-05T10:00:00'])
    def test_dst_gap_fold_and_utc_until(self):
        r=dict(rrule='FREQ=DAILY;COUNT=3',dtstart='2027-03-13T02:30',timezone='America/New_York')
        self.assertEqual([x['startUtc'] for x in preview(r,'2027-03-13','2027-03-19')],['2027-03-13T07:30:00+00:00','2027-03-15T06:30:00+00:00','2027-03-16T06:30:00+00:00'])
        r.update(rrule='FREQ=DAILY;COUNT=1',dtstart='2027-11-07T01:30')
        self.assertEqual(preview(r,'2027-11-07','2027-11-08')[0]['startUtc'],'2027-11-07T05:30:00+00:00')
        r['fold']='later'
        self.assertEqual(preview(r,'2027-11-07','2027-11-08')[0]['startUtc'],'2027-11-07T06:30:00+00:00')
        r.update(rrule='FREQ=DAILY;UNTIL=20271107T060000Z')
        self.assertEqual(preview(r,'2027-11-07','2027-11-09'),[])
    def test_parity_and_bad_dense(self):
        r=dict(rrule='FREQ=WEEKLY;INTERVAL=2;BYDAY=MO,WE',dtstart='2027-01-04',timezone='Europe/Moscow')
        self.assertEqual([x['date'] for x in preview(r,'2027-01-01','2027-02-01')],['2027-01-04','2027-01-06','2027-01-18','2027-01-20'])
        for bad in ['FREQ=SECONDLY','FREQ=DAILY;COUNT=999999','FREQ=UNKNOWN','FREQ=DAILY;X=1','FREQ=DAILY;COUNT=2;UNTIL=20270130']:
            with self.assertRaises(RuntimeProblem):preview({**r,'dtstart':'2027-01-04T10:00','rrule':bad},'2027-01-04','2027-04-01')
    def test_db_owner_replay_revision_suppression(self):
        with tempfile.TemporaryDirectory() as d,profile(Path(d)) as db:
            def rpc(a,agent=False,**q):return handle(db,Path(d),dict(action=a,requestId=str(uuid4()),**q),agent=agent)
            series=rpc('entity.save',entity=dict(kind='Task',title='Practice',meta={'status':'template','subjectId':'bio','seriesRule':{'rrule':'FREQ=MONTHLY;BYDAY=MO;BYSETPOS=1','dtstart':'2027-01-04T10:00','timezone':'Europe/Moscow'}}))['entity']
            args=dict(seriesId=series['id'],start='2027-01-01',end='2027-03-01')
            with self.assertRaises(RuntimeProblem):rpc('task.series.preview',agent=True,**args)
            p=rpc('task.series.preview',**args)['items'];keys=[x['occurrenceKey'] for x in p]
            made=rpc('task.series.materialize',seriesId=series['id'],occurrences=keys)
            self.assertEqual(made['created'],2);self.assertEqual(made['items'][0]['meta']['subjectId'],'bio')
            self.assertEqual(made['items'][0]['meta']['due'],'2027-01-04T07:00:00+00:00')
            self.assertEqual(rpc('task.series.materialize',seriesId=series['id'],occurrences=keys)['reused'],2)
            a=made['items'][0];rpc('entity.delete',id=a['id'],revision=a['revision'])
            self.assertEqual(rpc('task.series.materialize',seriesId=series['id'],occurrences=keys)['suppressed'],1)
            with self.assertRaises(RuntimeProblem):rpc('task.series.materialize',seriesId=series['id'],occurrences=['2027-01-05T07:00:00+00:00'])
