"""Optional actual inference test. Synthetic voice produced locally, no personal data."""
import os,tempfile,hashlib,base64,json,wave,re,unittest
from uuid import uuid4
from pathlib import Path
from core.adapters.storage import profile
from core.application.runtime import handle
from core.application.library import asset,PART
from core.application.runtime_media import tiny_ready
@unittest.skipUnless(tiny_ready() and os.getenv('ASTRID_QA_RUSSIAN_WAV') and os.getenv('ASTRID_QA_TINYASR_BATCH_HASHES'),'set verified local TinyASR and a synthetic Russian PCM WAV')
class Speech(unittest.TestCase):
 def test_original_to_utf8_timestamped_source(self):
  p=Path(os.environ['ASTRID_QA_RUSSIAN_WAV']);raw=p.read_bytes();sha=hashlib.sha256(raw).hexdigest()
  with wave.open(str(p),'rb') as w:duration=round(1000*w.getnframes()/w.getframerate())
  with tempfile.TemporaryDirectory() as d:
   f=Path(d)
   with profile(f) as db:
    def call(a,**q):return handle(db,f,dict(action=a,requestId=str(uuid4()),**q))
    self.assertTrue(call('model.assets.verify',assetId='tinyasr-batch',expected=json.loads(os.environ['ASTRID_QA_TINYASR_BATCH_HASHES']),confirm='verify-local-model-assets')['verified'])
    for pos in range(0,len(raw),PART):
     asset(db,dict(action='put',ref='media:fixture',mime='audio/wav',digest=sha,size=len(raw),part=pos//PART,data=base64.b64encode(raw[pos:pos+PART]).decode()))
    asset(db,dict(action='finish',ref='media:fixture',digest=sha))
    r=call('recording.begin',audioRef='media:fixture',title='Synthetic Russian')['recording']['id'];call('recording.finish',recordingId=r,durationMs=duration)
    call('run.enqueue',tool='recording.transcribe',args={'recordingId':r});pid=call('proposal.list')['items'][0]['id'];call('proposal.resolve',id=pid,decision='accept')
    out=handle(db,f,{'action':'scheduler.tick'},internal=True)['run'];self.assertEqual(out['state'],'completed',out)
    seg=call('recording.get_transcript',recordingId=r)['items'];self.assertTrue(seg);self.assertRegex(seg[0]['body'],'[А-Яа-я]')
    for e in seg:self.assertLessEqual(e['meta']['endMs'],duration);self.assertTrue(e['meta']['uncertain'])
    self.assertEqual(asset(db,dict(action='stat',ref='media:fixture'))['digest'],sha)
    print('TinyASR (not a quality benchmark)',[(e['body'],e['meta']['timeMs'],e['meta']['endMs']) for e in seg])
