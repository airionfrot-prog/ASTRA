import tempfile
import unittest
from core.adapters.storage import profile
from core.application.agent import agent


class LibraryAgent(unittest.TestCase):
    def test_scoped_retrieval_and_revision(self):
        with tempfile.TemporaryDirectory() as folder, profile(folder) as db:
            def call(action, **kw):
                return agent(db, dict(action=action, **kw))

            leaf = call('folders', path=['Курс', 'Ткани'])
            self.assertFalse(call('folders', path=['курс','ткани'])['created'])
            root = call('folders', path=['Курс'])
            other = call('folders', path=['Другое'])
            doc = call('create',space='workspace',fields=dict(name='Презентация',tool=1,
                       text='Гистология тканей\n---\nМетоды исследования'))
            ref = dict(id=doc['id'],space='workspace',revision=doc['revision'])
            call('update',**ref,fields=dict(project='Атлас',course='study-2',folderId=leaf['folderId']))
            with self.assertRaisesRegex(ValueError,'conflict'):
                call('update',**ref,fields=dict(project='Изменён'))
            scope=dict(course='study-2',project='Атлас',folderId=root['folderId'])
            self.assertEqual(call('list',**scope)['items'][0]['path'],leaf['path'])
            q=dict(**scope,query='гистология',passages=True)
            self.assertEqual([x['location'] for x in call('search',**q)],['Слайд 1'])
            for change in (dict(project='Другой'),dict(course='study-1'),dict(folderId=other['folderId'])):
                self.assertFalse(call('search',**{**q,**change}))
            with self.assertRaisesRegex(ValueError,'not_found'):
                call('search',**{**q,'folderId':'absent'})
            entry=call('create',space='memory',fields=dict(text='Заметка'))
            linked=call('update',space='memory',id=entry['id'],revision=entry['revision'],
                        fields=dict(course='study-2',folderId=leaf['folderId']))
            self.assertEqual(linked['space'],'study')
            self.assertEqual(call('read',space='study',id=entry['id'])['record']['text'],'Заметка')

