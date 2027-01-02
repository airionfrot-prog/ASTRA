"""Offline-only optional embeddings; trusted operator chooses weights via env.
Never auto-download, execute remote model code, or expose local paths/keys to agents.
CPU path is sequential; evict the cached model when idle. GPU memory is not assumed.
"""
import json, math, os, struct, time
from pathlib import Path
from contextlib import contextmanager
from importlib.util import find_spec
from core.application.runtime_entities import stop,txt,obj,integer,enc,native,now,filt
CAPS=('chat','reason','stt','embed','vision','ocr','tts','image','classify')
CACHE={'model':None,'since':0,'path':None}
def installed():
    p=os.getenv('ASTRID_EMBEDDING_DIR')
    return bool(p and Path(p).is_dir() and (find_spec('sentence_transformers') or (find_spec('onnxruntime') and find_spec('tokenizers') and (Path(p)/'model_quint8_avx2.onnx').is_file() and (Path(p)/'tokenizer.json').is_file())))
def trim():
    if CACHE['model'] is not None and time.monotonic()-CACHE['since']>90:CACHE.update(model=None,path=None,since=0)
def routes(db):
    trim();r=db.execute("SELECT v FROM rt_state WHERE k='routes'").fetchone()
    cfg=json.loads(r[0]) if r else {}
    return {'routes':[{'capability':c,'order':cfg.get(c,[]),'configured':bool(cfg.get(c)),'credentialsExposed':False} for c in CAPS],'localEmbeddingAvailable':installed(),'limits':{'parallelLocal':1,'ramMiB':16384,'vramMiB':8192},'modelResident':bool(CACHE['model'] is not None)}
def configure(db,q):
    data=obj(q.get('routes'));out={}
    if any(k not in CAPS for k in data):stop('invalid')
    for cap,seq in data.items():
        if not isinstance(seq,list) or len(seq)>8:stop('invalid')
        out[cap]=[]
        for value in seq:
            row=obj(value,1200)
            if set(row)-{'id','provider','local','tools','ramMiB','vramMiB','timeoutSec'}:stop('invalid')
            for k in ('local','tools'):
                if type(row.get(k,False)) is not bool:stop('invalid')
            safe={'id':txt(row.get('id'),160,True),'provider':txt(row.get('provider'),100,True),'local':row.get('local',False),'tools':row.get('tools',False),'ramMiB':integer(row.get('ramMiB',0),0,1000000),'vramMiB':integer(row.get('vramMiB',0),0,1000000),'timeoutSec':integer(row.get('timeoutSec',60),1,600)}
            out[cap].append(safe)
    db.execute("INSERT INTO rt_state VALUES('routes',?) ON CONFLICT(k) DO UPDATE SET v=excluded.v",(enc(out),));return routes(db)
def select(db,q):
    cap=q.get('capability')
    if cap not in CAPS:stop('invalid')
    cfg=next(r['order'] for r in routes(db)['routes'] if r['capability']==cap)
    # Runtime-provided model inventory (not availability inferred from a title).
    current=q.get('available',[]);tool=q.get('tools') is True;local=q.get('localOnly',True)
    if not isinstance(current,list) or any(not isinstance(x,str) for x in current):stop('invalid')
    # Static user-target ceilings plus actual host headroom, if observable.
    try:
        import psutil
        free=psutil.virtual_memory().available//1048576
    except (ImportError,OSError):free=None
    from core.application.runtime_contracts import telemetry
    gpu=telemetry();gpuFree=max((d['freeMiB'] for d in gpu['devices']),default=0) if gpu else None
    for x in cfg:
        if x['id'] not in current and x['provider']+'/'+x['id'] not in current or local and not x['local'] or tool and not x['tools']:continue
        if x['local'] and (x['ramMiB']>14336 or x['vramMiB']>7168):continue
        if x['local'] and free is not None and x['ramMiB'] and x['ramMiB']+512>free:continue
        if x['local'] and gpuFree is not None and x['vramMiB'] and x['vramMiB']+256>gpuFree:continue
        return {'model':x,'invoked':False}
    return {'model':None,'reason':'no_compatible_available_model','invoked':False}
def encode(texts):
    if not installed():stop('embedding_model_not_installed')
    trim();p=str(Path(os.environ['ASTRID_EMBEDDING_DIR']).resolve())
    try:
        if CACHE['model'] is None or CACHE['path']!=p:
            if (Path(p)/'model_quint8_avx2.onnx').is_file():
                import numpy as np,onnxruntime as ort
                from tokenizers import Tokenizer
                tok=Tokenizer.from_file(str(Path(p)/'tokenizer.json'))
                if hasattr(tok,'compile'):
                    # Official 1.x tokenizer carries the model's max=128 / pad_id=1 in its JSON.
                    tok=tok.compile()
                else:
                    tok.enable_truncation(max_length=128);tok.enable_padding(pad_id=1,pad_token='<pad>')
                ort.disable_telemetry_events()
                opt=ort.SessionOptions();opt.intra_op_num_threads=2;opt.inter_op_num_threads=1
                session=ort.InferenceSession(str(Path(p)/'model_quint8_avx2.onnx'),sess_options=opt,providers=['CPUExecutionProvider'])
                class LocalPool:
                    def encode(self,ts,**unused):
                        parts=[]
                        for at in range(0,len(ts),4):
                            batch=tok.encode_batch(ts[at:at+4]);feeds={'input_ids':np.array([r.ids for r in batch],dtype='int64'),'attention_mask':np.array([r.attention_mask for r in batch],dtype='int64'),'token_type_ids':np.array([r.type_ids for r in batch],dtype='int64')}
                            states=session.run(None,{k:feeds[k] for k in [x.name for x in session.get_inputs()]})[0]
                            mask=feeds['attention_mask'][...,None].astype('float32');mean=(states*mask).sum(axis=1)/np.maximum(mask.sum(axis=1),1e-9)
                            parts.append(mean/np.maximum(np.linalg.norm(mean,axis=1,keepdims=True),1e-12))
                        return np.concatenate(parts,axis=0)
                CACHE.update(model=LocalPool(),path=p)
            else:
                from sentence_transformers import SentenceTransformer
                CACHE.update(model=SentenceTransformer(p,device='cpu',local_files_only=True,trust_remote_code=False),path=p)
        vec=CACHE['model'].encode(texts,normalize_embeddings=True,batch_size=4,show_progress_bar=False)
        CACHE['since']=time.monotonic()
    except Exception:stop('embedding_unavailable')
    return [v.tolist() for v in vec]
def tag():
    # Explicit model-id/version required so indexes never mix models with equal dimensions.
    return txt(os.getenv('ASTRID_EMBEDDING_VERSION',''),150,True)
def indexing(db,q):
    if not installed():stop('embedding_model_not_installed')
    from core.application.runtime_exclusion import criteria
    model=tag();rows=db.execute("""SELECT e.id,e.revision,e.title,e.body FROM rt_entity e LEFT JOIN rt_vec v ON e.id=v.id
        WHERE NOT e.deleted AND NOT e.private AND """+criteria(db,'e.meta')+" AND (v.id IS NULL OR v.revision<>e.revision OR v.model<>?) ORDER BY e.id LIMIT ?",(model,integer(q.get('limit',8),1,32))).fetchall()
    if rows:
        from core.application.runtime_resources import hold
        with hold(db,'embedding',180):vecs=encode([(t+'\n'+b)[:8000] for _,__,t,b in rows])
        for (i,rev,_,__),v in zip(rows,vecs):
            if not 1<=len(v)<=8192 or not all(math.isfinite(x) for x in v):stop('embedding_invalid')
            db.execute('INSERT OR REPLACE INTO rt_vec VALUES(?,?,?,?,?)',(i,model,rev,len(v),struct.pack('<%df'%len(v),*v)))
    return {'indexed':len(rows),'model':model}
def hybrid(db,q,result):
    if not installed() or not os.getenv('ASTRID_EMBEDDING_VERSION'):return dict(result,semanticAvailable=False)
    model=tag();w,a=filt(q,db=db)
    if not db.execute('SELECT 1 FROM rt_vec WHERE model=? LIMIT 1',(model,)).fetchone():return dict(result,semanticAvailable=True,indexed=False)
    from core.application.runtime_resources import hold
    from core.application.runtime_entities import RuntimeProblem
    try:
        with hold(db,'embedding',90):query=encode([txt(q.get('query'),500,True)])[0]
    except RuntimeProblem as exc:
        if str(exc)!='resource_busy':raise
        return dict(result,mode='lexical',semanticAvailable=True,indexed=True,semanticDeferred='resource_busy')
    ranks=[]
    for i,raw in db.execute('SELECT e.id,v.vector FROM rt_vec v JOIN rt_entity e ON e.id=v.id AND e.revision=v.revision WHERE v.model=? AND v.dims=? AND '+w,[model,len(query)]+a):
        v=struct.unpack('<%df'%len(query),raw);ranks.append((sum(x*y for x,y in zip(v,query)),i))
    ranks.sort(reverse=True);scores={};hits={d['id']:d for d in result['items']}
    for rank,i in enumerate(hits):scores[i]=1/(61+rank)
    for rank,(s,i) in enumerate(ranks[:100]):
        if s<0.24:continue
        scores[i]=scores.get(i,0)+1/(61+rank)
        if i not in hits:
            item=native(db,i);m=item['meta'];hits[i]=dict(item,match='semantic',score=round(s,6),location={k:m[k] for k in ('page','timeMs','recordingId','sourceId') if k in m})
    result['items']=[hits[i] for i in sorted(scores,key=lambda i:(-scores[i],i))][:q.get('limit',40)]
    return dict(result,mode='hybrid',semanticAvailable=True,indexed=True)
