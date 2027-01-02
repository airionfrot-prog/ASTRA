"""Owner-verified local model assets. No download, discovery scan, or path input
from an API/model. Fixed configured roots/roles only. Receipts bind bytes to
owner-provided SHA256, not to an inferred publisher or benchmark.
"""
from __future__ import annotations
import hashlib, json, os, re, stat, struct, time
from dataclasses import dataclass
from pathlib import Path
from importlib.util import find_spec
from core.application.runtime_entities import stop,txt,enc,now,RuntimeProblem
IDS=('embedding','tinyasr-batch','tinyasr-live')
TITLES={'embedding':'Мультиязычные эмбеддинги ONNX (CPU)','tinyasr-batch':'TinyASR: архивная расшифровка','tinyasr-live':'TinyASR: потоковая расшифровка'}
MAX_MB={'model':768,'tokenizer':32,'binary':256,'asr':128,'vad':64,'paragraph':32}
KEY='model-assets:'
@dataclass(frozen=True)
class File:
    role:str
    path:Path
    stamp:tuple

def root_for(i):
    if i=='embedding':p=os.getenv('ASTRID_EMBEDDING_DIR')
    else:p=os.getenv('ASTRID_TINYASR_ROOT') or str(Path.home()/'.dsh/dsh-runtimes/tinyasr/src-repo')
    if not p:return None
    try:
        root=Path(p).expanduser()
        return root.resolve(strict=False) if root.is_absolute() else None
    except (OSError,ValueError,RuntimeError):return None

def role_paths(i,root):
    if i=='embedding':return {'model':Path('model_quint8_avx2.onnx'),'tokenizer':Path('tokenizer.json')}
    # Same deterministic executable selection as native/DHS worker, no
    # fallback after a failed verification of the selected installation.
    suff='.exe' if os.name=='nt' else ''
    old=Path('target/release')/(('tinyasr_transcribe' if i=='tinyasr-batch' else 'tinyasr_stream')+suff)
    new=Path('target/release')/('astrid_transcribe'+suff)
    binary=old if root and (root/old).exists() else new
    paths={'binary':binary,'asr':Path('models/en-ru-uk.tzf'),'vad':Path('models/silero_vad.onnx')}
    if i=='tinyasr-batch':paths['paragraph']=Path('models/tinypar.tpar')
    return paths

def hash_text(x):return hashlib.sha256(x.encode('utf8')).hexdigest()
def stamp(st):return (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns)
def reparse(st):return bool(getattr(st,'st_file_attributes',0)&getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',0x400))
def safe_file(root,rel,role):
    p=root
    for part in rel.parts:
        p=p/part;s=p.lstat()
        if stat.S_ISLNK(s.st_mode) or reparse(s):stop('asset_unsafe_path')
    if not stat.S_ISREG(s.st_mode) or p.resolve(strict=True)!=p:stop('asset_unsafe_path')
    if not 0<s.st_size<=MAX_MB[role]*1024*1024:stop('asset_size_invalid')
    if role=='binary' and os.name!='nt' and not os.access(p,os.X_OK):stop('asset_binary_not_executable')
    return File(role,p,stamp(s))

def layout(i):
    if i not in IDS:stop('unknown_model_asset')
    root=root_for(i);paths=role_paths(i,root);roles=[];files={}
    reason=None
    for role,rel in paths.items():
        item={'role':role,'filename':rel.name,'bytes':None}
        try:
            if root is None:raise FileNotFoundError
            f=safe_file(root,rel,role);files[role]=f;item['bytes']=f.stamp[2]
        except FileNotFoundError:reason=reason or 'asset_file_missing'
        except (RuntimeProblem,OSError,ValueError,RuntimeError):reason='asset_unsafe_or_unreadable'
        roles.append(item)
    identity=hash_text(enc([str(root),{k:p.as_posix() for k,p in paths.items()}])) if root else None
    return root,identity,roles,files,reason

def deps(i):
    try:
        if i=='embedding':
            if not all(find_spec(x) for x in ('numpy','onnx','onnxruntime','tokenizers')):return 'embedding_validation_or_runtime_missing'
            v=os.getenv('ASTRID_EMBEDDING_VERSION','')
            if not 1<=len(v)<=100 or not v.strip() or any(ord(c)<32 for c in v):return 'embedding_version_required'
        elif not find_spec('onnx'):return 'onnx_validation_missing'
    except (ImportError,ValueError):return 'dependency_unavailable'
    return None

def get_receipt(db,i):
    if db is None:return None
    r=db.execute('SELECT v FROM rt_state WHERE k=?',(KEY+i,)).fetchone()
    return json.loads(r[0]) if r else None

def status(db,i):
    root,identity,roles,files,reason=layout(i);receipt=get_receipt(db,i)
    out={'id':i,'title':TITLES[i],'roles':roles,'status':'missing','reason':reason,'publisherVerified':False}
    if reason:
        if reason!='asset_file_missing':out['status']='invalid'
        return out
    d=deps(i)
    if d:out.update(status='missing',reason=d);return out
    if not receipt:out.update(status='unverified',reason='asset_verification_required');return out
    expected=receipt.get('expected',{});stamps=receipt.get('stamps',{})
    for r in roles:r['expectedSha256']=expected.get(r['role'])
    out.update(verifiedAt=receipt.get('verifiedAt'),manifestDigest=receipt.get('manifestDigest'))
    if identity!=receipt.get('identity') or set(expected)!=set(files) or any(list(f.stamp)!=stamps.get(k) for k,f in files.items()):
        out.update(status='invalid',reason='asset_changed_review_again');return out
    for r in roles:r.update(actualSha256=expected[r['role']],format=receipt.get('formats',{}).get(r['role']))
    out.update(status='ready',reason='verified_local_bytes_metadata_current')
    return out

def ready(db,i):return status(db,i)['status']=='ready'
def candidate(i):
    # Prerequisite for optional explicitly operator-selected acceptance tests.
    # Production availability ALWAYS passes db and requires a receipt.
    _,__,___,files,reason=layout(i)
    return not reason and not deps(i) and bool(files)

def bytes_checked(f,expected=None,keep=True):
    # All bytes hashed from the same descriptor. Before/after path stat and
    # fstat deny a changed/replaced file; never follow arbitrary API paths.
    h=hashlib.sha256();parts=[]
    try:
        flags=os.O_RDONLY|getattr(os,'O_BINARY',0)|getattr(os,'O_NOFOLLOW',0)
        fd=os.open(f.path,flags)
        with os.fdopen(fd,'rb') as r:
            a=os.fstat(r.fileno());check=stamp(a)
            if check!=f.stamp or not stat.S_ISREG(a.st_mode):stop('asset_changed_review_again')
            n=0
            while True:
                b=r.read(1024*1024)
                if not b:break
                n+=len(b)
                if n>f.stamp[2]:stop('asset_changed_review_again')
                h.update(b)
                if keep:parts.append(b)
            if n!=f.stamp[2] or stamp(os.fstat(r.fileno()))!=check or stamp(f.path.lstat())!=check:stop('asset_changed_review_again')
    except OSError:stop('asset_unsafe_or_unreadable')
    digest=h.hexdigest()
    if expected is not None and digest!=expected:stop('asset_digest_mismatch')
    return b''.join(parts),digest

def validate_onnx(raw):
    # Parse bytes and inspect every nested TensorProto (initializers,
    # subgraphs, attributes and sparse tensors) without loading external data.
    try:
        import onnx
        m=onnx.load_model_from_string(raw)
    except Exception:stop('asset_onnx_invalid')
    if not m.HasField('graph') or not m.graph.node or not m.graph.input or not m.graph.output or m.ir_version<=0:stop('asset_onnx_invalid')
    seen=0
    def visit(msg,depth=0):
        nonlocal seen
        seen+=1
        if depth>64 or seen>500000:stop('asset_onnx_graph_limit')
        if isinstance(msg,onnx.TensorProto) and (len(msg.external_data)>0 or msg.data_location!=onnx.TensorProto.DEFAULT):stop('asset_onnx_external_data_forbidden')
        for field,value in msg.ListFields():
            if field.type!=field.TYPE_MESSAGE:continue
            if field.is_repeated if hasattr(field,'is_repeated') else field.label==field.LABEL_REPEATED:
                for x in value:visit(x,depth+1)
            else:visit(value,depth+1)
    visit(m)
    return 'onnx-self-contained'

def format_check(role,raw):
    if role in ('model','vad'):return validate_onnx(raw)
    if role=='tokenizer':
        try:d=json.loads(raw);ok=isinstance(d,dict) and isinstance(d.get('model'),dict) and bool(d['model'].get('type'))
        except (ValueError,UnicodeError,RecursionError):ok=False
        if not ok:stop('asset_tokenizer_invalid')
        # Deserializer only, never remote code or model import.
        try:
            from tokenizers import Tokenizer
            Tokenizer.from_str(raw.decode('utf8'))
        except Exception:stop('asset_tokenizer_invalid')
        return 'tokenizer-json'
    if role=='asr':
        if len(raw)<12 or raw[:4] not in tuple(b'TZF'+bytes([x]) for x in range(49,56)) or not 1<=struct.unpack_from('<I',raw,4)[0]<=65536:stop('asset_tzf_header_invalid')
        return raw[:4].decode('ascii')+'-header'
    if role=='paragraph':
        if len(raw)<16 or raw[:8]!=b'TPAR4\0\0\0':stop('asset_tpar_header_invalid')
        n=struct.unpack_from('<I',raw,8)[0]
        if not 1<=n<=min(1024*1024,len(raw)-13):stop('asset_tpar_header_invalid')
        try:d=json.loads(raw[12:12+n]);ok=isinstance(d,dict) and isinstance(d.get('lang_list'),list) and bool(d['lang_list']) and isinstance(d.get('tensors'),list) and bool(d['tensors'])
        except (ValueError,UnicodeError,RecursionError):ok=False
        if not ok:stop('asset_tpar_header_invalid')
        return 'TPAR4-header'
    if role=='binary':
        if os.name=='nt':
            if len(raw)<64 or raw[:2]!=b'MZ':stop('asset_pe_header_invalid')
            off=struct.unpack_from('<I',raw,60)[0]
            if off<64 or off+24>len(raw) or raw[off:off+4]!=b'PE\0\0':stop('asset_pe_header_invalid')
            return 'pe-header'
        if os.sys.platform=='darwin':
            if raw[:4] not in (b'\xfe\xed\xfa\xce',b'\xce\xfa\xed\xfe',b'\xfe\xed\xfa\xcf',b'\xcf\xfa\xed\xfe',b'\xca\xfe\xba\xbe',b'\xbe\xba\xfe\xca'):stop('asset_macho_header_invalid')
            return 'macho-header'
        if len(raw)<64 or raw[:4]!=b'\x7fELF' or raw[4] not in (1,2) or raw[5] not in (1,2):stop('asset_elf_header_invalid')
        return 'elf-header'
    stop('asset_role_unknown')

def verify(db,q):
    i=q.get('assetId')
    if i not in IDS or q.get('confirm')!='verify-local-model-assets':stop('confirmation_required')
    if set(q)-{'op','action','assetId','expected','confirm','requestId'}:stop('invalid_assets_request')
    txt(q.get('requestId'),256,True)
    _,identity,roles,files,reason=layout(i)
    expected=q.get('expected')
    if not isinstance(expected,dict) or set(expected)!={r['role'] for r in roles} or any(not isinstance(x,str) or not re.fullmatch('[a-fA-F0-9]{64}',x) for x in expected.values()):stop('asset_expected_hashes_required')
    expected={k:v.lower() for k,v in expected.items()}
    if reason or deps(i):return {'asset':status(db,i),'verified':False}
    formats={};actual={}
    try:
        for role,f in files.items():
            raw,digest=bytes_checked(f,expected[role]);actual[role]=digest;formats[role]=format_check(role,raw);del raw
    except RuntimeProblem as exc:
        # Do not keep a stale 'ready' receipt after an explicit failed check.
        db.execute('DELETE FROM rt_state WHERE k=?',(KEY+i,))
        s=status(db,i);s.update(status='invalid',reason=str(exc))
        return {'asset':s,'verified':False}
    # Read stat again after validation of all roles, so the complete set matches.
    _,identity2,_,files2,reason2=layout(i)
    if reason2 or identity2!=identity or any(files2[k].stamp!=f.stamp for k,f in files.items()):stop('asset_changed_review_again')
    rec={'expected':expected,'stamps':{k:list(f.stamp) for k,f in files.items()},'identity':identity,'formats':formats,'filenames':{k:f.path.name for k,f in files.items()},'verifiedAt':now(),'manifestDigest':hash_text(enc([i,expected,formats]))}
    db.execute('INSERT OR REPLACE INTO rt_state VALUES(?,?)',(KEY+i,enc(rec)))
    out=status(db,i)
    return {'asset':out,'verified':out['status']=='ready'}

def admitted(db,i,roles=None,keep=True):
    # Heavy check at use, not at every status poll. Embedding consumes these
    # exact verified bytes. Native process adapter additionally binds root and
    # hashes its reviewed executable/weights just before launching.
    s=status(db,i)
    if s['status']!='ready':stop(s.get('reason') or 'model_asset_unverified')
    rec=get_receipt(db,i);_,identity,_,files,reason=layout(i)
    if reason or identity!=rec['identity'] or any(list(f.stamp)!=rec['stamps'].get(k) for k,f in files.items()):stop('asset_changed_review_again')
    out={}
    for k in roles or files:
        if k not in files:stop('asset_role_unknown')
        b,_=bytes_checked(files[k],rec['expected'][k],keep=keep);out[k]=b
    return out,rec

def owner(db,q):
    a=q.get('action')
    if a=='model.assets.get':
        if set(q)-{'op','action','requestId'}:stop('invalid_assets_request')
        return {'items':[status(db,i) for i in IDS]}
    if a=='model.assets.verify':
        from core.application.runtime_resources import hold
        with hold(db,'embedding' if q.get('assetId')=='embedding' else 'recording.transcribe',180):return verify(db,q)
    if a=='model.assets.forget':
        i=q.get('assetId');txt(q.get('requestId'),256,True)
        if i not in IDS or q.get('confirm')!='forget-local-model-verification':stop('confirmation_required')
        db.execute('DELETE FROM rt_state WHERE k=?',(KEY+i,))
        if i=='embedding':
            from core.application.runtime_models import evict
            evict()
        return {'asset':status(db,i),'forgotten':True}
    stop('unknown_action')
