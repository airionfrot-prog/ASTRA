"""Optional actual pretrained model acceptance. No model is downloaded during tests."""
import os,tempfile,unittest,json
from uuid import uuid4
from core.adapters.storage import profile
from core.application.runtime import handle
from core.application.runtime_models import installed
@unittest.skipUnless(installed() and os.environ.get('ASTRID_EMBEDDING_VERSION') and os.environ.get('ASTRID_QA_EMBEDDING_HASHES'),'install/configure verified local multilingual encoder')
class Multilingual(unittest.TestCase):
 def test_cross_language_cpu_retrieval_no_shared_keywords(self):
    with tempfile.TemporaryDirectory() as d,profile(d) as db:
      def call(a,**kw):return handle(db,d,dict(op='runtime',action=a,requestId=str(uuid4()),**kw))
      self.assertTrue(call('model.assets.verify',assetId='embedding',expected=json.loads(os.environ['ASTRID_QA_EMBEDDING_HASHES']),confirm='verify-local-model-assets')['verified'])
      x=call('entity.save',entity=dict(kind='Source',title='Раздел А',body='Стоматолог лечит зубы пациентов и помогает заботиться о здоровье полости рта.',meta={'page':7}))['entity']
      call('entity.save',entity=dict(kind='Source',title='Раздел Б',body='На зимнем небе ярко светят далёкие звёзды.'))
      call('entity.save',entity=dict(kind='Source',title='Раздел В',body='Электрический ток в цепи измеряется амперметром.'))
      self.assertEqual(call('memory.reindex')['indexed'],3)
      r=call('memory.search',query='The dentist treats a patient at the dental clinic');self.assertEqual(r['mode'],'hybrid');self.assertEqual(r['items'][0]['id'],x['id']);self.assertEqual(r['items'][0]['location']['page'],7)
      print('multilingual ranks:',[(i['title'],i.get('score')) for i in r['items']],flush=True)
