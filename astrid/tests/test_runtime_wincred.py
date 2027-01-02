"""ABI contract using real ctypes buffers/pointers, not the real credential store."""
import ctypes as C
import tempfile,unittest,os,json
from pathlib import Path
from unittest.mock import patch
from core.application.runtime_wincred import WinCredAPI,WindowsCredentialVault,CREDENTIALW,P,CRED_GENERIC,ERROR_NOT_FOUND
from core.application.runtime_credentials import values,namespace
from core.application.runtime import handle
from core.adapters.storage import profile
from core.application.runtime_entities import RuntimeProblem
class Function:
 def __init__(self,fn):self.fn=fn
 def __call__(self,*args):return self.fn(*args)
class FakeDLL:
 def __init__(self):
    self.data={};self.error=0;self.allocated=[];self.freed=0;self.read_targets=[];self.persisted=[];self.deny=False;self.maxpersist=2
    self.CredReadW=Function(self.read);self.CredWriteW=Function(self.write);self.CredDeleteW=Function(self.delete);self.CredFree=Function(self.free);self.CredGetSessionTypes=Function(self.types)
 def types(self,n,out):out[1]=self.maxpersist;return 0 if self.deny else 1
 def read(self,target,typ,flags,result):
    self.read_targets.append(target)
    if self.deny:self.error=5;return 0
    if target not in self.data:self.error=ERROR_NOT_FOUND;return 0
    user,blob=self.data[target];buf=(C.c_ubyte*len(blob)).from_buffer_copy(blob)
    v=CREDENTIALW();v.Type=typ;v.TargetName=target;v.UserName=user;v.CredentialBlobSize=len(blob);v.CredentialBlob=C.cast(buf,C.POINTER(C.c_ubyte))
    self.allocated.append((v,buf));C.cast(result,C.POINTER(P))[0]=C.pointer(v);return 1
 def write(self,ptr,flags):
    if self.deny:self.error=5;return 0
    v=C.cast(ptr,P).contents;assert v.Type==CRED_GENERIC and v.Persist==2
    self.persisted.append(v.TargetName);self.data[v.TargetName]=(v.UserName,C.string_at(v.CredentialBlob,v.CredentialBlobSize));return 1
 def delete(self,target,typ,flags):
    if self.deny:self.error=5;return 0
    if target not in self.data:self.error=ERROR_NOT_FOUND;return 0
    del self.data[target];return 1
 def free(self,ptr):self.freed+=1
 def vault(self):return WindowsCredentialVault(WinCredAPI(self,lambda:self.error))
class WinCredentialTests(unittest.TestCase):
 def test_native_buffers_legacy_compatibility_and_exact_targets(self):
    f=FakeDLL();v=f.vault();ns='ASTRID.Local.'+'a'*32
    # Stage3 keyring can place one account under service and one at compound target.
    f.data[ns]=('moodle','{"token":"legacy-fixture-not-a-key"}'.encode('utf-16-le'))
    v.set_password(ns,'telegram-bot','{"token":"12345:fixture-not-a-token","botId":"12345"}')
    self.assertEqual(json.loads(v.get_password(ns,'moodle'))['token'],'legacy-fixture-not-a-key')
    self.assertEqual(json.loads(v.get_password(ns,'telegram-bot'))['botId'],'12345')
    v.set_password(ns,'moodle','{"token":"replacement-fixture-not-a-key"}')
    self.assertNotIn(ns,f.data);self.assertEqual(json.loads(v.get_password(ns,'moodle'))['token'],'replacement-fixture-not-a-key')
    self.assertEqual(f.freed,len(f.allocated))
    self.assertTrue(all(x in (ns,'moodle@'+ns,'telegram-bot@'+ns) for x in f.read_targets))
    v.delete_password(ns,'moodle');self.assertIsNone(v.get_password(ns,'moodle'));self.assertIsNotNone(v.get_password(ns,'telegram-bot'))
    f.deny=True
    with self.assertRaises(RuntimeError):v.get_password(ns,'telegram-bot')
 def test_owner_sqlite_handoff_no_environment_fallback(self):
    f=FakeDLL()
    with tempfile.TemporaryDirectory() as tmp,profile(Path(tmp)) as db,patch.dict(os.environ,{'ASTRID_MOODLE_TOKEN':'old-environment-fixture'}),patch('core.application.runtime_credentials.vault',side_effect=f.vault),patch('core.application.runtime_credentials.installed',return_value=True):
        folder=Path(tmp);secret='window-fixture-not-a-real-token'
        result=handle(db,folder,dict(action='credentials.set',service='moodle',token=secret,confirm='store-credential-in-os'))
        self.assertNotIn(secret,str(result));self.assertEqual(values(db,'moodle')['token'],secret)
        self.assertNotIn(secret.encode(),(folder/'calendar.sqlite').read_bytes())
        self.assertEqual(f.persisted,['moodle@'+namespace(db)])
        f.deny=True
        with self.assertRaises(RuntimeProblem):values(db,'moodle')
        f.deny=False;handle(db,folder,dict(action='credentials.remove',service='moodle',confirm='remove-credential-from-os'))
        self.assertEqual(values(db,'moodle')['token'],'');self.assertEqual(f.data,{})
        f.maxpersist=1
        with self.assertRaises(RuntimeError):f.vault()
