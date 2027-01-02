import os,sys,subprocess,tempfile,hashlib,base64,json,io
import unittest
from PIL import Image

class NativeMedia(unittest.TestCase):
 def test_original_asset_over_1MiB_jsonl_and_denied_mime(self):
  with tempfile.TemporaryDirectory() as d:
   env={**os.environ,'ASTRID_DATA_DIR':d}
   im=Image.new('RGB',(535,535),'navy');raw=io.BytesIO();im.save(raw,format='PNG',compress_level=0);raw=raw.getvalue()
   digest=hashlib.sha256(raw).hexdigest();ref='media:fixture'
   def op(action,**args):return dict(op='asset',action=action,ref=ref,**args)
   req=[op('put',size=len(raw),mime='image/png',digest=digest,data=base64.b64encode(raw[i:i+786432]).decode(),part=i//786432) for i in range(0,len(raw),786432)]+[op('finish',digest=digest),op('stat'),op('get',part=0),op('get',part=1)]
   bad=b'not a photo';sha=hashlib.sha256(bad).hexdigest();req +=[op('put',size=len(bad),mime='image/jpeg',digest=sha,data=base64.b64encode(bad).decode(),part=0),op('finish',digest=sha)]
   req[-2]['ref']='media:not-image';req[-1]['ref']='media:not-image';req.append(op('stat'));req[-1]['ref']='media:not-image'
   inp='\n'.join(map(json.dumps,req))+'\n';assert len(inp.splitlines()[0])>1048576
   p=subprocess.run([sys.executable,'-m','core.api.desktop'],input=inp,text=True,capture_output=True,env=env,check=True)
   rs=list(map(json.loads,p.stdout.splitlines()));self.assertEqual(rs[:3],[True]*3);self.assertEqual(rs[3]['mime'],'image/png')
   self.assertEqual(raw,b''.join(map(base64.b64decode,rs[4:6])));self.assertIn('error',rs[7]);self.assertIsNone(rs[8])
