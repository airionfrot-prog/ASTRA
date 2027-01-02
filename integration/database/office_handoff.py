"""Owner-only, exact-file handoff to a separately installed native office.

No discovery via PATH, shell, model tool, upload, auto-install, or remote API.
Original and candidate are immutable by this adapter; the native application is
not an OS sandbox. The owner must save/close it, inspect the candidate and then
explicitly commit a version through the browser's optimistic transaction.
"""
import base64
import hashlib
import io
import json
import math
import os
import re
import shutil
import stat
import subprocess
import tempfile
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import unquote
from uuid import UUID

from core.application.runtime_entities import stop, now

CHUNK = 384 * 1024
MIB = 1024 * 1024
MAX = 18 * MIB
ROOTS = {'docx': 'word/document.xml', 'pptx': 'ppt/presentation.xml', 'xlsx': 'xl/workbook.xml'}
CTYPES = {
    'docx':'application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml',
    'pptx':'application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml',
    'xlsx':'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml',
}
PROVIDERS = {
    'genoffice': {'title':'GenOffice','url':'https://github.com/genspark-ai/genoffice/releases',
                  'license':'Apache-2.0','names':{'genoffice','genoffice.exe'}},
    'libreoffice':{'title':'LibreOffice','url':'https://www.libreoffice.org/download/download-libreoffice/',
                   'license':'MPL-2.0 / LGPL-3.0+ components','names':{'soffice','soffice.exe'}},
}
DENY = re.compile(r'(?:^|/)(?:_xmlsignatures|activex|externalLinks|queryTables|webExtensions|customUI)(?:/|$)|(?:^|/)(?:vbaProject(?:Signature)?\.bin|connections\.xml)$|\.(?:html?|js|vbs|exe|dll|msi|ps1|svgz|xlam|docm|pptm|xlsm)$', re.I)
DANGEROUS_FORMULA = re.compile(r'(?:\b(?:WEBSERVICE|HYPERLINK|RTD|IMAGE|STOCKHISTORY|CUBEVALUE|CUBEMEMBER|CALL|REGISTER\.ID|EXEC|INDIRECT)\s*\(|\[[^\]]+\][^!]{0,100}!|(?:https?|file|ftp):|\|[^!]*!)', re.I)
SVG_TAGS = {'svg','g','defs','title','desc','path','rect','circle','ellipse','line','polyline','polygon','text','tspan','linearGradient','radialGradient','stop','clipPath','mask','pattern','symbol','use','style'}

def passive_svg(root):
    if root.tag!='{http://www.w3.org/2000/svg}svg':stop('office_active_svg')
    def safe_value(v):
        if re.search(r'@import|expression\s*\(|javascript:|https?:|file:|data:|\\',v,re.I):stop('office_active_svg')
        if any(not t.strip('\"\' ').startswith('#') for t in re.findall(r'url\s*\(([^)]*)\)',v,re.I)):stop('office_active_svg')
    for e in root.iter():
        if not e.tag.startswith('{http://www.w3.org/2000/svg}') or e.tag.rsplit('}',1)[-1] not in SVG_TAGS:stop('office_active_svg')
        for k,v in e.attrib.items():
            local=k.rsplit('}',1)[-1].lower()
            if local.startswith('on') or local in ('src','base') or local=='href' and not v.startswith('#'):stop('office_active_svg')
            safe_value(v)
        if e.tag.endswith('}style'):safe_value(e.text or '')

DANGEROUS_FIELD = re.compile(r'\b(?:DDEAUTO|DDE|INCLUDETEXT|INCLUDEPICTURE|LINK|IMPORT|DATABASE|HYPERLINK)\b', re.I)

def ident(v):
    try:
        if not isinstance(v,str) or str(UUID(v))!=v: raise ValueError()
        return v
    except (TypeError,ValueError,AttributeError): stop('invalid_office_id')

def digest(v):
    if not isinstance(v,str) or not re.fullmatch('[a-f0-9]{64}',v):stop('invalid_office_digest')
    return v

def sha(b):return hashlib.sha256(b).hexdigest()

def safe(p):
    for x in (p,*p.parents):
        try:s=x.lstat()
        except FileNotFoundError:continue
        if stat.S_ISLNK(s.st_mode) or getattr(s,'st_file_attributes',0)&0x400:stop('unsafe_office_path')

def stable(p,max_bytes=MAX):
    safe(p)
    try:
        a=p.stat()
        if not stat.S_ISREG(a.st_mode) or not 1<=a.st_size<=max_bytes or a.st_nlink!=1:stop('invalid_office_file')
        with p.open('rb') as f:
            before=os.fstat(f.fileno()); data=f.read(max_bytes+1); after=os.fstat(f.fileno())
        last=p.stat()
    except OSError:stop('office_file_missing_or_busy')
    key=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    if len(data)!=a.st_size or not key(a)==key(before)==key(after)==key(last):stop('office_file_changed_retry')
    return data

def executable_hash(p):
    safe(p)
    try:
        a=p.stat()
        if not stat.S_ISREG(a.st_mode) or not (1<=a.st_size<=512*MIB) or (os.name!='nt' and not os.access(p,os.X_OK)):stop('invalid_office_executable')
        h=hashlib.sha256()
        with p.open('rb') as f:
            magic=f.read(4);h.update(magic)
            while b:=f.read(MIB):h.update(b)
        if os.name=='nt' and magic[:2]!=b'MZ':stop('invalid_office_executable')
        if os.name!='nt' and magic!=b'\x7fELF' and magic[:2]!=b'#!':stop('invalid_office_executable')
        b=p.stat()
        if (a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns)!=(b.st_dev,b.st_ino,b.st_size,b.st_mtime_ns,b.st_ctime_ns):stop('office_executable_changed')
        return h.hexdigest()
    except OSError:stop('office_executable_unreadable')

def configured():
    key=os.getenv('ASTRID_OFFICE_EDITOR','')
    title=PROVIDERS.get(key,{}).get('title')
    if not title:return dict(status='missing',reason='configure_an_owner_installed_editor',providers=provider_list()),None
    raw=os.getenv('ASTRID_OFFICE_EXECUTABLE','');expected=os.getenv('ASTRID_OFFICE_EXECUTABLE_SHA256','')
    p=Path(raw)
    result=dict(provider=key,title=title,providers=provider_list(),nativeWindowConfirmed=False,integratedSandbox=False,privateLaunchAllowed=key=='libreoffice',profileIsolation='session-scoped' if key=='libreoffice' else 'not-verified')
    if not raw or not p.is_absolute() or '..' in p.parts or p.anchor.startswith('\\\\') or p.name.lower() not in PROVIDERS[key]['names'] or not re.fullmatch('[a-f0-9]{64}',expected):
        return dict(result,status='invalid',reason='absolute_executable_and_pinned_sha_required'),None
    try:actual=executable_hash(p)
    except Exception as e:
        from core.application.runtime_entities import RuntimeProblem
        if not isinstance(e,RuntimeProblem):raise
        return dict(result,status='invalid',reason=str(e)),None
    if actual!=expected:return dict(result,status='invalid',reason='office_executable_digest_mismatch'),None
    display=os.name=='nt' or bool(os.getenv('DISPLAY') or os.getenv('WAYLAND_DISPLAY'))
    return dict(result,status='ready' if display else 'unavailable',reason='declared_executable_bytes_verified' if display else 'native_gui_session_unavailable',sha256=actual,guiSession=display),p

def provider_list():
    return [{'id':k,'title':v['title'],'url':v['url'],'license':v['license']} for k,v in PROVIDERS.items()]

def package(data,kind,depth=0,budget=None):
    """Conservative ordinary OOXML gate; not a malware scanner, no rendering."""
    if kind not in ROOTS or not 30<=len(data)<=MAX:stop('invalid_office_package')
    if budget is None:budget=[0,0]
    parts={}
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            seen=set()
            member_names={i.filename for i in z.infolist() if not i.is_dir()}
            for item in z.infolist():
                name=item.filename; folded=name.casefold()
                budget[0]+=1;budget[1]+=item.file_size
                if (item.orig_filename!=name or budget[0]>2000 or budget[1]>56*MIB or item.file_size>16*MIB or len(name)>300
                    or not name or name.startswith('/') or '\\' in name or ':' in name
                    or any(x in ('.','..','__proto__','constructor','prototype') for x in name.split('/'))
                    or folded in seen or item.flag_bits&1 or stat.S_ISLNK(item.external_attr>>16)):
                    stop('unsafe_office_archive')
                seen.add(folded)
                if item.is_dir():continue
                if DENY.search(name):stop('office_active_or_external_content')
                b=z.read(item)
                if len(b)!=item.file_size:stop('office_archive_size_mismatch')
                parts[name]=sha(b)
                if '/embeddings/' in folded:
                    # Ordinary embedded chart workbooks are supported, OLE/other arbitrary binaries are not.
                    if depth:stop('office_embedded_active_content')
                    if folded.endswith('.xlsx'):package(b,'xlsx',depth+1,budget)
                    elif '/embeddings/_rels/' in folded and folded.endswith('.xlsx.rels'):
                        # ONLYOFFICE emits an empty relationship sidecar for a
                        # passive chart workbook. Require the exact sibling and
                        # the empty standard Relationships root; no targets.
                        peer=name.replace('/_rels/','/').removesuffix('.rels')
                        probe=b.replace(b'\x00',b'').upper()
                        if peer not in member_names or b'<!DOCTYPE' in probe or b'<!ENTITY' in probe:stop('office_embedded_active_content')
                        relroot=ET.fromstring(b)
                        if relroot.tag!='{http://schemas.openxmlformats.org/package/2006/relationships}Relationships' or len(relroot) or relroot.attrib or (relroot.text or '').strip():stop('office_embedded_active_content')
                    else:stop('office_embedded_active_content')
                if folded.endswith(('.xml','.rels','.svg')):
                    # Reject DTD/ENTITY even in UTF-16 encoded XML before parser invocation.
                    probe=b.replace(b'\x00',b'').upper()
                    if b'<!DOCTYPE' in probe or b'<!ENTITY' in probe:stop('office_xml_dtd_not_allowed')
                    root=ET.fromstring(b)
                    if folded.endswith('.svg'):
                        if b'<?XML-STYLESHEET' in probe:stop('office_active_svg')
                        passive_svg(root)
                    if folded.endswith('.rels'):
                        for rel in root.iter():
                            if rel.tag.rsplit('}',1)[-1]!='Relationship':continue
                            target=unquote(rel.attrib.get('Target','')).strip()
                            if re.search(r'oleObject|aFChunk|attachedTemplate|externalLink|activeX|webExtension|vbaProject|/control$',rel.attrib.get('Type',''),re.I):stop('office_active_or_external_content')
                            if rel.attrib.get('TargetMode','').lower()=='external' or re.match(r'^[a-z][a-z0-9+.-]*:|^//',target,re.I):
                                stop('office_external_relationship')
                            if not target or re.search(r'[\\:\x00-\x1f\x7f]|%[0-9a-fA-F]{2}',target):stop('unsafe_office_relationship')
                            path=target.split('#',1)[0].split('?',1)[0]
                            if not path:stop('unsafe_office_relationship')
                            root_dir=[] if target.startswith('/') or name=='_rels/.rels' else name.split('/')[:-2]
                            for part in path.split('/'):
                                if part in ('','.'):continue
                                if part=='..':
                                    if not root_dir:stop('unsafe_office_relationship')
                                    root_dir.pop()
                                else:root_dir.append(part)
                            if '/'.join(root_dir) not in member_names:stop('office_relationship_target_missing')
                    if name=='[Content_Types].xml':
                        for n in root:
                            if not re.search(r'macroenabled|vbaProject|activeX|oleObject',n.get('ContentType',''),re.I):continue
                            # Some official OOXML editors declare unused generic OLE .bin
                            # defaults. They represent no active content when no matching
                            # part exists. Active overrides or actual matching parts remain denied.
                            ext=n.get('Extension','').casefold()
                            if n.tag.rsplit('}',1)[-1]!='Default' or ext!='bin' or n.get('ContentType','').casefold()!='application/vnd.openxmlformats-officedocument.oleobject' or any(x.casefold().endswith('.bin') for x in member_names):stop('office_active_or_external_content')
                        if not any(n.get('PartName')=='/'+ROOTS[kind] and n.get('ContentType')==CTYPES[kind] for n in root):
                            stop('office_format_mismatch')
                    instructions=[]
                    for e in root.iter():
                        local=e.tag.rsplit('}',1)[-1]
                        if local.lower() in ('altchunk','oleobj','object','control','controlpr','externaldata','ddelink'):
                            # Native chart externalData is only the ordinary local embedded
                            # workbook and is handled by the restricted package relationship.
                            if not (local=='externalData' and '/charts/' in folded):stop('office_active_or_external_content')
                        if local=='instrText':instructions.append(e.text or '')
                        if local in ('hlinkClick','hlinkMouseOver') and any(v.lower().startswith(('ppaction://program','ppaction://macro','ppaction://ole')) for v in e.attrib.values()):stop('office_active_field')
                        if local in ('f','formula','formula1','formula2','definedName') and DANGEROUS_FORMULA.search(e.text or ''):stop('office_active_formula')
                        if local in ('instrText','fldSimple') and DANGEROUS_FIELD.search((e.text or '')+' '+' '.join(e.attrib.values())):stop('office_active_field')
                    if DANGEROUS_FIELD.search(''.join(instructions)):stop('office_active_field')
            if ROOTS[kind] not in parts or '[Content_Types].xml' not in parts or '_rels/.rels' not in parts:stop('office_format_mismatch')
    except (zipfile.BadZipFile,RuntimeError,ET.ParseError,NotImplementedError,ValueError,OSError) as exc:
        from core.application.runtime_entities import RuntimeProblem
        if isinstance(exc,RuntimeProblem):raise
        stop('invalid_office_package')
    return parts

def area(folder,i=None,create=False):
    base=Path(folder)/'owner-office';safe(base);base.mkdir(mode=0o700,parents=True,exist_ok=True)
    if i is None:return base
    p=base/ident(i);safe(p)
    if create:
        if not p.exists() and sum(1 for x in base.iterdir() if x.is_dir() and re.fullmatch('[0-9a-f-]{36}',x.name))>=24:stop('office_session_limit_archive_first')
        p.mkdir(mode=0o700,exist_ok=True)
    if not p.is_dir():stop('office_session_missing')
    return p

def atomic(p,data):
    safe(p)
    with tempfile.NamedTemporaryFile(dir=p.parent,prefix='write-',delete=False) as f:
        name=f.name;f.write(data);f.flush();os.fsync(f.fileno())
    try:os.replace(name,p)
    finally:Path(name).unlink(missing_ok=True)

def desc(p):
    d=p/'session.json';safe(d)
    try:r=json.loads(stable(d,MIB).decode('utf8'))
    except (OSError,ValueError):stop('office_session_missing')
    if not isinstance(r,dict) or r.get('sessionId')!=p.name:stop('office_session_missing')
    ident(r.get('sessionId'));ident(r.get('docId'));digest(r.get('sourceSha256'));digest(r.get('baseDigest'))
    kind=r.get('format');title=r.get('title');size=r.get('size')
    if (kind not in ROOTS or not isinstance(title,str) or not 1<=len(title)<=240 or not title.lower().endswith('.'+kind)
        or type(size)!=int or not 30<=size<=MAX or r.get('chunkSize')!=CHUNK or r.get('parts')!=math.ceil(size/CHUNK)
        or r.get('stage') not in ('uploading','prepared') or r.get('private') is not True
        or not isinstance(r.get('created'),str) or not isinstance(r.get('updated'),str)):
        stop('office_session_metadata_invalid')
    if r['stage']=='prepared':r['workingPath']=str(p/name(r,'working'))
    c=r.get('candidate')
    if c is not None:
        if not isinstance(c,dict):stop('office_session_metadata_invalid')
        h=digest(c.get('sha256'));n=c.get('size')
        if type(n)!=int or not 30<=n<=MAX or c.get('parts')!=math.ceil(n/CHUNK) or c.get('chunkSize')!=CHUNK or c.get('sourceSha256')!=r['sourceSha256'] or h==r['sourceSha256'] or c.get('changed') is not True:stop('office_session_metadata_invalid')
        for k in ('modified','added','removed'):
            if not isinstance(c.get(k),list) or len(c[k])>2000 or any(not isinstance(v,str) or len(v)>300 for v in c[k]):stop('office_session_metadata_invalid')
    permission=r.get('nonprivateReview')
    if permission is not None:
        if not isinstance(permission,dict) or permission.get('sourceSha256')!=r['sourceSha256'] or permission.get('declaredNonprivate') is not True:stop('office_session_metadata_invalid')
        digest(permission.get('workingSha256'));digest(permission.get('executableSha256'))
    return r
def write(p,r):atomic(p/'session.json',json.dumps(r,ensure_ascii=False,separators=(',',':')).encode('utf8'))
def name(r,stem):return stem+'.'+r['format']

def begin(folder,q):
    if q.get('confirm')!='prepare-office-working-copy':stop('confirmation_required')
    i=ident(q.get('requestId'));docid=ident(q.get('docId'));kind=q.get('format');title=q.get('title');size=q.get('size')
    if kind not in ROOTS or not isinstance(title,str) or not 1<=len(title)<=240 or not title.lower().endswith('.'+kind) or type(size)!=int or not 30<=size<=MAX:stop('invalid_office_copy')
    p=area(folder,i,True)
    req=dict(sessionId=i,docId=docid,title=title,format=kind,baseDigest=digest(q.get('baseDigest')),sourceSha256=digest(q.get('sha256')),size=size,parts=math.ceil(size/CHUNK),chunkSize=CHUNK)
    if (p/'session.json').exists():
        r=desc(p)
        if any(r[k]!=v for k,v in req.items()):stop('request_conflict')
        return r
    if shutil.disk_usage(p).free<size*4+32*MIB:stop('insufficient_disk')
    r=dict(req,stage='uploading',created=now(),updated=now(),private=True)
    write(p,r);return r

def put(p,r,q):
    if r['stage']!='uploading':stop('office_copy_already_sealed')
    n=q.get('part')
    if type(n)!=int or not 0<=n<r['parts']:stop('invalid_office_part')
    try:b=base64.b64decode(q.get('data',''),validate=True)
    except (ValueError,TypeError):stop('invalid_office_part')
    if len(b)!=min(CHUNK,r['size']-n*CHUNK):stop('invalid_office_part_size')
    dst=p/f'part-{n:05d}';safe(dst)
    if dst.exists():
        if stable(dst,CHUNK)!=b:stop('office_part_conflict')
    else:atomic(dst,b)
    return dict(part=n,sha256=sha(b),size=len(b))

def seal(p,r):
    if r['stage']!='uploading':
        if r['stage']=='prepared':return r
        stop('office_copy_not_uploading')
    b=b''.join(stable(p/f'part-{n:05d}',CHUNK) for n in range(r['parts']))
    if len(b)!=r['size'] or sha(b)!=r['sourceSha256']:stop('office_upload_digest_mismatch')
    parts=package(b,r['format'])
    original=p/name(r,'original');work=p/name(r,'working')
    # A previous interrupted seal can retry only if it never modified the original.
    if original.exists() and stable(original)!=b:stop('office_original_changed')
    if work.exists() and stable(work)!=b:stop('office_working_copy_changed')
    atomic(original,b);atomic(work,b)
    r.update(stage='prepared',originalParts=len(parts),updated=now(),workingPath=str(work),sourceVerified=True)
    write(p,r)
    for n in range(r['parts']):(p/f'part-{n:05d}').unlink(missing_ok=True)
    return r

def nonprivate(p,r,q):
    if r['stage']!='prepared' or q.get('confirm')!='declare-this-exact-working-copy-nonprivate-for-genoffice':stop('confirmation_required')
    status,_=configured()
    if status.get('provider')!='genoffice' or status.get('sha256')!=q.get('expectedExecutableSha256'):stop('office_executable_review_required')
    b=stable(p/name(r,'working'));package(b,r['format'])
    x=dict(declaredNonprivate=True,sourceSha256=r['sourceSha256'],workingSha256=sha(b),executableSha256=status['sha256'],reviewedAt=now())
    r['nonprivateReview']=x;write(p,r);return x

def launch(p,r,q):
    if q.get('confirm')!='open-reviewed-native-office-copy':stop('confirmation_required')
    i=ident(q.get('requestId'))
    if r['stage']!='prepared':stop('office_copy_not_prepared')
    old=r.get('launch')
    if old and old['requestId']==i:return old
    status,exe=configured()
    if status['status']!='ready' or exe is None:stop(status['reason'])
    if q.get('expectedExecutableSha256')!=status['sha256']:stop('office_executable_review_required')
    work=p/name(r,'working');working=stable(work);package(working,r['format'])
    if status['provider']=='genoffice':
        permission=r.get('nonprivateReview') or {}
        if q.get('nonprivateConsent')!='open-declared-nonprivate-copy-in-existing-genoffice-profile' or permission.get('workingSha256')!=sha(working) or permission.get('executableSha256')!=status['sha256']:
            stop('private_copy_requires_isolated_libreoffice_or_review')
    if sha(stable(p/name(r,'original')))!=r['sourceSha256']:stop('office_original_changed')
    if status['provider']=='libreoffice':
        # The LibreOffice profile is session-scoped, not the user's general profile.
        profile=p/'lo-profile';safe(profile);profile.mkdir(mode=0o700,exist_ok=True)
        args=[str(exe),'-env:UserInstallation='+profile.resolve().as_uri(),'--nologo','--norestore',str(work)]
    else:args=[str(exe),str(work)]
    # Only basic native OS/session variables; no agent/model tokens, proxy or node/preload environment.
    allow={'PATH','SYSTEMROOT','WINDIR','HOME','USER','USERNAME','USERPROFILE','APPDATA','LOCALAPPDATA','PROGRAMDATA','PROGRAMFILES','PROGRAMFILES(X86)','COMMONPROGRAMFILES','TEMP','TMP','TMPDIR','LANG','LANGUAGE','LC_ALL','LC_CTYPE','DISPLAY','WAYLAND_DISPLAY','XDG_RUNTIME_DIR','XDG_CONFIG_HOME','XDG_DATA_HOME','DBUS_SESSION_BUS_ADDRESS','XAUTHORITY','FONTCONFIG_PATH','FONTCONFIG_FILE','NUMBER_OF_PROCESSORS','COMSPEC'}
    env={k:v for k,v in os.environ.items() if k.upper() in allow}
    receipt=dict(requestId=i,provider=status['provider'],executableSha256=status['sha256'],requestedAt=now(),state='attempted',nativeWindowConfirmed=False)
    r['launch']=receipt;write(p,r)
    try:
        options={'stdin':subprocess.DEVNULL,'stdout':subprocess.DEVNULL,'stderr':subprocess.DEVNULL,'cwd':str(p),'env':env,'shell':False}
        if os.name=='nt':options['creationflags']=subprocess.CREATE_NEW_PROCESS_GROUP
        else:options['start_new_session']=True
        process=subprocess.Popen(args,**options)
        receipt.update(state='process_created',pid=process.pid)
    except OSError:receipt.update(state='process_start_failed')
    write(p,r);return receipt

def inspect(p,r,q):
    if r['stage']!='prepared' or q.get('confirm')!='inspect-native-office-saved-copy':stop('confirmation_required')
    source=stable(p/name(r,'original'));orig=package(source,r['format'])
    if sha(source)!=r['sourceSha256']:stop('office_original_changed')
    b=stable(p/name(r,'working'));after=package(b,r['format']);h=sha(b)
    if h==r['sourceSha256']:return dict(changed=False,sha256=h,sourceSha256=h)
    existing=r.get('candidate')
    # One reviewed candidate at a time; don't drop an uncommitted copy automatically.
    if existing and existing['sha256']!=h:stop('office_previous_candidate_review_or_archive')
    dst=p/f'candidate-{h}.{r["format"]}';safe(dst)
    if dst.exists() and stable(dst)!=b:stop('office_candidate_changed')
    if not dst.exists():atomic(dst,b)
    c=dict(changed=True,sha256=h,size=len(b),parts=math.ceil(len(b)/CHUNK),chunkSize=CHUNK,sourceSha256=r['sourceSha256'],
           added=sorted(after.keys()-orig.keys()),removed=sorted(orig.keys()-after.keys()),
           modified=sorted(k for k in after.keys()&orig.keys() if after[k]!=orig[k]),
           unchanged=sum(after[k]==orig[k] for k in after.keys()&orig.keys()),inspectedAt=now(),requiresReview=True)
    r.update(candidate=c,updated=now());write(p,r);return c

def candidate(p,r,q):
    c=r.get('candidate');h=digest(q.get('sha256'));n=q.get('part')
    if not c or h!=c['sha256'] or type(n)!=int or not 0<=n<c['parts']:stop('office_candidate_not_found')
    b=stable(p/f'candidate-{h}.{r["format"]}')
    if sha(b)!=h or len(b)!=c['size']:stop('office_candidate_changed')
    chunk=b[n*CHUNK:(n+1)*CHUNK]
    return dict(part=n,size=len(chunk),data=base64.b64encode(chunk).decode('ascii'),sha256=sha(chunk))

def acknowledge(p,r,q):
    c=r.get('candidate')
    if q.get('confirm')!='record-local-office-version-committed' or not c or q.get('sha256')!=c['sha256']:stop('confirmation_required')
    saved=ident(q.get('savedDocId'))
    # This is an owner UI receipt, not server-side verification of browser IndexedDB.
    if r.get('commitReceipt') and r['commitReceipt']['savedDocId']!=saved:stop('request_conflict')
    r['commitReceipt']=dict(savedDocId=saved,sha256=c['sha256'],reportedAt=now(),browserCommitReported=True)
    write(p,r);return r['commitReceipt']

def archive(folder,p,r,q):
    if q.get('confirm')!='archive-closed-office-session-without-deleting':stop('confirmation_required')
    # No deletion. Report the archive location; owner can remove it manually later.
    archive_dir=area(folder)/'archive';safe(archive_dir);archive_dir.mkdir(mode=0o700,exist_ok=True)
    dst=archive_dir/p.name;safe(dst)
    if dst.exists():stop('office_archive_exists')
    p.rename(dst);return dict(archived=True,deleted=False,archivePath=str(dst))

def handle(db,folder,q):
    action=q.get('action')
    if action=='catalog':return configured()[0]
    if action=='list':
        docid=ident(q.get('docId'));items=[]
        for p in area(folder).iterdir():
            if not re.fullmatch('[0-9a-f-]{36}',p.name) or not (p/'session.json').is_file():continue
            i=area(folder,p.name);r=desc(i)
            if r['docId']==docid:items.append(r)
        return {'items':sorted(items,key=lambda i:i['created'],reverse=True)}
    if action=='begin':return begin(folder,q)
    p=area(folder,q.get('sessionId'));r=desc(p)
    if action=='get':return r
    if action=='put':return put(p,r,q)
    if action=='seal':return seal(p,r)
    if action=='nonprivate_review':return nonprivate(p,r,q)
    if action=='launch':return launch(p,r,q)
    if action=='inspect':return inspect(p,r,q)
    if action=='candidate_get':return candidate(p,r,q)
    if action=='ack':return acknowledge(p,r,q)
    if action=='archive':return archive(folder,p,r,q)
    stop('invalid_office_action')
