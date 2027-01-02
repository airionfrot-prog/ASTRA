from unittest import TestCase
from tempfile import TemporaryDirectory
from pathlib import Path
from uuid import uuid4
from datetime import datetime,timezone
from core.application.study_assessment import compare,coverage,handle
from core.application.runtime_entities import RuntimeProblem,native
from core.adapters.storage import profile
class AssessmentTest(TestCase):
    def test_exact_algebra_and_limits(self):
        for a,b,v in [('m*a','a*m',['m','a']),('(x+y)^2','x^2+2*x*y+y^2',['x','y']),('x/y','2*x/(2*y)',['x','y']),('0.5*x','x/2',['x']),('x^-1','1/x',['x'])]:
            self.assertEqual('equivalent',compare(a,b,v)['status'])
        self.assertEqual('different',compare('m*a','m+a',['m','a'])['status'])
        self.assertEqual('different',compare('m*a','a*m',['m','a'],'Н','кг')['status'])
        for a,b in [('(x^2-1)/(x-1)','x+1'),('x/(y/y)','x'),('x^0','1'),('x','sqrt(x)'),('x','__import__(x)'),('x','x/0'),('x','0^0'),('x','x^99')]:
            self.assertEqual('inconclusive',compare(a,b,['x','y'])['status'])
        r=coverage('Масса тела. Сила зависит от ускорения.',[{'phrase':'масса тела','points':2},{'phrase':'точное численное значение','points':3}])
        self.assertEqual(2,r['phrasePoints']);self.assertTrue(r['requiresHumanReview']);self.assertFalse(r['semanticAccuracyVerified'])
    def test_current_source_and_local_review(self):
        try:from core.application import runtime_evidence
        except ImportError:self.skipTest('Requires Stage4 verified evidence core')
        from core.application.runtime import handle as rt
        with TemporaryDirectory() as tmp,profile(Path(tmp)) as db:
            folder=Path(tmp)
            def rpc(action,**q):return rt(db,folder,{'op':'runtime','action':action,**q})
            def entity(kind,title,body='',meta=None,**extra):return rpc('entity.save',entity={'kind':kind,'title':title,'body':body,'meta':meta or {},**extra},requestId=str(uuid4()))['entity']
            source=entity('Source','QA verified etalon','Формула силы: m*a, единица Н. Масса тела. Ускорение тела.')
            citation=rpc('source.extract',sourceIds=[source['id']],query='Формула',limit=5)['items'][0]['citation']
            spec={'mode':'formula','reference':'m*a','variables':['m','a'],'unit':'Н','condition':'','citation':citation}
            self.assertTrue(handle(db,folder,{'action':'validate','spec':spec})['valid'])
            wrong={**spec,'reference':'m+a'}
            with self.assertRaises(RuntimeProblem):handle(db,folder,{'action':'validate','spec':wrong})
            q=entity('Question','QA формула',meta={'subjectId':'study-1','sourceId':source['id'],'evidenceSourceIds':[source['id']],'assessment':spec,'answer':'m*a Н'})
            fields={'questionId':q['id'],'revision':q['revision'],'answer':'a*m','unit':'Н'}
            result=handle(db,folder,{'action':'evaluate',**fields});self.assertEqual('equivalent',result['status']);self.assertFalse(result['officialGrade'])
            receipt={'action':'save_review',**fields,'confirm':'save-local-reviewed-assessment','requestId':str(uuid4()),'at':datetime.now(timezone.utc).isoformat()}
            r=handle(db,folder,receipt)['entity'];self.assertEqual('Review',r['kind']);self.assertFalse(r['meta']['officialGrade']);self.assertEqual(q['id'],r['meta']['sourceId'])
            self.assertEqual(r['id'],handle(db,folder,receipt)['entity']['id'])
            oral={'mode':'rubric','criteria':[{'phrase':'Масса тела','citation':citation,'points':2},{'phrase':'Ускорение тела','citation':citation,'points':3}]}
            v=entity('Question','QA устный ответ',meta={'subjectId':'study-1','sourceId':source['id'],'evidenceSourceIds':[source['id']],'assessment':oral,'answer':'Масса тела. Ускорение тела.'})
            fields2={'questionId':v['id'],'revision':v['revision'],'answer':'Масса тела важна.'}
            result2=handle(db,folder,{'action':'evaluate',**fields2});self.assertTrue(result2['requiresHumanReview']);self.assertEqual(2,result2['phrasePoints']);self.assertFalse(result2['semanticAccuracyVerified'])
            review={'action':'save_review',**fields2,'requestId':str(uuid4()),'at':datetime.now(timezone.utc).isoformat(),'confirm':'save-local-reviewed-assessment'}
            with self.assertRaises(RuntimeProblem):handle(db,folder,review)
            x=handle(db,folder,{**review,'reviewed':[True,False]})['entity'];self.assertEqual(2,x['meta']['selfReviewedPoints']);self.assertFalse(x['meta']['officialGrade'])
            # source revision changes after question creation -> no authoritative grade
            rpc('entity.save',entity={**source,'body':'Источник изменён'},requestId=str(uuid4()))
            with self.assertRaises(RuntimeProblem):handle(db,folder,{'action':'evaluate',**fields})
