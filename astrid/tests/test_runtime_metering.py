import tempfile,unittest
from uuid import uuid4
from pathlib import Path
from core.adapters.storage import profile
from core.application.runtime import handle
from core.application.runtime_entities import RuntimeProblem
class Metering(unittest.TestCase):
 def test_reports_never_infer_usage_and_honor_price(self):
  with tempfile.TemporaryDirectory() as d,profile(Path(d)) as db:
   def rpc(action,agent=False,internal=False,**kw):return handle(db,Path(d),dict(action=action,requestId=str(uuid4()),**kw),agent=agent,internal=internal)
   base=dict(provider='fixture',model='actual',purpose='routed-text')
   def record(**q):return rpc('model.usage.record',internal=True,callId=str(uuid4()),**base,**q)
   self.assertIsNone(record(usage={'inputTokens':100,'outputTokens':20})['estimatedCost'])
   rpc('model.prices.set',items=[dict(provider='fixture',model='actual',currency='USD',inputPerMillion=2,outputPerMillion=4,cacheReadPerMillion=.2)])
   self.assertIsNone(record(usage=None)['usage'])
   self.assertIsNone(record(usage={'inputTokens':1000,'outputTokens':500})['estimatedCost'])
   e=record(usage={'inputTokens':1000,'outputTokens':500,'cacheReadTokens':400})
   self.assertEqual(e['estimatedCost'],.00408)
   with self.assertRaises(RuntimeProblem):rpc('model.usage.record',agent=True,callId='x',**base,usage=None)
   with self.assertRaises(RuntimeProblem):rpc('model.usage.list',agent=True)
   self.assertEqual(len(rpc('model.usage.list')['items']),4)
