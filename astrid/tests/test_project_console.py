from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
from unittest import TestCase
from unittest.mock import patch
import time,os
from core.application.project_console import handle
from core.application.runtime_entities import RuntimeProblem

class ConsoleTest(TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.base=Path(self.temp.name)
        self.root=self.base/'project';self.folder=self.base/'profile';self.root.mkdir()
        (self.root/'src').mkdir();(self.root/'src'/'ok.py').write_text('raise RuntimeError("would execute")\n')
        (self.root/'src'/'broken.py').write_text('def broken(\n')
        (self.root/'package.json').write_text('{"scripts":{"test":"touch SHOULD_NOT_EXIST"}}')
        (self.root/'secret-key.json').write_text('{"secret":"not visible"}')
        (self.base/'outside').mkdir();(self.base/'outside'/'escaped.py').write_text('pass')
        try:(self.root/'src'/'link').symlink_to(self.base/'outside',target_is_directory=True)
        except OSError:pass
        self.patch=patch.dict(os.environ,{'ASTRID_PROJECT_ROOT':str(self.root)});self.patch.start();self.addCleanup(self.patch.stop)
    def c(self,action,**kw):return handle(self.folder,{'op':'project','action':action,**kw})
    def start(self,command,cwd='.',**kw):
        return self.c('start',requestId=str(uuid4()),command=command,cwd=cwd,confirm='run-local-project-diagnostic',**kw)['job']
    def wait(self,i):
        for _ in range(300):
            r=self.c('get',id=i)['job']
            if r['state'] not in ('running','queued'):return r
            time.sleep(.025)
        self.fail('job did not terminate')
    def test_scoped_actual_process_and_receipts(self):
        self.assertTrue(self.c('catalog')['available'])
        for cmd,cwd in [('bash','.'),('tree','../outside'),('tree','/'),('tree','src/link')]:
            with self.assertRaises(RuntimeProblem):self.start(cmd,cwd)
        with self.assertRaises(RuntimeProblem):self.c('start',requestId=str(uuid4()),command='tree',cwd='.')
        q=self.start('python.syntax','src');r=self.wait(q['id'])
        self.assertEqual('completed',r['state']);self.assertEqual(1,r['result']['processed']);self.assertEqual(1,r['result']['errors']);self.assertNotIn('escaped.py',str(r))
        receipt=self.c('start',requestId=q['id'],command='python.syntax',cwd='src',confirm='run-local-project-diagnostic')['job'];self.assertEqual(q['id'],receipt['id'])
        with self.assertRaises(RuntimeProblem):self.c('start',requestId=q['id'],command='tree',cwd='src',confirm='run-local-project-diagnostic')
        tree=self.wait(self.start('tree')['id']);self.assertNotIn('secret-key',str(tree));self.assertNotIn('outside',str(tree))
        pkg=self.wait(self.start('manifests')['id']);self.assertEqual('completed',pkg['state']);self.assertIn('script names',str(pkg));self.assertNotIn('SHOULD_NOT_EXIST',str(pkg));self.assertFalse((self.root/'SHOULD_NOT_EXIST').exists())
        self.assertGreaterEqual(len(self.c('list')['items']),3)
    def test_cancel_no_arbitrary_code(self):
        for n in range(500):
            (self.root/'src'/f'f{n}.py').write_text('x=1\n'*200)
        q=self.start('python.syntax');self.c('cancel',id=q['id']);r=self.wait(q['id'])
        self.assertEqual('cancelled',r['state'])
