import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class Protocol(unittest.TestCase):
    def test_pipe(self):
        with tempfile.TemporaryDirectory(prefix='Профиль IPC ') as folder:
            for first in (True,False):
                with subprocess.Popen([sys.executable,'-c',
                        'import sys;from core.api.desktop import serve;serve(sys.argv[1])',folder],
                        stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,encoding='utf8') as p:
                    def call(action,**args):
                        print(json.dumps(dict(action=action,date='2027-02-01',**args)),file=p.stdin,flush=True)
                        return json.loads(p.stdout.readline())
                    try:
                        if first:
                            for action,args in [('day',{'space_id':'other'}),('apply',{'fixture':'../private'}),('exec',{})]:
                                self.assertIn('error',call(action,**args))
                            self.assertEqual(call('preview',fixture='first')['rows'],[])
                            self.assertEqual(call('apply',fixture='first')['counts'],[2,0,0])
                            self.assertEqual(call('apply',fixture='moved')['counts'],[0,1,1])
                            self.assertEqual(call('apply',fixture='empty')['counts'],[0,0,0])
                            call('add',title='Проверка',room='А',start='08:00',end='09:00')
                            self.assertTrue((Path(folder)/call('backup')['backup']).exists())
                        rows=call('day')['rows']
                        self.assertEqual([r[2] for r in rows],['Проверка','LAT'])
                    finally:
                        p.stdin.close()
                        self.assertEqual(p.wait(timeout=5),0)
