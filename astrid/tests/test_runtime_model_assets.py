"""Real synthetic ONNX inference and owner-only integrity receipts; no model download."""
import hashlib,json,os,tempfile,unittest,struct
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
from importlib.util import find_spec
from core.adapters.storage import profile
from core.application.runtime import handle
from core.application import runtime_assets as a,runtime_models as models,runtime_resources as resources
from core.application.runtime_entities import RuntimeProblem
HAS=all(find_spec(x) for x in ('onnx','onnxruntime','tokenizers'))

def fixture_graph(external=False):
    import onnx
    from onnx import helper,TensorProto
    inputs=[helper.make_tensor_value_info(x,TensorProto.INT64,['batch','seq']) for x in ('input_ids','attention_mask','token_type_ids')]
    output=helper.make_tensor_value_info('out',TensorProto.FLOAT,['batch','seq',1])
    axes=helper.make_tensor('axes',TensorProto.INT64,[1],[2])
    init=[axes]
    if external:
        t=TensorProto(name='external',data_type=TensorProto.FLOAT,dims=[1],data_location=TensorProto.EXTERNAL)
        q=t.external_data.add();q.key='location';q.value='../private-fixture.bin';init.append(t)
    graph=helper.make_graph([helper.make_node('Cast',['input_ids'],['f'],to=TensorProto.FLOAT),helper.make_node('Unsqueeze',['f','axes'],['out'])],'synthetic_test_only',inputs,[output],initializer=init)
    return helper.make_model(graph,opset_imports=[helper.make_opsetid('',17)],ir_version=10).SerializeToString()

def tokenizer_bytes():
    from tokenizers import Tokenizer
    from tokenizers.models import WordLevel
    from tokenizers.pre_tokenizers import Whitespace
    t=Tokenizer(WordLevel({'<unk>':0,'<pad>':1,'слово':2},unk_token='<unk>'));t.pre_tokenizer=Whitespace()
    return t.to_str().encode()
@unittest.skipUnless(HAS,'install pinned ONNX verifier and local test dependencies')
class VerifiedAssets(unittest.TestCase):
 def setUp(self):
    self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
    self.assets=self.root/'embedding';self.assets.mkdir();self.folder=self.root/'profile'
    self.env=patch.dict(os.environ,{'ASTRID_EMBEDDING_DIR':str(self.assets),'ASTRID_EMBEDDING_VERSION':'synthetic-test'});self.env.start();self.addCleanup(self.env.stop)
    self.g=profile(self.folder);self.db=self.g.__enter__();self.addCleanup(self.g.__exit__,None,None,None)
    self.model=self.assets/'model_quint8_avx2.onnx';self.tok=self.assets/'tokenizer.json'
    self.model.write_bytes(fixture_graph());self.tok.write_bytes(tokenizer_bytes())
    self.addCleanup(models.evict)
 def rpc(self,act,agent=False,internal=False,**args):return handle(self.db,self.folder,dict(action=act,requestId=str(uuid4()),**args),agent=agent,internal=internal)
 def expected(self):return {'model':hashlib.sha256(self.model.read_bytes()).hexdigest(),'tokenizer':hashlib.sha256(self.tok.read_bytes()).hexdigest()}
 def verify(self,expected=None):return self.rpc('model.assets.verify',assetId='embedding',confirm='verify-local-model-assets',expected=expected or self.expected())
 def test_actual_inference_and_revocation(self):
    self.assertFalse(models.installed(self.db));self.assertEqual(a.status(self.db,'embedding')['status'],'unverified')
    with self.assertRaises(RuntimeProblem):self.rpc('memory.reindex')
    with self.assertRaises(RuntimeProblem):self.rpc('model.assets.verify',agent=True,assetId='embedding',expected=self.expected(),confirm='verify-local-model-assets')
    with self.assertRaises(RuntimeProblem):self.rpc('model.assets.check',assetId='embedding')
    with self.assertRaises(RuntimeProblem):self.rpc('model.assets.verify',assetId='embedding',expected=self.expected())
    got=self.verify();self.assertTrue(got['verified'],got);self.assertEqual(got['asset']['status'],'ready');self.assertFalse(got['asset']['publisherVerified'])
    self.assertEqual(self.rpc('model.assets.check',internal=True,assetId='embedding')['manifestDigest'],got['asset']['manifestDigest'])
    self.assertEqual(models.encode(self.db,['слово']),[[1.0]]) # actual ORT, synthetic graph only
    import time
    with patch.object(models,'CACHE_TTL',0.03):
        models.schedule_eviction();time.sleep(0.15);self.assertIsNone(models.CACHE['model'])
    out=self.rpc('entity.save',entity={'kind':'Source','title':'слово','body':'слово'})['entity']
    idx=self.rpc('memory.reindex');self.assertGreaterEqual(idx['indexed'],1);self.assertTrue(idx['model'].endswith(got['asset']['manifestDigest'][:32]))
    self.assertEqual(self.rpc('memory.search',query='слово')['mode'],'hybrid')
    # No source paths exposed in owner setup/model DTO (nor tool route).
    self.assertNotIn(str(self.assets),json.dumps(self.rpc('model.assets.get')))
    self.tok.write_bytes(self.tok.read_bytes()+b' ')
    self.assertEqual(a.status(self.db,'embedding')['status'],'invalid')
    with self.assertRaises(RuntimeProblem):self.rpc('model.assets.check',internal=True,assetId='embedding')
    self.assertFalse(self.rpc('memory.search',query='слово')['semanticAvailable'])
    newer=self.verify();self.assertTrue(newer['verified']);self.assertNotEqual(newer['asset']['manifestDigest'],got['asset']['manifestDigest'])
    self.assertNotEqual(models.tag(self.db),idx['model'])
    self.rpc('model.assets.forget',assetId='embedding',confirm='forget-local-model-verification')
    self.assertTrue(self.model.is_file());self.assertEqual(a.status(self.db,'embedding')['status'],'unverified')
 def test_wrong_hash_external_tensor_and_unsafe_alias(self):
    wrong=dict(self.expected(),model='0'*64);r=self.verify(wrong);self.assertFalse(r['verified']);self.assertEqual(r['asset']['reason'],'asset_digest_mismatch')
    self.model.write_bytes(fixture_graph(external=True));r=self.verify();self.assertFalse(r['verified']);self.assertEqual(r['asset']['reason'],'asset_onnx_external_data_forbidden')
    target=self.root/'safe-shape.bin';target.write_bytes(fixture_graph());self.model.unlink()
    try:self.model.symlink_to(target)
    except (OSError,NotImplementedError):self.skipTest('links unsupported by test host')
    self.assertEqual(a.status(self.db,'embedding')['status'],'invalid');self.assertFalse(self.verify()['verified'])
 def test_tinyasr_integrity_header_fixture_never_executes(self):
    tiny=self.root/'tiny';(tiny/'target/release').mkdir(parents=True);(tiny/'models').mkdir()
    ext='.exe' if os.name=='nt' else '';exe=tiny/'target/release'/('astrid_transcribe'+ext)
    if os.name=='nt':h=bytearray(96);h[:2]=b'MZ';struct.pack_into('<I',h,60,64);h[64:68]=b'PE\0\0';h=bytes(h)
    elif os.sys.platform=='darwin':h=b'\xfe\xed\xfa\xcf'+bytes(64)
    else:h=b'\x7fELF\x02\x01'+bytes(64)
    exe.write_bytes(h);exe.chmod(0o700);(tiny/'models/en-ru-uk.tzf').write_bytes(b'TZF3'+struct.pack('<I',1)+bytes(20));(tiny/'models/silero_vad.onnx').write_bytes(fixture_graph())
    data=json.dumps({'lang_list':['ru'],'tensors':[{'name':'synthetic'}]}).encode();(tiny/'models/tinypar.tpar').write_bytes(b'TPAR4\0\0\0'+struct.pack('<I',len(data))+data+b'\0')
    with patch.dict(os.environ,{'ASTRID_TINYASR_ROOT':str(tiny)}):
        _,__,___,files,err=a.layout('tinyasr-batch');self.assertIsNone(err)
        expected={k:hashlib.sha256(f.path.read_bytes()).hexdigest() for k,f in files.items()}
        r=self.rpc('model.assets.verify',assetId='tinyasr-batch',expected=expected,confirm='verify-local-model-assets');self.assertTrue(r['verified'],r)
        b,receipt=a.admitted(self.db,'tinyasr-batch',keep=False);self.assertTrue(all(x==b'' for x in b.values()))
        self.assertIn('header',r['asset']['roles'][0]['format'])
        # No model process is launched by verify/admitted; this is a header-only fixture.
        exe.write_bytes(b'NO')
        self.assertFalse(a.ready(self.db,'tinyasr-batch'))
        with self.assertRaises(RuntimeProblem):a.admitted(self.db,'tinyasr-batch')

class SetupAndLease(unittest.TestCase):
 def test_profile_and_lease(self):
    from core.api.runtime_worker import iteration
    from core.api.bridge import main as bridge
    with tempfile.TemporaryDirectory() as d:
      root=Path(d);folder=root/'selected'
      with patch.dict(os.environ,{'ASTRID_DATA_DIR':''}):
        self.assertEqual(bridge(b'{"op":"runtime","action":"system.setup"}')['value']['profileMode'],'not-selected')
        with self.assertRaisesRegex(RuntimeProblem,'profile_not_selected'):bridge(b'{"op":"runtime","action":"system.status"}')
      with profile(folder) as db:
        def call(act,internal=False,agent=False,**args):return handle(db,folder,dict(action=act,requestId=str(uuid4()),**args),internal=internal,agent=agent)
        setup=call('system.setup');self.assertTrue(setup['selfCheck']['fts5']);self.assertNotIn(str(folder),json.dumps(setup));self.assertFalse(setup['selfCheck']['externalServicesTested'])
        with self.assertRaises(RuntimeProblem):call('system.setup',agent=True)
        with self.assertRaises(RuntimeProblem):call('lease.renew',token='not-owned',seconds=120)
      iteration(folder,'test-worker')
      with profile(folder) as db:
        setup=handle(db,folder,dict(action='system.setup'))
        self.assertIn(setup['selfCheck']['worker']['state'],('recent-heartbeat','not-recent'))
        self.assertTrue((folder/'worker-health.json').is_file())
        t=resources.acquire(folder,'recording.transcribe',10);self.assertTrue(resources.renew(folder,t,120));self.assertFalse(resources.renew(folder,'wrong',120))
        with self.assertRaises(RuntimeProblem):resources.acquire(folder,'embedding',10)
        resources.release(folder,t);self.assertFalse(resources.renew(folder,t,120))

class SetupIndependent(unittest.TestCase):
 def test_plugin_presence_not_runtime_approval(self):
    from core.application import runtime_setup as s
    with tempfile.TemporaryDirectory() as d:
      root=Path(d);docs=root/'docs';docs.mkdir();modules=root/'node_modules';p=modules/'fixture-plugin';p.mkdir(parents=True)
      payload=b'export const fixture=1;';f=p/'index.js';f.write_bytes(payload)
      manifest={'packages':[{'package':'fixture-plugin','version':'1.0','entry':'index.js','mainSha256':hashlib.sha256(payload).hexdigest()}]}
      (docs/'DSH-EXTERNAL-CONTRACTS.json').write_text(json.dumps(manifest));(p/'package.json').write_text(json.dumps({'name':'fixture-plugin','version':'1.0'}))
      with patch.object(s,'ROOT',root),patch.dict(os.environ,{'ASTRID_DSH_NODE_MODULES':str(modules)}):
        x=s.plugin_status()[0];self.assertEqual(x['status'],'ready');self.assertTrue(x['mainVerified']);self.assertIsNone(x['loaded'])
        f.write_text('changed');self.assertEqual(s.plugin_status()[0]['status'],'invalid')
        f.unlink();self.assertEqual(s.plugin_status()[0]['status'],'missing')
 def test_standalone_worker_explicit_path_only(self):
    import subprocess,sys
    with tempfile.TemporaryDirectory() as d:
      root=Path(d);selected=root/'selected';home=root/'home';home.mkdir()
      env={**os.environ,'ASTRID_DATA_DIR':'','HOME':str(home),'USERPROFILE':str(home),'ASTRID_HOST_KIND':''}
      run=lambda *a:subprocess.run([sys.executable,'-m','core.api.runtime_worker',*a],env=env,capture_output=True,text=True,timeout=10)
      x=run('--once');self.assertNotEqual(x.returncode,0);self.assertFalse((home/'.dsh').exists())
      x=run('--profile',str(selected),'--once');self.assertEqual(x.returncode,0,x.stderr);self.assertTrue((selected/'calendar.sqlite').is_file());self.assertEqual(json.loads((selected/'worker-health.json').read_text())['mode'],'standalone-worker')
      x=run('--profile',str(selected),'--status');self.assertEqual(x.returncode,0,x.stderr);self.assertNotEqual(json.loads(x.stdout)['state'],'recent-heartbeat')

 def test_desktop_startup_profile_conflict(self):
    from core.api.desktop import select_startup_profile,ROOT
    with tempfile.TemporaryDirectory() as d:
      with patch.dict(os.environ,{'ASTRID_DATA_DIR':d,'ASTRID_REVIEW':'0'}):self.assertEqual(select_startup_profile(),Path(d).resolve())
      with patch.dict(os.environ,{'ASTRID_DATA_DIR':d,'ASTRID_REVIEW':'1'}):
        with self.assertRaises(RuntimeProblem):select_startup_profile()
      with patch.dict(os.environ,{'ASTRID_DATA_DIR':'relative','ASTRID_REVIEW':'0'}):
        with self.assertRaises(RuntimeProblem):select_startup_profile()
      with patch.dict(os.environ,{'ASTRID_DATA_DIR':'','ASTRID_REVIEW':'1'}):self.assertEqual(select_startup_profile(),ROOT/'.demo/review')

 def test_ffmpeg_explicit_missing_or_lfs_pointer_never_ready(self):
    from core.application.runtime_media import ffmpeg_path
    with tempfile.TemporaryDirectory() as d:
      q=Path(d)/'ffmpeg.exe';q.write_text('version https://git-lfs.github.com/spec/v1\noid sha256:ignored\nsize 100000')
      with patch.dict(os.environ,{'ASTRID_FFMPEG':str(q)}):self.assertIsNone(ffmpeg_path())
      with patch.dict(os.environ,{'ASTRID_FFMPEG':str(Path(d)/'absent')}):self.assertIsNone(ffmpeg_path())
