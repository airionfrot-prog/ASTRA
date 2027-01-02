import base64,hashlib,hmac,io,json,tempfile,time,unittest,uuid,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch
from docx import Document
from pptx import Presentation
from pptx.util import Inches
from openpyxl import Workbook
from core.application import office_web as w,office_handoff as h
from core.application.runtime_entities import RuntimeProblem
class OfficeWebSafety(unittest.TestCase):
 def test_signed_operation_and_expiration(self):
  secret=b'a'*48;payload={'key':'x','status':2};tok=w.sign(secret,{'operation':'callback','payload':payload});self.assertEqual(w.verify(secret,'Bearer '+tok,'callback'),payload)
  for token,op,key in [('Bearer '+tok,'download',secret),('Bearer '+tok,'callback',b'b'*48),('Bearer '+w.sign(secret,{'operation':'callback','payload':payload},-200),'callback',secret),('Bearer invalid','callback',secret)]:
   with self.assertRaises(RuntimeProblem):w.verify(key,token,op)
 def test_only_exact_loopback_parent_and_candidate_key(self):
  self.assertEqual(w.origin('http://127.0.0.1:8767'),'http://127.0.0.1:8767');self.assertEqual(w.origin('tauri://localhost'),'tauri://localhost')
  for v in ['https://example.com','null','http://127.0.0.1.evil','http://localhost@evil.test','http://localhost/path','http://localhost:8766?q=x']:
   with self.assertRaises(RuntimeProblem):w.origin(v)
  k='a'*48;s='b'*48;path=f'/cache/files/data/{k}_123/output.docx/output.docx?md5='+('A'*22)+'&expires=1730000000&shardkey='+k+'&filename=output.docx';good='http://127.0.0.1:8083'+path;self.assertEqual(w.saved_url(good,k,'docx'),path)
  for v in [good.replace(k,s),good.replace('127.0.0.1','169.254.169.254'),good+'#fragment',good.replace('/output.docx/','/../'),good+'&md5=x',good.replace('docx','xlsx'),good.replace('8083','8766'),good.replace('/data/','/other/')]:
   with self.assertRaises(RuntimeProblem):w.saved_url(v,k,'docx')
 def test_open_needs_nonprivate_review_before_service_or_listener(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);b=io.BytesIO();Document().save(b);data=b.getvalue();sid=str(uuid.uuid4());docid=str(uuid.uuid4());digest=h.sha(data)
   r=w.handle(None,p,dict(action='begin',requestId=sid,docId=docid,title='Fixture.docx',format='docx',sha256=digest,baseDigest='a'*64,size=len(data),confirm='prepare-office-working-copy'))
   w.handle(None,p,dict(action='put',sessionId=sid,part=0,data=base64.b64encode(data).decode()));w.handle(None,p,dict(action='seal',sessionId=sid))
   with patch.object(w,'configured',side_effect=AssertionError('no network allowed')),patch.object(w,'listener',side_effect=AssertionError('no listener allowed')):
    for kw in [dict(declaredNonprivate=False,parentOrigin='http://localhost:8767'),dict(declaredNonprivate=True,parentOrigin='https://example.com')]:
     with self.assertRaises(RuntimeProblem):w.handle(None,p,dict(action='open',sessionId=sid,requestId=str(uuid.uuid4()),sourceSha256=digest,confirm='open-reviewed-local-office-copy',**kw))
    with self.assertRaisesRegex(RuntimeProblem,'office_web_wait_final_callback'):w.handle(None,p,dict(action='inspect',sessionId=sid,confirm='inspect-closed-web-office-copy'))
 def test_official_unused_ole_mapping_and_empty_workbook_sidecar_only(self):
  b=io.BytesIO();Document().save(b)
  def modified(data,items):
   result=io.BytesIO()
   with zipfile.ZipFile(io.BytesIO(data)) as src,zipfile.ZipFile(result,'w') as dst:
    for n in src.namelist():dst.writestr(n,items.pop(n,src.read(n)))
    for n,v in items.items():dst.writestr(n,v)
   return result.getvalue()
  with zipfile.ZipFile(io.BytesIO(b.getvalue())) as src:root=ET.fromstring(src.read('[Content_Types].xml'))
  ET.SubElement(root,'{http://schemas.openxmlformats.org/package/2006/content-types}Default',Extension='bin',ContentType='application/vnd.openxmlformats-officedocument.oleObject');ct=ET.tostring(root)
  self.assertTrue(h.package(modified(b.getvalue(),{'[Content_Types].xml':ct}),'docx'))
  with self.assertRaises(RuntimeProblem):h.package(modified(b.getvalue(),{'[Content_Types].xml':ct,'word/embedded.bin':b'fixture'}),'docx')
  x=io.BytesIO();Workbook().save(x);p=io.BytesIO();Presentation().save(p)
  wb='ppt/embeddings/workbook.xlsx';side='ppt/embeddings/_rels/workbook.xlsx.rels';empty=b'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"/>'
  self.assertTrue(h.package(modified(p.getvalue(),{wb:x.getvalue(),side:empty}),'pptx'))
  for bad in [empty.replace(b'/>',b'><Relationship Id="x" Target="http://example.test/" TargetMode="External"/></Relationships>'),b'<!DOCTYPE Relationships><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"/>']:
   with self.assertRaises(RuntimeProblem):h.package(modified(p.getvalue(),{wb:x.getvalue(),side:bad}),'pptx')
