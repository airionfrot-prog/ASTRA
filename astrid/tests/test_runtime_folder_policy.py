import os,tempfile,unittest,json
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch
from core.adapters.storage import profile
from core.application.runtime_entities import save,search,context
from core.application.runtime import handle
from core.application.library import folders,retrieve
from core.application.universe import sync
from core.application.agent import agent
from core.application.brief import brief
class FolderPolicy(unittest.TestCase):
 def test_nested_and_path_exclusion_applies_to_legacy_native_and_derived(self):
  with tempfile.TemporaryDirectory() as d,profile(Path(d)) as db:
   f=Path(d)
   outer=folders(db,{'path':['Test safe']})['folderId']
   child=folders(db,{'path':['Test safe','Child']})['folderId']
   sync(db,{'memory':dict(rev=0,data=[{'id':'legacy','text':'marker hidden #контекст','folderId':child},{'id':'open','text':'marker public #контекст'}])})
   n=save(db,dict(kind='File',title='Native folder',body='marker',meta={'folderId':child}))
   c=save(db,dict(kind='Note',title='Derived',body='marker',meta={'sourceId':n['id']}))
   p=save(db,dict(kind='File',title='Path hidden',body='marker',meta={'sourcePath':'C:\\Lectures\\private\\one.pdf'}))
   sibling=save(db,dict(kind='Note',title='Path sibling',body='marker',meta={'sourcePath':'C:/lectures/private2/two.pdf'}));db.commit()
   def api(a,**kw):return handle(db,f,dict(action=a,requestId=str(uuid4()),**kw))
   r=api('privacy.folders.set',libraryIds=[outer],paths=['C:/Lectures/private']);self.assertEqual(r['paths'],['c:/lectures/private'])
   hits=str(search(db,{'query':'marker'}));self.assertIn(sibling['id'],hits)
   for forbidden in (n['id'],c['id'],p['id'],'legacy'):self.assertNotIn(forbidden,hits)
   self.assertNotIn('legacy',str(agent(db,{'action':'list','space':'all'})))
   self.assertNotIn('marker hidden',str(brief(db)))
   self.assertNotIn('legacy',str(retrieve(db,{'query':'marker','space':'all'})))
   self.assertTrue(context(db,{'space':'study','documentId':n['id'],'selection':'hidden text'},True)['view']['private']);db.commit()
   self.assertEqual(api('entity.get',id=n['id'])['entity']['title'],'Native folder')
   api('privacy.folders.set',libraryIds=[],paths=[])
   hits=str(search(db,{'query':'marker'}));self.assertIn(n['id'],hits);self.assertIn(p['id'],hits);self.assertNotIn(c['id'],hits)
 def test_legacy_folder_scope_not_physical_scan(self):
  with tempfile.TemporaryDirectory() as d,profile(Path(d)) as db:
   def api(a,**kw):return handle(db,Path(d),dict(action=a,requestId=str(uuid4()),**kw))
   api('privacy.folders.set',libraryIds=[],paths=['/private']);self.assertTrue(api('privacy.folders.get')['explicitImportOnly'])
   with self.assertRaises(ValueError):api('privacy.folders.set',libraryIds=[],paths=['relative'])
   self.assertEqual(api('privacy.folders.get')['paths'],['/private'])
