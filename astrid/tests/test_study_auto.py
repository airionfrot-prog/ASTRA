"""Automatic selected study source drafts, actual SQLite, no provider."""
import json,tempfile,unittest
from datetime import datetime,timezone
from pathlib import Path
from uuid import uuid4
from core.adapters.storage import profile
from core.application.runtime import handle
from core.application.runtime_study_auto import evaluate,getstate,TRACK,DRAFT
from core.application.runtime_entities import RuntimeProblem,native
from core.application.runtime_evidence import extract
from core.application.study_assessment import handle as assessment

class StudyAutoTest(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.root=Path(self.t.name);self.addCleanup(self.t.cleanup)
 def rt(self,a,**q):
  with profile(self.root) as db:return handle(db,self.root,dict(action=a,requestId=str(uuid4()),**q))
 def owner(self,a,**q):return self.rt('study.auto.'+a,**q)
 def save(self,k,title,body='',meta=None,**kw):return self.rt('entity.save',entity=dict(kind=k,title=title,body=body,meta=meta or {},**kw))['entity']
 def track(self,d,ids=()):return self.owner('track',targetId=d['id'],candidateSubjectIds=list(ids),enabled=True,confirm='configure-local-study-drafts')['config']
 def scan(self):
  with profile(self.root) as db,db:return evaluate(db)
 def draft(self,r):return self.owner('preview',targetId=r['id'])
 def accept(self,r,p,choice,ids,**kw):return self.owner('review',targetId=r['id'],draftDigest=p['draftDigest'],refIds=ids,choice=choice,confirm='commit-reviewed-study-draft',**kw)
 def test_automatic_capture_exact_review_and_privacy(self):
  s=self.save('Subject','Анатомия');r=self.rt('recording.begin',title='Лекция',subjectId=s['id'],audioRef='fixture')['recording'];rid=r['id']
  self.rt('recording.segment',recordingId=rid,timeMs=1000,endMs=2500,provider='fixture',uncertain=False,text='Определение: ткань состоит из клеток. Важно запомните.')
  self.rt('recording.segment',recordingId=rid,timeMs=301000,endMs=305000,provider='fixture',uncertain=True,text='Домашнее задание: подготовить доклад. Консультация. Страница 17.')
  self.track(r);self.assertEqual(self.scan()['status'],'ready')
  p=self.draft(r);self.assertEqual(p['total'],2);self.assertTrue(p['items'][1]['uncertain']);self.assertEqual(p['items'][1]['mentionedPages'],[17]);self.assertEqual(p['items'][1]['citation']['location']['kind'],'time');self.assertFalse(p['providerUsed'])
  a,b=[x['refId'] for x in p['items']]
  with profile(self.root) as db:
   raw=db.execute('SELECT v FROM rt_state WHERE k=?',(DRAFT+rid,)).fetchone()[0];self.assertNotIn('ткань состоит',raw);self.assertNotIn('подготовить доклад',raw)
  note=self.accept(r,p,'note',[a,b],title='Конспект из цитат')['entity'];self.assertIn('Домашнее задание',note['body']);self.assertEqual(note['meta']['subjectId'],s['id'])
  task=self.accept(r,p,'task',[b],title='Доклад',dueDate='2027-01-20')['entity'];self.assertEqual(task['meta']['due'],'2027-01-20');self.assertEqual(task['meta']['status'],'open')
  term=self.accept(r,p,'term',[a],title='Ткань',reference='ткань состоит из клеток')['entity'];self.assertIn('ткань состоит',term['meta']['definition'])
  approved=self.accept(r,p,'event',[b],title='Консультация в календаре',start='2027-01-19T10:00',end='2027-01-19T11:00',timezone='Europe/Moscow')['entity']
  with profile(self.root) as db:
   self.assertEqual(db.execute('SELECT subject FROM occurrences WHERE id=?',(approved['meta']['calendarOccurrenceId'],)).fetchone()[0],'Консультация в календаре')
   self.assertNotIn('Доклад',db.execute('SELECT description FROM occurrences WHERE id=?',(approved['meta']['calendarOccurrenceId'],)).fetchone()[0])
  with self.assertRaises(RuntimeProblem):self.accept(r,p,'note',[a],title='Не дублировать')
  self.rt('recording.finish',recordingId=rid,durationMs=305000)
  with self.assertRaisesRegex(RuntimeProblem,'study_auto_stale_refresh'):self.draft(r)
  self.owner('refresh',targetId=rid);p=self.draft(r);self.assertEqual(p['recordingStatus'],'stopped')
  seg=p['items'][0]['citation']['sourceId'];e=self.rt('entity.get',id=seg)['entity'];self.rt('entity.save',entity={**e,'private':True})
  with self.assertRaisesRegex(RuntimeProblem,'study_auto_stale_refresh'):self.draft(r)
  self.assertTrue(self.rt('entity.get',id=note['id'])['entity']['private'])
 def test_material_page_classification_stale_and_objective_practice(self):
  s=self.save('Subject','Биологическая химия');other=self.save('Subject','История России')
  # Actual declared page is marked as a body annotation, not verified PDF page.
  src=self.save('File','Учебный текст','Химия: формула a*b. Вопрос: что такое белок? Белок состоит из аминокислот.',{'page':7})
  self.track(src,[s['id'],other['id']]);self.scan();p=self.draft(src);self.assertEqual(p['classification'][0]['subjectId'],s['id']);self.assertEqual(p['items'][0]['citation']['location']['declaredPage'],7)
  rid=p['items'][0]['refId'];question=self.accept(src,p,'question',[rid],title='Белок',subjectId=s['id'],reference='Белок состоит из аминокислот')['entity']
  with profile(self.root) as db:
   ok=assessment(db,self.root,{'action':'evaluate','questionId':question['id'],'revision':question['revision'],'answer':'белок состоит из аминокислот'})
   self.assertEqual(ok['status'],'equivalent');self.assertFalse(ok['officialGrade'])
   wrong=assessment(db,self.root,{'action':'evaluate','questionId':question['id'],'revision':question['revision'],'answer':'не тот ответ'})
   self.assertEqual(wrong['status'],'different')
  updated=self.accept(src,p,'classify',[rid],title='Химия · конспект',subjectId=s['id'],tags=['белок'])['entity'];self.assertEqual(updated['meta']['subjectId'],s['id']);self.assertEqual(updated['meta']['page'],7)
  with self.assertRaisesRegex(RuntimeProblem,'study_auto_stale_refresh'):self.draft(src)
  with profile(self.root) as db:
   with self.assertRaises(RuntimeProblem):assessment(db,self.root,{'action':'evaluate','questionId':question['id'],'revision':question['revision'],'answer':'Белок состоит из аминокислот'})
 def test_owner_only_no_unselected_and_reject_wrong_citations(self):
  s=self.save('Subject','Биология');private=self.save('File','Личное','секрет',{},private=True);public=self.save('File','Источник','Биология: клетка. Вопрос: строение.',{})
  self.assertIsNone(self.scan())
  with self.assertRaises(RuntimeProblem):self.track(private,[s['id']])
  with profile(self.root) as db:
   with self.assertRaisesRegex(RuntimeProblem,'permission_denied'):handle(db,self.root,{'action':'study.auto.list'},agent=True)
  self.track(public,[s['id']]);self.scan();p=self.draft(public)
  with self.assertRaises(RuntimeProblem):self.accept(public,p,'note',['invented'],title='Нельзя')
  self.owner('untrack',targetId=public['id'],confirm='disable-local-study-drafts')
  self.assertEqual(self.owner('list')['items'],[])
 def test_exact_replay_after_classification_and_revocation(self):
  subject=self.save('Subject','Biochemistry');source=self.save('File','Lecture','Biochemistry: kinase. Question: what is a kinase?')
  self.track(source,[subject['id']]);self.scan();d=self.draft(source);rid=d['items'][0]['refId']
  command=dict(action='study.auto.review',targetId=source['id'],draftDigest=d['draftDigest'],refIds=[rid],choice='classify',confirm='commit-reviewed-study-draft',title='Reviewed lecture',subjectId=subject['id'],requestId=str(uuid4()))
  with profile(self.root) as db:
   first=handle(db,self.root,command);self.assertEqual(first['entity']['revision'],source['revision']+1)
   duplicate=handle(db,self.root,command);self.assertTrue(duplicate['reused']);self.assertEqual(duplicate['entity'],first['entity'])
   with self.assertRaisesRegex(RuntimeProblem,'request_conflict'):handle(db,self.root,{**command,'title':'Different'})
  self.rt('entity.save',entity={**first['entity'],'private':True})
  with profile(self.root) as db:
   with self.assertRaisesRegex(RuntimeProblem,'study_auto_source_unavailable'):handle(db,self.root,command)
   t=getstate(db,TRACK+source['id']);t['nextScan']=0
   from core.application.runtime_study_auto import putstate
   with db:putstate(db,TRACK+source['id'],t);evaluate(db)
   self.assertIsNone(getstate(db,DRAFT+source['id']));self.assertFalse(getstate(db,TRACK+source['id'])['enabled'])
  self.assertFalse(any(x['targetId']==source['id'] for x in self.owner('list')['items']))
 def test_child_privacy_and_capacity_are_not_stale_success(self):
  from unittest.mock import patch
  s=self.save('Subject','Biology');r=self.rt('recording.begin',title='Lecture',subjectId=s['id'],audioRef='fixture')['recording'];rid=r['id']
  for n in range(3):self.rt('recording.segment',recordingId=rid,timeMs=1000*n,endMs=1000*n+700,provider='fixture',uncertain=False,text='Term '+str(n))
  self.track(r)
  with patch('core.application.runtime_study_auto.MAX_REFS',2):
   self.scan();d=self.draft(r);self.assertTrue(d['truncated']);self.assertEqual(d['total'],2)
   seg=self.rt('entity.get',id=d['items'][0]['citation']['sourceId'])['entity'];self.rt('entity.save',entity={**seg,'private':True})
   state=self.owner('list')['items'][0];self.assertEqual(state['status'],'stale');self.assertIsNone(state['count'])
   with self.assertRaisesRegex(RuntimeProblem,'study_auto_stale_refresh'):self.draft(r)
 def test_verified_choice_and_matching(self):
  src=self.save('Source','Текст','Ядро — структура; клетка — единица. Клетка содержит ядро.')
  with profile(self.root) as db:
   c=extract(db,{'sourceIds':[src['id']],'query':'ядро','limit':1})['items'][0]['citation']
   choice={'mode':'choice','options':['Ядро','Неопределённый вариант'],'correct':0,'citation':c}
   pairs={'mode':'matching','pairs':[{'left':'Ядро','right':'структура','citation':c},{'left':'клетка','right':'единица','citation':c}]}
   for spec in (choice,pairs):
    self.assertTrue(assessment(db,self.root,{'action':'validate','spec':spec})['valid'])
  for spec,answer in ((choice,'0'),(pairs,json.dumps(['структура','единица'],ensure_ascii=False))):
   q=self.save('Question','Проверка',meta={'assessment':spec,'evidenceSourceIds':[src['id']]})
   with profile(self.root) as db:
    result=assessment(db,self.root,{'action':'evaluate','questionId':q['id'],'revision':q['revision'],'answer':answer})
    self.assertEqual(result['status'],'equivalent')
