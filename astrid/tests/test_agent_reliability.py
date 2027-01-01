"""Independent local SQLite fixture for durable agent request semantics."""
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from statistics import median
from time import perf_counter

from core.application.agent_reliability import (
    guarded_call,is_mutation,needs_brief,ReceiptError,candidate_rows
)


class AgentReliability(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)/'test.sqlite'
        self.db=sqlite3.connect(self.path)
        self.db.execute('CREATE TABLE records(id INTEGER PRIMARY KEY, title TEXT)')
        self.db.commit()

    def tearDown(self):
        self.db.close();self.temp.cleanup()

    def create(self, title):
        with self.db:
            row=self.db.execute('INSERT INTO records(title) VALUES(?)',(title,))
        return {'id':row.lastrowid,'title':title}

    def request(self, rid='call-1', title='Задача'):
        return {'op':'agent','action':'create','space':'organizer',
                'fields':{'text':title},'request_id':rid}

    def test_completed_replay_survives_reopen(self):
        request=self.request()
        first,replayed=guarded_call(self.db,request,lambda:self.create('Задача'))
        self.assertFalse(replayed)
        self.db.close();self.db=sqlite3.connect(self.path)
        second,replayed=guarded_call(self.db,dict(reversed(list(request.items()))),lambda:self.fail('duplicate'))
        self.assertTrue(replayed);self.assertEqual(first,second)
        self.assertEqual(self.db.execute('SELECT count(*) FROM records').fetchone()[0],1)

    def test_same_id_different_arguments_refused(self):
        guarded_call(self.db,self.request(),lambda:self.create('Первое'))
        with self.assertRaisesRegex(ReceiptError,'request_conflict'):
            guarded_call(self.db,self.request(title='Другой текст'),lambda:self.fail('duplicate'))
        self.assertEqual(self.db.execute('SELECT count(*) FROM records').fetchone()[0],1)

    def test_commit_then_disconnect_never_runs_again(self):
        def commit_and_fail():
            self.create('Записано')
            raise RuntimeError('simulated dropped response after commit')
        request=self.request()
        with self.assertRaises(RuntimeError):
            guarded_call(self.db,request,commit_and_fail)
        self.db.close();self.db=sqlite3.connect(self.path)
        with self.assertRaisesRegex(ReceiptError,'mutation_status_unknown'):
            guarded_call(self.db,request,lambda:self.fail('unsafe replay'))
        self.assertEqual(self.db.execute('SELECT count(*) FROM records').fetchone()[0],1)

    def test_new_id_after_reconciliation_is_distinct(self):
        first,_=guarded_call(self.db,self.request('first'),lambda:self.create('Первое'))
        second,_=guarded_call(self.db,self.request('second'),lambda:self.create('Второе'))
        self.assertNotEqual(first['id'],second['id'])

    def test_legacy_and_invalid_ids(self):
        req=self.request();del req['request_id']
        self.assertFalse(guarded_call(self.db,req,lambda:self.create('legacy'))[1])
        with self.assertRaisesRegex(ReceiptError,'invalid'):
            guarded_call(self.db,self.request(''),lambda:self.fail('invalid ID should not write'))

    def test_read_only_has_no_receipt_or_recomputed_brief(self):
        for req in [
            {'op':'agent','action':'calendar_range'},
            {'op':'agent','action':'read'}, {'op':'agent','action':'folders'},
            {'op':'agent','action':'widgets'}, {'op':'calendar','action':'range'},
            {'op':'read'}, {'op':'status'}, {'op':'asset'}
        ]:
            self.assertFalse(is_mutation(req),req)
            self.assertFalse(needs_brief(req),req)
            self.assertEqual(guarded_call(self.db,dict(req,request_id='read'),lambda:123),(123,False))
        self.assertIsNone(self.db.execute("SELECT name FROM sqlite_master WHERE name='astrid_agent_receipts'").fetchone())
        for req in [
            {'op':'agent','action':'folders','path':['Учёба']},
            {'op':'agent','action':'widgets','visible':False},
            {'op':'agent','action':'calendar_event_create'},
            {'op':'calendar','action':'series_commit'},
            {'op':'sync'}
        ]:
            self.assertTrue(is_mutation(req),req)
            self.assertTrue(needs_brief(req),req)
        self.assertTrue(needs_brief({'op':'brief'}))

    def test_candidate_rows_preserve_scope_filter_order(self):
        self.db.execute('''CREATE TABLE astrid_objects(
            oid INTEGER PRIMARY KEY,stream TEXT,object_id TEXT,status TEXT,
            revision INTEGER,payload TEXT,modified INTEGER
        )''')
        rows=[
            (1,'memory','m','active',1,'{}',50),
            (2,'organizer','o','done',1,'{}',80),
            (3,'workspace','w','active',1,'{}',70),
            (4,'study','s','active',1,'{}',60),
            (5,'workspace','z','deleted',1,'{}',99)
        ]
        self.db.executemany('INSERT INTO astrid_objects VALUES(?,?,?,?,?,?,?)',rows)
        ids=lambda rows:[r[1] for r in rows]
        self.assertEqual(ids(candidate_rows(self.db,'study','active',True)),['w','s','m'])
        self.assertEqual(ids(candidate_rows(self.db,'all','all',True)),['z','o','w','s','m'])
        self.assertEqual(ids(candidate_rows(self.db,'workspace','active',True)),['w'])
        self.assertEqual(ids(candidate_rows(self.db,'workspace','all',False,'z')),['z'])
        self.assertEqual(ids(candidate_rows(self.db,'organizer','active',True)),[])

    def test_large_result_is_not_duplicated_in_storage(self):
        result={'text':'x'*270000}
        req=self.request()
        self.assertEqual(guarded_call(self.db,req,lambda:result),(result,False))
        self.assertIsNone(self.db.execute('SELECT response FROM astrid_agent_receipts').fetchone()[0])
        with self.assertRaisesRegex(ReceiptError,'mutation_status_unknown'):
            guarded_call(self.db,req,lambda:self.fail('must not retry'))


def benchmark_candidates():
    """Controlled SQL/JSON fixture; not a full ASTRID application benchmark."""
    db=sqlite3.connect(':memory:')
    db.execute('''CREATE TABLE astrid_objects(
        oid INTEGER PRIMARY KEY,stream TEXT,object_id TEXT,status TEXT,
        revision INTEGER,payload TEXT,modified INTEGER
    )''')
    text='Учебный материал '*120
    rows=[]
    for i in range(12000):
        stream='workspace' if i%31==0 else 'memory'
        status='active' if i%4 else 'deleted'
        rows.append((i,stream,str(i),status,1,json.dumps({'id':str(i),'text':text},ensure_ascii=False),i))
    db.executemany('INSERT INTO astrid_objects VALUES(?,?,?,?,?,?,?)',rows)
    db.execute('CREATE INDEX idx_bench ON astrid_objects(stream,status,modified DESC,oid DESC)')
    select="SELECT stream,object_id,status,revision,payload FROM astrid_objects WHERE stream IN ('memory','organizer','study','workspace') ORDER BY modified DESC,oid DESC"
    def before():
        result=[]
        for stream,rid,status,revision,payload in db.execute(select):
            row=json.loads(payload)
            if stream=='workspace' and status=='active':
                # Previous browse path built a search haystack even without terms.
                _=' '.join(str(row.get(k,'')) for k in ('id','text','name','source','project','collection','course','date','context','type')).casefold()
                result.append(rid)
                if len(result)==26: break
        return result
    def after():
        result=[]
        for stream,rid,status,revision,payload in candidate_rows(db,'workspace','active',True):
            row=json.loads(payload)
            result.append(rid)
            if len(result)==26: break
        return result
    assert before()==after()
    def measure(f):
        times=[]
        for _ in range(12):
            t=perf_counter();f();times.append((perf_counter()-t)*1000)
        return median(times)
    print(json.dumps({'fixture_rows':12000,'matched_page':26,'before_ms':round(measure(before),3),
                      'after_ms':round(measure(after),3),'semantics_equal':True},ensure_ascii=False))
    db.close()


if __name__=='__main__':
    import sys
    if '--bench' in sys.argv: benchmark_candidates()
    else: unittest.main()
