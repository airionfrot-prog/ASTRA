"""Owner-run Windows-only synthetic vault smoke; never uses a real service token.
Usage: python -m tests.windows_vault_smoke --confirm-local-fixture
"""
import sys,secrets,json
from uuid import uuid4
from core.application.runtime_wincred import WindowsCredentialVault
def main():
    if sys.platform!='win32' or sys.argv[1:]!=['--confirm-local-fixture']:
        raise SystemExit('Run only on Windows with explicit --confirm-local-fixture')
    v=WindowsCredentialVault();target='ASTRID.Local.'+uuid4().hex;user='moodle'
    if v.get_password(target,user) is not None:raise SystemExit('Unexpected existing fixture; refusing to overwrite')
    value=json.dumps({'token':'synthetic-on-device-fixture-'+secrets.token_urlsafe(24)})
    created=False
    try:
        # Set created before the call so an interrupted write is also cleaned.
        created=True;v.set_password(target,user,value)
        if v.get_password(target,user)!=value:raise RuntimeError('fixture_roundtrip_failed')
        print('Native Windows Credential Manager roundtrip: PASS (synthetic only)')
    finally:
        if created:
            v.delete_password(target,user)
            if v.get_password(target,user) is not None:raise RuntimeError('fixture_cleanup_failed')
    print('Synthetic credential cleanup: PASS')
if __name__=='__main__':main()
