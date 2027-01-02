import os,tempfile,hashlib,unittest
from unittest.mock import patch
from pathlib import Path
from core.adapters.storage import profile
from core.application.runtime_connectors import file_descriptor,course_download
from core.application.runtime_entities import RuntimeProblem,native
from core.application.library import asset
class CourseFiles(unittest.TestCase):
 def test_catalog_origin_pin_verified_bytes_dedup_and_default_private(self):
  raw=b'synthetic teaching material';item={'type':'file','filename':'lecture.txt','filesize':len(raw),'mimetype':'text/plain','fileurl':'https://study.volgmed.ru/webservice/pluginfile.php/32/mod_resource/1/lecture.txt?token=untrusted'}
  d=file_descriptor(item)
  self.assertNotIn('?',d['url'])
  self.assertIsNone(file_descriptor({**item,'fileurl':item['fileurl'].replace('study.volgmed.ru','example.org')}))
  self.assertIsNone(file_descriptor({**item,'fileurl':item['fileurl'].replace('32','%2e%2e')}))
  def metadata(url,body,ct):return [{'modules':[{'id':72,'contents':[item],'name':'lecture'}]}]
  def file(url,token,n):self.assertEqual(token,'TEST');self.assertEqual(url,d['url']);return raw
  a={'courseId':14,'moduleId':72,'fileKey':d['fileKey']}
  with tempfile.TemporaryDirectory() as f,profile(Path(f)) as db,patch.dict(os.environ,{'ASTRID_MOODLE_TOKEN':'TEST'}):
   hit=course_download(db,a,metadata,file);self.assertEqual(hit['digest'],hashlib.sha256(raw).hexdigest());self.assertIsNone(native(db,hit['id']));self.assertFalse(hit['submitted'])
   self.assertEqual(course_download(db,a,metadata,file)['id'],hit['id']);self.assertEqual(asset(db,{'ref':'doc:private:'+hit['digest'],'action':'stat'})['size'],len(raw))
   with self.assertRaisesRegex(RuntimeProblem,'no_longer_available'):course_download(db,{**a,'moduleId':73},metadata,file)
