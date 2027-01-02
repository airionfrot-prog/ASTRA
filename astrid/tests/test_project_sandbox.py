from unittest import TestCase
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
from uuid import uuid4
import hashlib,json,base64,os
from core.application import project_sandbox as s
from core.application.runtime_entities import RuntimeProblem
from core.adapters.storage import profile

class SandboxContractTest(TestCase):
    def test_scoped_snapshot_and_fixed_container_contract(self):
        # Structural contract only, no Docker daemon or synthetic success result.
        with TemporaryDirectory() as tmp:
            root=Path(tmp)/'project';root.mkdir();profile_dir=Path(tmp)/'profile';profile_dir.mkdir()
            (root/'__main__.py').write_text('print("synthetic")')
            (root/'nested').mkdir();(root/'nested'/'test.py').write_text('pass')
            (root/'.env').write_text('SECRET_SHOULD_NOT_COPY')
            (root/'passwords.txt').write_text('SECRET_SHOULD_NOT_COPY')
            (root/'nested'/'link.py').symlink_to(root/'passwords.txt')
            adapter=('/usr/bin/docker','sha256:'+'1'*64)
            with profile(profile_dir) as db,patch.object(s,'backend',return_value=adapter),patch.object(s,'inspect_adapter',return_value=True):
                x={'action':'sandbox_prepare','requestId':str(uuid4()),'command':'python.zipapp','cwd':'.','confirm':'prepare-isolated-project-snapshot'}
                job=s.handle(db,profile_dir,root,x)['job'];p=profile_dir/'project-build'/job['id']
                self.assertEqual({'__main__.py','nested/test.py'},{v['path'] for v in job['files']})
                self.assertEqual(job,s.handle(db,profile_dir,root,x)['job'])
                self.assertEqual('prepared',job['state'])
                args=s.command_line(adapter,p,job)
                for flag in ('--network=none','--read-only','--cap-drop=ALL','--pull=never','--security-opt=no-new-privileges','--memory=768m','--pids-limit=64','--cpus=1'):self.assertIn(flag,args)
                self.assertEqual(1,args.count('--mount'));self.assertTrue(args[args.index('--mount')+1].endswith('target=/project,readonly'))
                self.assertEqual('python',args[args.index('--entrypoint')+1]);self.assertEqual(adapter[1],args[args.index('--entrypoint')+2])
                self.assertIn('size=96m', ' '.join(args));self.assertNotIn('SECRET_SHOULD_NOT_COPY',' '.join(args))
                s.verify_snapshot(p,job)
                with self.assertRaises(RuntimeProblem):s.handle(db,profile_dir,root,{'action':'sandbox_start','id':job['id'],'confirm':'bad'})
                with self.assertRaises(RuntimeProblem):s.handle(db,profile_dir,root,{**x,'requestId':str(uuid4()),'cwd':'../'})
                (p/'source'/'__main__.py').chmod(0o644);(p/'source'/'__main__.py').write_text('tampered')
                with self.assertRaises(RuntimeProblem):s.handle(db,profile_dir,root,{'action':'sandbox_start','id':job['id'],'confirm':'execute-isolated:'+job['digest']})
                self.assertFalse(s.RUNS)
    def test_artifact_parser_and_unavailable(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp);(p/'out').mkdir()
            data=b'fixture only'
            artifact={'name':'test.pyz','size':len(data),'sha256':hashlib.sha256(data).hexdigest(),'data':base64.b64encode(data).decode()}
            result={'contract':'astrid-container-result-v1','exitCode':0,'log':'fixture log','artifacts':[artifact],'truncated':False}
            code,log,items,_=s.parse_result(p,json.dumps(result).encode());self.assertEqual(0,code);self.assertEqual(data,(p/'out'/'test.pyz').read_bytes())
            with self.assertRaises(RuntimeProblem):s.parse_result(p,json.dumps({**result,'artifacts':[{**artifact,'name':'../escape.pyz'}]}).encode())
            with self.assertRaises(RuntimeProblem):s.parse_result(p,json.dumps({**result,'artifacts':[{**artifact,'name':'bad.pyz','sha256':'0'*64}]}).encode())
            with patch.dict(os.environ,{'ASTRID_PROJECT_BUILD_ENGINE':'docker','ASTRID_PROJECT_BUILD_IMAGE':'latest'}):
                self.assertIsNone(s.backend());self.assertFalse(s.handle(None,p,None,{'action':'sandbox_catalog'})['available'])

    def test_local_cli_never_uses_ambient_remote_context(self):
        env={'DOCKER_HOST':'tcp://invalid:2375','DOCKER_CONTEXT':'remote','DOCKER_CONFIG':'/owner/config','DOCKER_TLS_VERIFY':'1','CONTAINER_HOST':'ssh://example.invalid','CONTAINER_CONNECTION':'remote','HTTP_PROXY':'https://example.invalid','PATH':'/usr/bin'}
        with patch.dict(os.environ,env,clear=True):
            ad=('/usr/bin/docker','sha256:'+'1'*64)
            args=s.cli(ad,'/isolated-config')
            self.assertEqual(args[1:3],['--host','npipe:////./pipe/docker_engine' if os.name=='nt' else 'unix:///var/run/docker.sock'])
            self.assertEqual(args[-2:],['--config','/isolated-config'])
            self.assertEqual(s.cli_env(ad),{'PATH':'/usr/bin'})
            with patch.object(s.subprocess,'run') as invoke:
                invoke.return_value.returncode=0;invoke.return_value.stdout=ad[1].encode()
                self.assertTrue(s.inspect_adapter(ad))
                argv=invoke.call_args.args[0]
                self.assertEqual(argv[1:3],args[1:3]);self.assertEqual(invoke.call_args.kwargs['env'],{'PATH':'/usr/bin'})
                self.assertNotEqual(argv[4],env['DOCKER_CONFIG'])
            if os.name!='nt':
                pod=('/usr/bin/podman',ad[1])
                self.assertEqual(s.cli(pod,'unused'),[pod[0],'--remote=false'])
                self.assertEqual(s.cli_env(pod),{'PATH':'/usr/bin'})
