"""Owner-only OS vault. No secret values in SQLite, exports, receipts, logs or agent DTOs.

Uses explicitly selected built-in OS backend; never keyring auto discovery,
plaintext fallback, model-supplied backend or path. Credentials are scoped to
the current local profile; a moved profile needs its own credential setup.
"""
import hashlib,importlib.util,json,os,platform,re,time
from pathlib import Path
from core.application.runtime_entities import stop,txt,enc
SERVICES=('moodle','telegram-bot')
def namespace(db):
    filename=next((str(r[2]) for r in db.execute('PRAGMA database_list') if r[1]=='main' and r[2]),None)
    if not filename:stop('persistent_profile_required')
    ident=os.path.normcase(str(Path(filename).resolve()))
    return 'ASTRID.Local.'+hashlib.sha256(ident.encode()).hexdigest()[:32]
def environment(service):
    if service=='moodle':return {'token':os.environ.get('ASTRID_MOODLE_TOKEN','')}
    return {'token':os.environ.get('ASTRID_TELEGRAM_BOT_TOKEN',''),'botId':os.environ.get('ASTRID_TELEGRAM_BOT_ID','')}
def item(db,service):
    if service not in SERVICES:stop('unknown_service')
    row=db.execute('SELECT v FROM rt_state WHERE k=?',('credential:'+service,)).fetchone() if db is not None else None
    return json.loads(row[0]) if row else {'source':'environment' if environment(service).get('token') else 'none'}
def installed():
    try:
        if platform.system()=='Windows':
            from core.application.runtime_wincred import available
            return available()
        return platform.system() in ('Darwin','Linux') and importlib.util.find_spec('keyring') is not None
    except (ImportError,ValueError):return False
def vault():
    if not installed():stop('credential_vault_unavailable')
    try:
        system=platform.system()
        if system=='Windows':
            from core.application.runtime_wincred import WindowsCredentialVault
            backend=WindowsCredentialVault()
        elif system=='Darwin':
            from keyring.backends.macOS import Keyring
            backend=Keyring()
        elif system=='Linux':
            from keyring.backends.SecretService import Keyring
            backend=Keyring()
        else:stop('credential_vault_unavailable')
        if backend.priority<=0:stop('credential_vault_unavailable')
        return backend
    except Exception:stop('credential_vault_unavailable')
def validate(service,token,bot=None):
    token=txt(token,512,True)
    if service=='moodle':
        if not re.fullmatch(r'[A-Za-z0-9._~-]{16,512}',token):stop('invalid_credential')
        return {'token':token}
    b=txt(bot,19,True)
    if not re.fullmatch('[1-9][0-9]{0,18}',b) or not re.fullmatch(re.escape(b)+r':[A-Za-z0-9_-]{10,256}',token):stop('invalid_credential')
    return {'token':token,'botId':b}
def configured(db,service):
    r=item(db,service)
    if r['source']=='keychain':return installed()
    return r['source']=='environment' and bool(environment(service)['token']) and (service!='telegram-bot' or bool(environment(service)['botId']))
def bot_id(db):
    r=item(db,'telegram-bot')
    return r.get('botId','') if r['source']=='keychain' else environment('telegram-bot')['botId'] if r['source']=='environment' else ''
def values(db,service):
    r=item(db,service)
    if r['source']=='environment':return environment(service)
    if r['source']!='keychain':return {'token':'','botId':''}
    try:
        value=vault().get_password(namespace(db),service)
        if not value:stop('credential_vault_unavailable')
        x=json.loads(value);x=validate(service,x.get('token'),x.get('botId'))
        if service=='telegram-bot' and r.get('botId')!=x.get('botId'):stop('credential_account_changed')
        return x
    except Exception:stop('credential_vault_unavailable')
def status(db):
    return {'items':[{'service':s,'source':item(db,s)['source'],'configured':configured(db,s),'backendAvailable':installed(),'vaultUnlocked':None} for s in SERVICES]}
def update_marker(db,service,marker):
    db.execute('INSERT INTO rt_state VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v',('credential:'+service,enc(marker)))

def owner(db,q):
    action=q.get('action')
    if action=='credentials.status':return status(db)
    service=q.get('service')
    if service not in SERVICES:stop('unknown_service')
    db.execute('BEGIN IMMEDIATE')
    old=item(db,service)
    if old.get('pendingAt') and time.time()-old['pendingAt']<180:stop('credential_update_pending')
    if action=='credentials.set':
        if q.get('confirm')!='store-credential-in-os':stop('confirmation_required')
        val=validate(service,q.get('token'),q.get('botId'))
        # A vault operation and SQLite cannot commit atomically. First durably
        # disable this route, then lock again and update the named OS entry.
        # If interrupted, the route stays disabled until explicit owner repair;
        # no accidental fall-through to a different environment credential.
        update_marker(db,service,{'source':'disabled','vaultStored':True,'pendingAt':time.time()})
        db.commit();db.execute('BEGIN IMMEDIATE')
        try:vault().set_password(namespace(db),service,enc(val))
        except Exception:
            update_marker(db,service,{'source':'disabled','vaultStored':True});db.commit();stop('credential_vault_unavailable')
        marker={'source':'keychain',**({'botId':val['botId']} if service=='telegram-bot' else {})}
    elif action=='credentials.remove':
        if q.get('confirm')!='remove-credential-from-os':stop('confirmation_required')
        if old.get('vaultStored') or old['source']=='keychain':
            update_marker(db,service,{'source':'disabled','vaultStored':True,'pendingAt':time.time()})
            db.commit();db.execute('BEGIN IMMEDIATE')
            try:
                backend=vault()
                try:backend.delete_password(namespace(db),service)
                except Exception:
                    # Missing entries after an interrupted operation are safe;
                    # do not claim deletion unless the vault confirms absence.
                    if backend.get_password(namespace(db),service) is not None:raise
            except Exception:
                update_marker(db,service,{'source':'disabled','vaultStored':True});db.commit();stop('credential_vault_unavailable')
        marker={'source':'disabled'}
    elif action=='credentials.useEnvironment':
        if q.get('confirm')!='use-existing-environment':stop('confirmation_required')
        marker={'source':'environment','vaultStored':bool(old.get('vaultStored') or old['source']=='keychain')}
    else:stop('unknown_action')
    update_marker(db,service,marker)
    return status(db)
