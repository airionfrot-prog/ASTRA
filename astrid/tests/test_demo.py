import unittest
import sqlite3
import tempfile
from contextlib import closing
from apps.desktop.demo import Today, tk, ROOT, profile, backup, apply, snapshot, day, normalize, ZONE


class Demo(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='Проверка Астрид ')
        self.addCleanup(tmp.cleanup)
        self.folder = tmp.name

    def test_window_restart(self):
        for first in (True,False):
            with profile(self.folder) as db:
                w = tk.Tk()
                w.withdraw()
                try:
                    ui = Today(w,db,self.folder)
                    if first:
                        ui.fields[1].insert(0,'Латынь')
                        ui.save()
                    w.update()
                    self.assertEqual(ui.listing.size(),1)
                    self.assertIn('Латынь',ui.listing.get(0))
                finally:
                    w.destroy()

    def test_lock(self):
        with profile(self.folder):
            with self.assertRaises(RuntimeError), profile(self.folder):
                self.fail()

    def test_snapshots_and_restore(self):
        first,moved,empty = [snapshot(ROOT/'tests/fixtures'/f'{n}.csv') for n in ('first','moved','empty')]
        with profile(self.folder) as db:
            self.assertEqual(apply(db,first),[2,0,0])
            self.assertEqual(apply(db,first),[0,0,2])
            sql = "SELECT id,recurrence_key,revision,starts_at FROM occurrences WHERE external_key='stable-07'"
            old = db.execute(sql).fetchone()
            self.assertEqual(apply(db,moved,preview=True),[0,1,1])
            self.assertEqual(db.execute(sql).fetchone(),old)
            apply(db,moved)
            apply(db,empty)
            self.assertEqual(db.execute(sql).fetchone(),(*old[:2],2,'2027-02-02T07:10:00+00:00'))
            path = backup(db,self.folder)
        with closing(sqlite3.connect(path)) as restored:
            self.assertEqual(len(day(restored,'2027-02-01')),1)
            self.assertEqual(day(restored,'2027-02-02')[0][3],'A-03')

    def test_invalid_time(self):
        with self.assertRaises(ValueError):
            normalize('g','a','2027-02-01T11:00','2027-02-01T10:00',ZONE.key,'r')
