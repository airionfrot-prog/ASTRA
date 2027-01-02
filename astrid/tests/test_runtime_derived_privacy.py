import tempfile,unittest
from pathlib import Path
from core.adapters.storage import profile
from core.application.runtime_entities import save,get,search,context,native,RuntimeProblem,link
from core.application.runtime_flows import privacy

class DerivedPrivacy(unittest.TestCase):
 def test_refilter_existing_future_and_forgotten_derivatives(self):
  with tempfile.TemporaryDirectory() as d,profile(Path(d)) as db:
   rec=save(db,dict(kind='Recording',title='Встреча'))
   seg=save(db,dict(kind='TranscriptSegment',title='Сегмент',body='секретныйкадр',meta={'recordingId':rec['id']}))
   note=save(db,dict(kind='Note',title='Из сегмента',body='секретныйкадр',meta={'sourceId':seg['id']}))
   unrelated=save(db,dict(kind='Note',title='Общественное',body='секретныйкадр'))
   link(db,{'fromId':unrelated['id'],'toId':rec['id'],'kind':'related'})
   self.assertEqual(len(search(db,{'query':'секретныйкадр'})['items']),3)
   rec['meta']['excluded']=True;rec=save(db,rec)
   self.assertTrue(rec['private']);self.assertTrue(native(db,note['id'],True)['private'])
   self.assertEqual([x['id'] for x in search(db,{'query':'секретныйкадр'})['items']],[unrelated['id']])
   self.assertNotIn('secret selection',str(context(db,{'space':'study','documentId':note['id'],'selection':'secret selection'},True)))
   another=save(db,dict(kind='Photo',title='Потом',meta={'recordingId':rec['id']}));self.assertTrue(another['private'])
   privacy(db,{'id':rec['id'],'confirmId':rec['id'],'revision':rec['revision']})
   another.update(private=False,body='содержимое');self.assertTrue(save(db,another)['private'])
   with self.assertRaises(RuntimeProblem):get(db,another['id'])
   self.assertFalse(native(db,unrelated['id'],True)['private'])

 def test_preexisting_profile_repair_is_idempotent(self):
  with tempfile.TemporaryDirectory() as d:
   f=Path(d)
   with profile(f) as db:
    src=save(db,dict(kind='Conversation',title='Личное'))
    child=save(db,dict(kind='Note',title='Старая заметка',body='секретныйкадр',meta={'conversationId':src['id']}))
    db.execute('UPDATE rt_entity SET private=1 WHERE id=?',(src['id'],))
    db.execute("DELETE FROM rt_state WHERE k='maintenance:content-privacy-1'");db.commit()
   for _ in range(2):
    with profile(f) as db:
     self.assertTrue(native(db,child['id'],True)['private']);self.assertEqual(native(db,child['id'],True)['revision'],2)
     self.assertEqual(search(db,{'query':'секретныйкадр'})['items'],[])

 def test_multi_source_evidence_inherits_any_hidden_parent(self):
  with tempfile.TemporaryDirectory() as d,profile(Path(d)) as db:
   a=save(db,dict(kind='Source',title='First reference',body='shared alpha'))
   b=save(db,dict(kind='Source',title='Second reference',body='shared beta'))
   q=save(db,dict(kind='Question',title='Derived question',body='fixture derivative',meta={'evidenceSourceIds':[a['id'],b['id']]}))
   review=save(db,dict(kind='Review',title='Derived assessment',body='fixture derivative',meta={'sourceId':q['id'],'evidenceSourceIds':[a['id'],b['id']]}))
   b['private']=True;save(db,b)
   self.assertTrue(native(db,q['id'],True)['private']);self.assertTrue(native(db,review['id'],True)['private'])
   self.assertFalse(native(db,a['id'],True)['private'])
   self.assertEqual(search(db,{'query':'fixture derivative'})['items'],[])
   again=save(db,dict(kind='Note',title='New derivative',meta={'evidenceSourceIds':[a['id'],b['id']]}));self.assertTrue(again['private'])
