from os import environ
from unittest import TestCase
from unittest.mock import patch
from urllib.parse import parse_qs
from core.application.runtime_connectors import my_grades,moodle
from core.application.runtime_entities import RuntimeProblem
class CourseProgress(TestCase):
 @patch.dict(environ,{'ASTRID_MOODLE_TOKEN':'offline-test-fixture'})
 def test_current_student_only_excludes_hidden_and_raw_identity(self):
  calls=[]
  def reply(url,body,mime):
   self.assertEqual(url,'https://study.volgmed.ru/webservice/rest/server.php')
   q=parse_qs(body.decode());calls.append(q)
   if q['wsfunction']==['core_webservice_get_site_info']:return {'userid':12,'fullname':'Not returned'}
   self.assertEqual((q['courseid'],q['userid']),(['333'],['12']))
   return {'usergrades':[{'userid':12,'courseid':333,'gradeitems':[{'id':1,'itemname':'Коллоквиум','graderaw':0,'grademax':5,'feedback':'Not returned'},{'id':2,'itemname':'hidden','gradeishidden':True},{'id':3,'itemname':'Не оценено','graderaw':None}]}]}
  r=my_grades({'courseId':333},reply)
  self.assertEqual(len(calls),2);self.assertEqual([x['score'] for x in r['items']],[0,None]);self.assertNotIn('Not returned',str(r))
  self.assertNotIn('hidden',str(r))
  def other(url,body,mime):
   return {'userid':12} if b'site_info' in body else {'usergrades':[{'userid':22,'courseid':333,'gradeitems':[]}]}
  with self.assertRaisesRegex(RuntimeProblem,'identity_mismatch'):my_grades({'courseId':333},other)
 @patch.dict(environ,{'ASTRID_MOODLE_TOKEN':'offline-test-fixture'})
 def test_module_dates_keep_meaning_and_omit_hidden(self):
  def catalog(*_):return [{'name':'Тема','modules':[{'id':3,'name':'Реферат','modname':'assign','dates':[{'label':'Открыто','timestamp':172800},{'label':'Срок сдачи','timestamp':259200}]},{'id':4,'name':'hidden','uservisible':False}]}]
  r=moodle({'courseId':333},catalog);self.assertEqual(len(r['items']),1);self.assertEqual(r['items'][0]['dates'],[{'label':'Открыто','atUtc':'1970-01-03T00:00:00+00:00'},{'label':'Срок сдачи','atUtc':'1970-01-04T00:00:00+00:00'}])
