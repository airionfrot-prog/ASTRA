"""Optional actual OCR test of a synthetic Cyrillic blackboard label, no user image."""
import os,shutil,tempfile,hashlib,base64,io,unittest,subprocess
from pathlib import Path
from uuid import uuid4
from PIL import Image,ImageDraw,ImageFont
from core.application.runtime import handle
from core.adapters.storage import profile
from core.application.library import asset
@unittest.skipUnless(os.getenv('ASTRID_QA_CYRILLIC_FONT') and shutil.which('tesseract'),'supply a local Cyrillic font and Tesseract rus language data')
class Cyrillic(unittest.TestCase):
 def test_original_and_time_match_cyrillic_content(self):
  im=Image.new('RGB',(960,160),'white');f=ImageFont.truetype(os.environ['ASTRID_QA_CYRILLIC_FONT'],54)
  ImageDraw.Draw(im).text((25,35),'Учебная запись: анатомия',fill='black',font=f);p=io.BytesIO();im.save(p,format='PNG');raw=p.getvalue();sha=hashlib.sha256(raw).hexdigest()
  with tempfile.TemporaryDirectory() as d:
   root=Path(d)
   with profile(root) as db:
    def call(a,**kw):return handle(db,root,dict(action=a,requestId=str(uuid4()),**kw))
    asset(db,dict(action='put',ref='media:photo-ru',size=len(raw),mime='image/png',digest=sha,part=0,data=base64.b64encode(raw).decode()));asset(db,dict(action='finish',ref='media:photo-ru',digest=sha))
    photo=call('entity.save',entity={'kind':'Photo','title':'Photo','meta':{'photoRef':'media:photo-ru','timeMs':3250}})['entity']['id']
    call('run.enqueue',tool='photo.ocr',args={'id':photo,'lang':'rus'});out=handle(db,root,{'action':'scheduler.tick'},internal=True)['run']
    self.assertEqual(out['state'],'completed',out);res=out['result'];self.assertIn('анатомия',res['text'].lower());self.assertEqual(res['timeMs'],3250);self.assertEqual(res['sourceId'],photo);print('Tesseract rus:',res['text'])
