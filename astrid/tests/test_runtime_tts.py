import os,tempfile,io,wave,base64,unittest
from uuid import uuid4
from pathlib import Path
from core.adapters.storage import profile
from core.application.runtime import handle
from core.application.runtime_voice import ready
from core.application.library import asset
@unittest.skipUnless(ready(),'install local espeak-ng or espeakng-loader')
class Speak(unittest.TestCase):
 def test_russian_local_audio_linked_to_exact_note_revision(self):
  with tempfile.TemporaryDirectory() as d:
   f=Path(d)
   with profile(f) as db:
    def call(a,**kw):return handle(db,f,dict(action=a,requestId=str(uuid4()),**kw))
    note=call('entity.save',entity={'kind':'Note','title':'Тема','body':'Сегодня мы изучаем анатомию человека.'})['entity']
    r=call('run.enqueue',tool='speech.synthesize',args={'id':note['id'],'language':'ru'})['run'];self.assertEqual(r['state'],'waiting_approval')
    p=call('proposal.list')['items'][0];call('proposal.resolve',id=p['id'],decision='accept')
    r=handle(db,f,{'action':'scheduler.tick'},internal=True)['run'];self.assertEqual(r['state'],'completed',r)
    e=call('entity.get',id=r['result']['artifactId'])['entity'];self.assertEqual(e['meta']['sourceRevision'],note['revision']);self.assertGreater(e['meta']['durationMs'],500)
    ref=e['meta']['assetRef'];stat=asset(db,dict(action='stat',ref=ref))
    data=b''.join(base64.b64decode(asset(db,dict(action='get',ref=ref,part=i))) for i in range(stat['parts']))
    with wave.open(io.BytesIO(data)) as w:self.assertGreater(w.getnframes(),w.getframerate()//2)
