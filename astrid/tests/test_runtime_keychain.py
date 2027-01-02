import os,tempfile,unittest,json
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch
from core.adapters.storage import profile
from core.application.runtime import handle
from core.application.runtime_credentials import values,bot_id
from core.application.runtime_connectors import status
from core.application.runtime_entities import RuntimeProblem
class VaultFixture:
 def __init__(self):self.data={};self.reads=0
 def set_password(self,ns,key,value):self.data[ns,key]=value
 def get_password(self,ns,key):self.reads+=1;return self.data.get((ns,key))
 def delete_password(self,ns,key):del self.data[ns,key]
class Keychain(unittest.TestCase):
 def test_owner_credential_storage_never_receipts_and_no_silent_fallback(self):
  with tempfile.TemporaryDirectory() as d,profile(Path(d)) as db:
   f=Path(d);fake=VaultFixture();secret='fixture-token-for-vault-not-a-real-credential'
   def rpc(action,agent=False,internal=False,**q):return handle(db,f,dict(action=action,requestId=str(uuid4()),**q),agent=agent,internal=internal)
   with patch.dict(os.environ,{'ASTRID_MOODLE_TOKEN':'different-environment-fixture'}),patch('core.application.runtime_credentials.vault',return_value=fake),patch('core.application.runtime_credentials.installed',return_value=True):
    self.assertTrue(status(db)['coursoriumReadOnly'])
    with self.assertRaises(RuntimeProblem):rpc('credentials.set',agent=True,service='moodle',token=secret,confirm='store-credential-in-os')
    with self.assertRaises(RuntimeProblem):rpc('credentials.set',service='moodle',token=secret)
    out=rpc('credentials.set',service='moodle',token=secret,confirm='store-credential-in-os')
    self.assertNotIn(secret,str(out));self.assertEqual(fake.reads,0)
    self.assertEqual(values(db,'moodle')['token'],secret);self.assertEqual(fake.reads,1)
    self.assertNotIn(secret.encode(),(f/'calendar.sqlite').read_bytes())
    self.assertEqual(db.execute('SELECT count(*) FROM rt_receipt').fetchone()[0],0)
    with patch('core.application.runtime_credentials.vault',side_effect=RuntimeProblem('credential_vault_unavailable')):
     with self.assertRaisesRegex(RuntimeProblem,'credential_vault_unavailable'):values(db,'moodle')
    rpc('credentials.remove',service='moodle',confirm='remove-credential-from-os')
    self.assertFalse(status(db)['coursoriumReadOnly']);self.assertEqual(values(db,'moodle')['token'],'')
    rpc('credentials.useEnvironment',service='moodle',confirm='use-existing-environment')
    self.assertEqual(values(db,'moodle')['token'],'different-environment-fixture')
    self.assertEqual(fake.data,{})
 def test_bot_identity_preflight_does_not_read_secret(self):
  with tempfile.TemporaryDirectory() as d,profile(Path(d)) as db,patch('core.application.runtime_credentials.installed',return_value=True):
   fake=VaultFixture()
   with patch('core.application.runtime_credentials.vault',return_value=fake):
    handle(db,Path(d),dict(action='credentials.set',service='telegram-bot',token='12345:fixture-bot-credential',botId='12345',confirm='store-credential-in-os'))
    self.assertEqual(bot_id(db),'12345');self.assertEqual(fake.reads,0)

 def test_failed_vault_update_disables_old_environment_identity(self):
  with tempfile.TemporaryDirectory() as d,profile(Path(d)) as db,patch.dict(os.environ,{'ASTRID_MOODLE_TOKEN':'old-fixture'}):
   f=Path(d)
   with patch('core.application.runtime_credentials.vault',side_effect=RuntimeProblem('credential_vault_unavailable')):
    with self.assertRaises(RuntimeProblem):handle(db,f,dict(action='credentials.set',service='moodle',token='new-test-token-for-fixture',confirm='store-credential-in-os'))
   self.assertEqual(values(db,'moodle')['token'],'')
   self.assertEqual(handle(db,f,dict(action='credentials.status'))['items'][0]['source'],'disabled')
