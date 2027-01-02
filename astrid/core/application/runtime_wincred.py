"""Direct Windows Generic Credential manager, scoped to this application's names.

Uses only CredReadW/CredWriteW/CredDeleteW/CredFree/CredGetSessionTypes from
System32 Advapi32. Does not enumerate, migrate or read unrelated credentials.
Legacy python-keyring WinVault namespace layouts are read only for the exact
authorized service. No generic fallback or plaintext cache is used.
"""
from __future__ import annotations
import ctypes as C
import re,sys
D=C.c_uint32
B=C.c_int32
CRED_GENERIC=1
LOCAL_MACHINE=2
MAX_BLOB=2560
ERROR_NOT_FOUND=1168
class FILETIME(C.Structure):
    _fields_=[('dwLowDateTime',D),('dwHighDateTime',D)]
class CREDENTIALW(C.Structure):
    _fields_=[('Flags',D),('Type',D),('TargetName',C.c_wchar_p),('Comment',C.c_wchar_p),
              ('LastWritten',FILETIME),('CredentialBlobSize',D),('CredentialBlob',C.POINTER(C.c_ubyte)),
              ('Persist',D),('AttributeCount',D),('Attributes',C.c_void_p),('TargetAlias',C.c_wchar_p),('UserName',C.c_wchar_p)]
P=C.POINTER(CREDENTIALW)
class WinCredError(RuntimeError):pass
class WinCredAPI:
    def __init__(self,dll=None,last_error=None):
        if dll is None:
            if sys.platform!='win32':raise WinCredError('windows_required')
            # Do not let a plugin/project directory substitute the system DLL.
            dll=C.WinDLL('Advapi32.dll',use_last_error=True,winmode=0x00000800)
        self.dll=dll;self.last_error=last_error or C.get_last_error
        prototypes=[('CredReadW',[C.c_wchar_p,D,D,C.POINTER(P)],B),
                    ('CredWriteW',[P,D],B),('CredDeleteW',[C.c_wchar_p,D,D],B),
                    ('CredFree',[C.c_void_p],None),('CredGetSessionTypes',[D,C.POINTER(D)],B)]
        for name,args,result in prototypes:
            f=getattr(dll,name);f.argtypes=args;f.restype=result
    def supports_local(self):
        # Query session capability, never enumerate actual credentials.
        maximum=(D*7)()
        if not self.dll.CredGetSessionTypes(7,maximum):raise WinCredError('credential_vault_unavailable')
        return int(maximum[CRED_GENERIC])>=LOCAL_MACHINE
    def read(self,target,user):
        out=P()
        if not self.dll.CredReadW(target,CRED_GENERIC,0,C.byref(out)):
            if self.last_error()==ERROR_NOT_FOUND:return None
            raise WinCredError('credential_vault_unavailable')
        if not out:raise WinCredError('credential_vault_unavailable')
        try:
            v=out.contents
            if int(v.Type)!=CRED_GENERIC or not v.TargetName or v.TargetName.casefold()!=target.casefold() or not v.UserName:raise WinCredError('credential_vault_unavailable')
            name=v.UserName
            # The prior WinVault layout shares the namespace between our two
            # services. Never copy or decode the other service's credential.
            if name!=user:return {'username':name,'blob':None}
            size=int(v.CredentialBlobSize)
            if not 0<size<=MAX_BLOB or not v.CredentialBlob:raise WinCredError('credential_vault_unavailable')
            return {'username':name,'blob':C.string_at(v.CredentialBlob,size)}
        finally:self.dll.CredFree(C.cast(out,C.c_void_p))
    def write(self,target,user,blob):
        if not self.supports_local() or not 0<len(blob)<=MAX_BLOB:raise WinCredError('credential_vault_unavailable')
        buf=(C.c_ubyte*len(blob)).from_buffer_copy(blob);cred=CREDENTIALW()
        cred.Type=CRED_GENERIC;cred.TargetName=target;cred.UserName=user
        cred.CredentialBlobSize=len(blob);cred.CredentialBlob=C.cast(buf,C.POINTER(C.c_ubyte));cred.Persist=LOCAL_MACHINE
        try:
            if not self.dll.CredWriteW(C.byref(cred),0):raise WinCredError('credential_vault_unavailable')
        finally:C.memset(C.addressof(buf),0,len(blob))
    def delete(self,target):
        if not self.dll.CredDeleteW(target,CRED_GENERIC,0):
            if self.last_error()!=ERROR_NOT_FOUND:raise WinCredError('credential_vault_unavailable')

class WindowsCredentialVault:
    priority=5
    def __init__(self,api=None):
        self.api=api or WinCredAPI()
        if not self.api.supports_local():raise WinCredError('credential_vault_unavailable')
    @staticmethod
    def names(service,user):
        if not re.fullmatch(r'ASTRID\.Local\.[a-f0-9]{32}',service) or user not in ('moodle','telegram-bot'):raise WinCredError('invalid_credential_scope')
        return service,user+'@'+service
    @staticmethod
    def decode(blob):
        # python-keyring WinVault historically stores UTF-16; a legacy UTF-8
        # JSON value is accepted only when the exact account target matched.
        for encoding in ('utf-16','utf-8'):
            try:
                text=blob.decode(encoding).removeprefix('\ufeff')
                if text.lstrip().startswith('{'):return text
            except UnicodeError:pass
        raise WinCredError('credential_vault_unavailable')
    def get_password(self,service,user):
        base,compound=self.names(service,user)
        r=self.api.read(base,user)
        if r and r['username']==user:return self.decode(r['blob'])
        r=self.api.read(compound,user)
        if not r:return None
        if r['username']!=user:raise WinCredError('credential_vault_unavailable')
        return self.decode(r['blob'])
    def set_password(self,service,user,value):
        base,compound=self.names(service,user)
        previous=self.api.read(compound,user)
        if previous and previous['username']!=user:raise WinCredError('credential_vault_unavailable')
        # New writes use the unambiguous per-service compound target. Clean
        # stale legacy single-target copies only if they belong to this user.
        old=self.api.read(base,user)
        blob=value.encode('utf-16-le')
        self.api.write(compound,user,blob)
        if old and old['username']==user:
            current=self.api.read(base,user)
            if current!=old:raise WinCredError('credential_vault_unavailable')
            self.api.delete(base)
        check=self.api.read(compound,user)
        if not check or check['username']!=user or self.decode(check['blob'])!=value:raise WinCredError('credential_vault_unavailable')
        legacy=self.api.read(base,user)
        if legacy and legacy['username']==user:raise WinCredError('credential_vault_unavailable')
    def delete_password(self,service,user):
        base,compound=self.names(service,user)
        for target in (base,compound):
            r=self.api.read(target,user)
            if r and r['username']==user:
                if self.api.read(target,user)!=r:raise WinCredError('credential_vault_unavailable')
                self.api.delete(target)
            elif r and target==compound:raise WinCredError('credential_vault_unavailable')
        if self.get_password(service,user) is not None:raise WinCredError('credential_vault_unavailable')
def available():
    try:return WinCredAPI().supports_local()
    except Exception:return False
