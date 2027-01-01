import tempfile
import unittest
from core.adapters.storage import profile
from core.application.agent import agent
from core.application.universe import snapshot

class AcademicTools(unittest.TestCase):
    def test_grade(self):
        with tempfile.TemporaryDirectory() as path, profile(path) as db:
            request=dict(action='grade_add',course='анатомии',grade=5,request_id='one')
            self.assertEqual(agent(db,request)['grades'],[5])
            self.assertEqual(agent(db,request)['grades'],[5])
            with self.assertRaises(ValueError):
                agent(db,dict(request,grade=6))
            self.assertEqual(agent(db,dict(action='study_progress',course='study-1'))['average'],5)
            self.assertEqual(len(snapshot(db,'memory')['data']),1)

    def test_routes(self):
        with tempfile.TemporaryDirectory() as path, profile(path) as db:
            agent(db,dict(action='memory_save',text='Запись #контекст'))
            agent(db,dict(action='document_create',name='План',text='Черновик'))
            agent(db,dict(action='create',space='organizer',fields=dict(text='Встреча')))
            self.assertEqual(agent(db,dict(action='agenda',date='today'))['tasks'][0]['title'],'Встреча')
            self.assertEqual(snapshot(db,'workspace')['data'][0]['name'],'План')
            self.assertEqual(snapshot(db,'memory')['data'][0]['text'],'Запись #контекст')
