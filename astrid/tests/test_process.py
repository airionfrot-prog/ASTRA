import subprocess
import sys
import tempfile
import unittest

PROBE = """
import sys
def guard(event,args):
    if event.startswith('socket.'):
        raise AssertionError(event)
sys.addaudithook(guard)
from apps.desktop.demo import Today, tk, profile
with profile(sys.argv[1]) as db:
    w = tk.Tk()
    w.withdraw()
    ui = Today(w,db,sys.argv[1])
    if sys.argv[2]=='write':
        ui.fields[1].insert(0,'Анатомия')
        ui.save()
    w.update()
    assert ui.listing.size()==1 and 'Анатомия' in ui.listing.get(0)
    w.destroy()
"""


class Processes(unittest.TestCase):
    def test_restart(self):
        with tempfile.TemporaryDirectory(prefix='Демо профиль ') as folder:
            for mode in ('write','read'):
                subprocess.run([sys.executable,'-c',PROBE,folder,mode],check=True,timeout=15)
