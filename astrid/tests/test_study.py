import base64
from contextlib import ExitStack
from datetime import timedelta
import json
import tempfile
import unittest
from pathlib import Path

from core.adapters.storage import profile
from core.api.desktop import dispatch
from core.application import srs
from core.application.calendar import apply, snapshot
from core.application.imports import Problem
from core.application.study import queue, record_review

ROOT = Path(__file__).resolve().parents[1]


class StudyFixture(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        tmp = self.stack.enter_context(tempfile.TemporaryDirectory(prefix='Проверка обучения '))
        self.folder = Path(tmp)
        self.db = self.stack.enter_context(profile(self.folder))
        apply(self.db, snapshot(ROOT / 'tests/fixtures/first.csv'))
        self.lesson = self.db.execute(
            "SELECT id FROM occurrences WHERE external_key='stable-07'").fetchone()[0]

    def call(self, **request):
        return dispatch(self.db, self.folder, request)

    def import_demo(self):
        return self.call(action='dictionary_import_demo')

    def cards(self, template=None):
        sql = """SELECT c.id,c.template_id,st.due_at,c.front,c.back FROM study_cards c
            JOIN card_states st ON st.space_id=c.space_id AND st.card_id=c.id
            WHERE c.space_id='demo' AND c.status='active'"""
        params = []
        if template:
            sql += ' AND c.template_id=?'
            params.append(template)
        sql += ' ORDER BY c.created_at,c.id'
        return self.db.execute(sql, params).fetchall()


class DictionarySearch(StudyFixture):
    def test_t08_one_linked_sense_separate_forms_and_context(self):
        imported = self.import_demo()
        self.assertEqual(imported['cards']['created'], 8)
        self.assertEqual(imported['cards']['active'], 8)
        self.assertEqual(imported['counts']['concepts'], 1)
        self.assertEqual(imported['counts']['lexemes'], 3)
        self.assertEqual(imported['counts']['forms'], 8)
        expected_sense = 'sense-dens-tooth'
        for query in ('dens', 'dentium', 'tooth', 'teeth', 'зуб', 'DENTIUM'):
            result = self.call(action='dictionary_search', query=query)
            self.assertEqual(result['total'], 1, query)
            entry = result['items'][0]
            self.assertEqual(entry['concept']['id'], 'concept-dens')
            self.assertEqual(entry['sense']['id'], expected_sense)
            self.assertEqual({lexeme['language'] for lexeme in entry['lexemes']}, {'la', 'en', 'ru'})
            self.assertEqual(len(entry['lexemes']), 3)
            flat = [(form['form'], form['features_short'], form['features_ru'], form['is_lemma'], form['gloss_ru'])
                    for lexeme in entry['lexemes'] for form in lexeme['forms']]
            self.assertIn(('dentium', 'Gen. pl.', 'множественное число, родительный падеж', False, 'зубов'), flat)
            self.assertIn(('teeth', 'pl.', 'множественное число', False, 'зубы'), flat)
            self.assertEqual(len(flat), 8)
            self.assertEqual(len({(item[0], item[1]) for item in flat}), 8)
            self.assertTrue(entry['contexts'])
            context = entry['contexts'][0]
            self.assertIn('dentium', context['snippet'])
            self.assertIn('зубов', context['snippet'])
            self.assertEqual(context['source_label'], 'Демо-пример §14.1')
            self.assertEqual(context['lesson_id'], self.lesson)
            self.assertEqual(context['lesson_date'], '2027-02-01')
        self.assertEqual(self.call(action='dictionary_search', query='зубов')['total'], 1)
        self.assertEqual(self.call(action='dictionary_search', query='')['total'], 1)
        self.assertEqual(self.call(action='dictionary_search', query='нетакогослова')['total'], 0)

    def test_reimport_is_idempotent_and_cards_are_not_duplicated(self):
        self.import_demo()
        counts = {table: self.db.execute(f'SELECT count(*) FROM {table}').fetchone()[0]
                  for table in ('study_concepts', 'study_senses', 'study_lexemes', 'study_forms',
                                'study_contexts', 'study_cards', 'card_states')}
        again = self.import_demo()
        self.assertEqual(again['cards']['created'], 0)
        self.assertEqual(again['cards']['active'], 8)
        self.assertEqual(again['cards']['marked'], 0)
        for table, expected in counts.items():
            self.assertEqual(self.db.execute(f'SELECT count(*) FROM {table}').fetchone()[0], expected, table)
        self.assertEqual(self.db.execute("SELECT count(*) FROM review_events").fetchone()[0], 0)
        translated = [row for row in self.cards('translation')]
        self.assertEqual(len(translated), 3)
        self.assertTrue(any('dens, dentis m' in row[3] for row in translated))
        forms = [row for row in self.cards('form')]
        self.assertEqual(len(forms), 5)
        dentium = next(row for row in forms if 'dentium' in row[4])
        self.assertIn('Gen. pl.', dentium[3])
        self.assertIn('множественное число', dentium[4])
        self.assertIn('родительный падеж', dentium[4])
        self.assertIn('зубов', dentium[4])

    def test_invalid_dictionary_is_rejected_without_partial_rows(self):
        bad = base64.b64encode(b'{}').decode('ascii')
        with self.assertRaises(Problem):
            self.call(action='dictionary_import', data=bad)
        self.assertEqual(self.db.execute("SELECT count(*) FROM study_concepts").fetchone()[0], 0)
        with self.assertRaises(Problem):
            self.call(action='dictionary_search', query='x' * 101)
        with self.assertRaises(Problem):
            self.call(action='dictionary_import_demo', extra='1')


class Reviews(StudyFixture):
    T0 = '2027-02-01T10:00:00.000000+00:00'
    T1 = '2027-02-01T10:01:00.000000+00:00'
    T2 = '2027-02-01T10:02:00.000000+00:00'
    T3 = '2027-02-01T10:03:00.000000+00:00'

    def pick_card(self, front_part='dens, dentis m', template='translation'):
        rows = self.cards(template)
        return next(row[0] for row in rows if front_part in row[3])

    def test_t09_repeat_undo_rebuild_from_journal(self):
        self.import_demo()
        card = self.pick_card()
        initial = self.db.execute(
            "SELECT state_json,due_at FROM card_states WHERE card_id=?", (card,)).fetchone()
        due_before = self.call(action='review_queue', now=self.T0)
        self.assertEqual(due_before['counts']['due'], 0)
        self.assertEqual(due_before['counts']['new_available'], 8)
        self.assertEqual(due_before['counts']['new_limit'], 10)
        first = self.call(action='review_answer', card=card, review_id='review-1', rating='3',
                          occurred_at=self.T0, duration_ms='4200', error_kind='meaning')
        self.assertFalse(first['duplicate'])
        self.assertEqual(first['event']['rating'], 3)
        self.assertEqual(first['event']['result'], 'good')
        self.assertEqual(first['event']['before']['reps'], 0)
        self.assertEqual(first['event']['after']['reps'], 1)
        self.assertEqual(first['event']['error_kind'], 'meaning')
        self.assertEqual(first['event']['duration_ms'], 4200)
        self.assertEqual(first['event']['algorithm'], srs.ALGORITHM)
        self.assertEqual(first['event']['algorithm_version'], srs.ALGORITHM_VERSION)
        self.assertEqual(first['event']['parameters_version'], srs.PARAMETERS_VERSION)
        self.assertEqual(first['card']['state']['reps'], 1)
        self.assertFalse(first['card']['state']['is_new'])
        after_due = first['card']['state']['due_at']
        self.assertGreater(srs.parse_time(after_due), srs.parse_time(self.T0))
        stored = self.db.execute("""SELECT before_json,after_json,algorithm,algorithm_version,
            parameters_version,rating,occurred_at FROM review_events WHERE id='review-1'""").fetchone()
        self.assertEqual(json.loads(stored[0])['reps'], 0)
        self.assertEqual(json.loads(stored[1])['reps'], 1)
        self.assertEqual(stored[2:5], (srs.ALGORITHM, srs.ALGORITHM_VERSION, srs.PARAMETERS_VERSION))
        self.assertEqual(stored[5], 3)
        self.assertEqual(stored[6], self.T0)

        duplicate = self.call(action='review_answer', card=card, review_id='review-1', rating='3',
                              occurred_at=self.T0, duration_ms='4200', error_kind='meaning')
        self.assertTrue(duplicate['duplicate'])
        self.assertEqual(duplicate['card']['state']['due_at'], after_due)
        self.assertEqual(self.db.execute("SELECT count(*) FROM review_events").fetchone()[0], 1)
        with self.assertRaises(Problem):
            self.call(action='review_answer', card=card, review_id='review-1', rating='4',
                      occurred_at=self.T0, duration_ms='4200', error_kind='meaning')
        self.assertEqual(self.db.execute("SELECT count(*) FROM review_events").fetchone()[0], 1)

        not_due = self.call(action='review_queue', now='2027-02-01T10:05:00.000000+00:00')
        self.assertEqual(not_due['counts']['due'], 0)
        self.assertEqual(not_due['counts']['new_started_today'], 1)
        self.assertEqual(not_due['counts']['new_available'], 7)

        undone = self.call(action='review_undo', target='review-1', undo_id='undo-1', occurred_at=self.T1)
        self.assertFalse(undone['duplicate'])
        self.assertEqual(undone['event']['kind'], 'undo')
        self.assertEqual(undone['event']['target_id'], 'review-1')
        self.assertEqual(undone['event']['before']['reps'], 1)
        self.assertEqual(undone['event']['after']['reps'], 0)
        self.assertEqual(undone['card']['state']['reps'], 0)
        self.assertTrue(undone['card']['state']['is_new'])
        self.assertEqual(undone['card']['state']['due_at'], initial[1])
        self.assertEqual(undone['effective_reviews'], 0)
        history = self.call(action='review_history', card=card)
        self.assertEqual(len(history['events']), 2)
        self.assertTrue(history['events'][0]['canceled'])
        self.assertFalse(history['events'][1]['canceled'])
        self.assertEqual(history['events'][1]['id'], 'undo-1')
        self.assertEqual(self.db.execute("SELECT count(*) FROM review_events").fetchone()[0], 2)
        again_undo = self.call(action='review_undo', target='review-1', undo_id='undo-1', occurred_at=self.T1)
        self.assertTrue(again_undo['duplicate'])
        self.assertEqual(self.db.execute("SELECT count(*) FROM review_events").fetchone()[0], 2)
        with self.assertRaises(Problem):
            self.call(action='review_undo', target='review-1', undo_id='undo-2', occurred_at=self.T2)
        after_undo_queue = self.call(action='review_queue', now=self.T2)
        self.assertEqual(after_undo_queue['counts']['new_started_today'], 0)
        self.assertEqual(after_undo_queue['counts']['new_available'], 8)

        second = self.call(action='review_answer', card=card, review_id='review-2', rating='4',
                           occurred_at=self.T2, duration_ms='1500')
        self.assertFalse(second['duplicate'])
        self.assertEqual(second['event']['result'], 'easy')
        self.assertEqual(second['card']['state']['reps'], 1)
        self.assertGreater(srs.parse_time(second['card']['state']['due_at']),
                           srs.parse_time(self.T2) + timedelta(days=1))
        second_again = self.call(action='review_answer', card=card, review_id='review-2', rating='4',
                                 occurred_at=self.T2, duration_ms='1500')
        self.assertTrue(second_again['duplicate'])
        self.assertEqual(self.db.execute("SELECT count(*) FROM review_events").fetchone()[0], 3)

        before_rebuild = self.db.execute(
            "SELECT state_json,due_at,reps,lapses FROM card_states WHERE card_id=?", (card,)).fetchone()
        rebuilt = self.call(action='reviews_rebuild')
        self.assertEqual(rebuilt['cards'], 8)
        self.assertEqual(rebuilt['changed'], 0)
        self.assertTrue(rebuilt['consistent'])
        self.assertEqual(rebuilt['effective_reviews'], 1)
        self.assertEqual(self.db.execute(
            "SELECT state_json,due_at,reps,lapses FROM card_states WHERE card_id=?", (card,)).fetchone(),
            before_rebuild)

        with self.db:
            self.db.execute("""UPDATE card_states SET state_json='{}',due_at='2000-01-01T00:00:00.000000+00:00',
                reps=99,lapses=99 WHERE card_id=?""", (card,))
        repaired = self.call(action='reviews_rebuild')
        self.assertEqual(repaired['changed'], 1)
        self.assertTrue(repaired['consistent'])
        self.assertEqual(self.db.execute(
            "SELECT state_json,due_at,reps,lapses FROM card_states WHERE card_id=?", (card,)).fetchone(),
            before_rebuild)

    def test_new_card_daily_limit_and_settings(self):
        self.import_demo()
        changed = self.call(action='study_settings', new_per_day='1')
        self.assertEqual(changed['new_cards_per_day'], 1)
        self.assertFalse(changed['default'])
        q = self.call(action='review_queue', now=self.T0)
        self.assertEqual(q['settings']['new_cards_per_day'], 1)
        self.assertEqual(q['counts']['new_available'], 1)
        self.assertEqual(q['counts']['new_waiting'], 7)
        self.assertEqual(q['counts']['debt'], 7)
        self.assertEqual(len(q['cards']), 1)
        card = q['cards'][0]['id']
        self.call(action='review_answer', card=card, review_id='limit-1', rating='3', occurred_at=self.T0)
        q2 = self.call(action='review_queue', now=self.T1)
        self.assertEqual(q2['counts']['new_started_today'], 1)
        self.assertEqual(q2['counts']['new_available'], 0)
        self.assertEqual(q2['counts']['new_waiting'], 7)
        self.call(action='review_undo', target='limit-1', undo_id='limit-undo', occurred_at=self.T2)
        q3 = self.call(action='review_queue', now=self.T3)
        self.assertEqual(q3['counts']['new_started_today'], 0)
        self.assertEqual(q3['counts']['new_available'], 1)
        zero = self.call(action='study_settings', new_per_day='0')
        self.assertEqual(zero['new_cards_per_day'], 0)
        self.assertEqual(self.call(action='review_queue', now=self.T3)['counts']['new_available'], 0)
        for value in ('-1', '501', 'abc'):
            with self.assertRaises(Problem):
                self.call(action='study_settings', new_per_day=value)

    def test_review_rejects_bad_card_rating_and_time_order(self):
        self.import_demo()
        card = self.pick_card()
        with self.assertRaises(Problem):
            self.call(action='review_answer', card='missing', review_id='r-x', rating='3')
        with self.assertRaises(Problem):
            self.call(action='review_answer', card=card, review_id='r-y', rating='5')
        with self.assertRaises(Problem):
            self.call(action='review_answer', card=card, review_id='r-z', rating='3',
                      occurred_at='not-a-date')
        with self.assertRaises(Problem):
            self.call(action='review_undo', target='missing', undo_id='u-x')
        self.call(action='review_answer', card=card, review_id='r-order', rating='3', occurred_at=self.T2)
        with self.assertRaises(Problem):
            self.call(action='review_answer', card=card, review_id='r-early', rating='3', occurred_at=self.T1)
        self.assertEqual(self.db.execute("SELECT count(*) FROM review_events").fetchone()[0], 1)


class StudyBlocks(StudyFixture):
    def test_short_review_block_reserves_time_without_touching_lessons(self):
        created = self.call(action='study_block_create', date='2027-02-01', start='19:00', minutes='15')
        self.assertEqual(created['start'], '19:00')
        self.assertEqual(created['end'], '19:15')
        self.assertEqual(created['minutes'], 15)
        plan = self.call(action='study_plan', date='2027-02-01')
        self.assertEqual(len(plan['blocks']), 1)
        self.assertEqual(plan['blocks'][0]['id'], created['id'])
        next_block = self.call(action='study_block_create', date='2027-02-01', start='19:15', minutes='10')
        self.assertEqual(next_block['start'], '19:15')
        with self.assertRaises(Problem):
            self.call(action='study_block_create', date='2027-02-01', start='19:10', minutes='15')
        with self.assertRaises(Problem):
            self.call(action='study_block_create', date='2027-02-01', start='10:30', minutes='15')
        with self.assertRaises(Problem):
            self.call(action='study_block_create', date='2027-02-01', start='23:50', minutes='15')
        with self.assertRaises(Problem):
            self.call(action='study_block_create', date='2027-02-01', start='19:00', minutes='7')
        with self.assertRaises(Problem):
            self.call(action='study_block_create', date='2027-02-31', start='19:00', minutes='15')
        day = self.call(action='day', date='2027-02-01')
        self.assertEqual([block['id'] for block in day['studyBlocks']], [created['id'], next_block['id']])
        self.assertEqual(len(day['rows']), 2)
        self.assertEqual(day['date'], '2027-02-01')
        self.assertEqual(self.db.execute("SELECT count(*) FROM occurrences").fetchone()[0], 2)


if __name__ == '__main__':
    unittest.main()
