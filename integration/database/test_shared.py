from pathlib import Path
import tempfile,unittest,base64,hashlib
from core.adapters.storage import profile,check
from core.application.universe import sync
from core.application.library import retrieve,asset

class LibraryTests(unittest.TestCase):
 def test_visibility(self):
    with tempfile.TemporaryDirectory() as t,profile(Path(t)) as db:
        for i,k in enumerate([{'pending':True},{},{'rejected':True},{},None]):
            sync(db,{'memory':dict(rev=i,data=[dict(id='a',text='Интеграция #учёба',**k)] if k is not None else [])})
            self.assertEqual(len(retrieve(db,{'query':'интеграция'})),int(i in (1,3)))
        check(db)
 def test_links(self):
    with tempfile.TemporaryDirectory() as t,profile(Path(t)) as db:
        sync(db,{'memory':dict(rev=0,data=[dict(id='m',course='study-1',academic='material',text='конспект по теме',source='f')]),
        'workspace':dict(rev=0,data=[dict(id='f',name='Файл',tool=1,text='Введение\n---\nСтроение')]),
        'organizer':dict(rev=0,data=[dict(id='t',course='study-1',text='Сдать')])})
        self.assertEqual(sorted(x[0] for x in db.execute('select relation from astrid_connections')),['course','course','source'])
        self.assertEqual(retrieve(db,dict(query='Строение'))[0]['location'],'Слайд 2')
        self.assertEqual(retrieve(db,dict(query='конспект',space='study'))[0]['id'],'m')
 def test_asset(self):
    with tempfile.TemporaryDirectory() as t,profile(Path(t)) as db:
        b=b'local blob'
        r=dict(ref='doc:test',digest=hashlib.sha256(b).hexdigest(),mime='application/octet-stream',size=len(b),part=0)
        asset(db,dict(r,action='put',data=base64.b64encode(b).decode()))
        self.assertIsNone(asset(db,dict(r,action='stat')))
        asset(db,dict(r,action='finish'))
        self.assertEqual(base64.b64decode(asset(db,dict(r,action='get'))),b)
        with self.assertRaises(ValueError):asset(db,dict(r,action='put',ref='../../test'))
        check(db)
