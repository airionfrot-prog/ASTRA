import tempfile
import unittest
from core.adapters.storage import profile
from core.application.universe import sync
from core.application.library import retrieve

class AudioSearch(unittest.TestCase):
    def test_audio_timestamps(self):
        with tempfile.TemporaryDirectory() as t, profile(t) as db:
            course='study-1'
            doc=dict(id='audio1',name='Лекция',tool=9,course=course,text='Введение',
                     transcript='00:00:00  Начало урока\n00:03:17  Нервная ткань',
                     audioOutline='00:03:17\n• Нервная ткань')
            rev=sync(db,{'workspace':dict(rev=0,data=[doc])})
            query=dict(query='нервная',course=course,space='study')
            self.assertEqual({x['location'] for x in retrieve(db,query)},
                             {'Расшифровка · 00:03:17','Конспект · 00:03:17'})
            doc.update(transcript='',audioOutline='')
            sync(db,{'workspace':dict(rev=rev['workspace'],data=[doc])})
            self.assertFalse(retrieve(db,query))

