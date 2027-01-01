import sqlite3
import tempfile
import unittest
from pathlib import Path
from core.adapters.storage import profile, check, backup
from core.application.universe import sync, snapshot, search, handle


class Database(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)

    def test_upgrade(self):
        db=sqlite3.connect(self.path/'calendar.sqlite')
        for n in range(1,8):
            db.executescript((Path(__file__).parents[1]/'core/migrations'/f'{n:03}.sql').read_text(encoding='utf8'))
        db.execute("INSERT INTO text_blobs VALUES('demo','legacy',X'4142')")
        db.commit()
        db.close()
        with profile(self.path) as db:
            self.assertEqual(db.execute('SELECT content FROM text_blobs').fetchone()[0],b'AB')
            self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0],10)
            self.assertEqual(db.execute('SELECT count(*) FROM astrid_course_summary').fetchone()[0],16)
        f,=self.path.glob('backup-*.sqlite')
        db=sqlite3.connect(f)
        self.assertEqual(db.execute('PRAGMA user_version').fetchone()[0],7)
        db.close()

    def test_all(self):
        records={'memory':[dict(id='x',text='Анатомия #учёба @Ира',source='doc',course='study-1'),
                           dict(id='z',text='Прогресс',academic='progress',grades=[5,4],tests=[dict(card='A',ok=True)])],
                 'workspace':[dict(id='doc',text='текст',history=[dict(text='прошлое')])],
                 'study':[dict(id='v',text='задание')],
                 'organizer':[dict(id='a',text='Пара',date='2026-12-30',kind=2)],
                 'widgets':{'a':True},'navigation':['study']}
        with profile(self.path) as db:
            changes={k:dict(rev=0,data=v) for k,v in records.items()}
            self.assertEqual(sync(db,changes),sync(db,changes))
            self.assertEqual(len(search(db,'анатомия')),1)
            self.assertEqual(handle(db,self.path,{'op':'status'})['edges'],4)
            for view,n in [('assessments',1),('grades',2),('workspace_versions',1),('agenda',1)]:
                self.assertEqual(len(db.execute('SELECT * FROM astrid_'+view).fetchall()),n)
            check(db)
            copy=backup(db,self.path)
        with profile(self.path) as db:
            for k,v in records.items():
                self.assertEqual(snapshot(db,k)['data'],v)
            with self.assertRaisesRegex(ValueError,'conflict'):
                sync(db,{'study':dict(rev=1,data=[]),'memory':dict(rev=0,data=[])})
            self.assertEqual(snapshot(db,'study')['rev'],1)
            with self.assertRaises(ValueError):
                sync(db,{'study':dict(rev=1,data=records['study']*2)})
            sync(db,{'memory':dict(rev=1,data=[])})
            self.assertFalse(search(db,'анатомия'))
            self.assertEqual(db.execute('SELECT COUNT(*) FROM astrid_graph').fetchone()[0],0)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM astrid_versions WHERE status="deleted"').fetchone()[0],2)
        db=sqlite3.connect(copy)
        self.assertEqual(snapshot(db,'memory')['data'],records['memory'])
        db.close()

    def test_review(self):
        with profile(self.path) as db:
            for i,extra in enumerate([{'pending':True},{},{'rejected':True}]):
                sync(db,{'memory':dict(rev=i,data=[dict(id='a',text='Знание #тема',**extra)])})
                self.assertEqual(bool(search(db,'знание')),i==1)
            with self.assertRaises(ValueError):
                sync(db,{'organizer':dict(rev=0,data=[dict(id='a',text='Демо',sample=True)])})
            check(db)

