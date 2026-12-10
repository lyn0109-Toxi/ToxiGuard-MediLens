"""User-facing passport workflows and the browser-persistence handoff contract.

All sessions use synthetic records and an in-memory storage bridge. No network,
browser storage or existing user records are read or written.
"""
from copy import deepcopy
import json
from unittest import TestCase
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from pharmacy import QUIZZES, add_learning, earn_quiz, empty_learning, learning_key
from medilens_storage import empty_wallet


PRODUCT = {
    'id': '202106092', 'market': 'KR', 'name': {'ko': '학습 검증정', 'en': 'Learning workflow tablet'},
    'form': {'ko': '정제', 'en': 'Tablet'}, 'strength': {'ko': '1정당 500 mg', 'en': '500 mg per tablet'},
    'sourceName': 'MFDS public label',
    'sourceUrl': 'https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=202106092',
    'ingredients': [
        {'kind': 'active', 'name': {'ko': '아세트아미노펜', 'en': 'Acetaminophen'},
         'amount': {'ko': '1정당 500 mg', 'en': '500 mg per tablet'}, 'amountStatus': 'confirmed'},
        {'kind': 'excipient', 'name': {'ko': '유당수화물', 'en': 'Lactose hydrate'},
         'amount': None, 'amountStatus': 'not-published'},
        {'kind': 'excipient', 'name': {'ko': '스테아르산마그네슘', 'en': 'Magnesium stearate'},
         'amount': None, 'amountStatus': 'unavailable'},
    ],
    'summaries': [],
}


def learning_record(number):
    return {'kind': 'excipient', 'name': {'ko': f'보관한 원문 성분 {number}', 'en': f'Saved original ingredient {number}'},
            'amount': None}


class PassportCapacityTests(TestCase):
    def test_full_passport_refuses_a_new_name_without_evicting_existing_records_or_stickers(self):
        progress = {'version': 1, 'entries': [learning_record(n) for n in range(300)],
                    'earnedQuizIds': [QUIZZES[0]['id']]}
        before = deepcopy(progress)
        result = add_learning(progress, PRODUCT['ingredients'][0])
        self.assertEqual(result, before)
        self.assertEqual(progress, before)
        self.assertIsNot(result, progress)
        self.assertEqual(add_learning(progress, progress['entries'][0]), before)

    def test_batch_at_capacity_adds_only_available_slots_and_preserves_all_older_names(self):
        progress = {'version': 1, 'entries': [learning_record(n) for n in range(299)], 'earnedQuizIds': []}
        before = deepcopy(progress)
        for ingredient in PRODUCT['ingredients']:
            progress = add_learning(progress, ingredient)
        self.assertEqual(progress['entries'][:299], before['entries'])
        self.assertEqual(len(progress['entries']), 300)
        self.assertEqual(progress['entries'][-1]['name'], PRODUCT['ingredients'][0]['name'])
        self.assertIsNone(progress['entries'][-1]['amount'])
        saved = deepcopy(progress)
        for ingredient in PRODUCT['ingredients']:
            progress = add_learning(progress, ingredient)
        self.assertEqual(progress, saved)


class MemoryDeviceBridge:
    """The real component's JSON command/payload/ack contract, without a browser."""
    def __init__(self, learning=None):
        self.saved = {'wallet': empty_wallet(), 'learning': deepcopy(learning or empty_learning())}
        self.writes = []

    def __call__(self, *, command, payload, **kwargs):
        if command:
            self.saved = json.loads(json.dumps(payload, ensure_ascii=False, allow_nan=False))
            self.writes.append({'command': command, 'payload': deepcopy(self.saved)})
            return {'ack': command, 'today': '2026-12-09'}
        return {'data': deepcopy(self.saved), 'today': '2026-12-09'}


def passport_app(*, product_context=False, lang='en'):
    # A language control triggers ordinary reruns, exposing disappearing feedback.
    source = (
        'import streamlit as st\n'
        'from medilens_storage import render_storage\n'
        'from pharmacy_ui import render_passport\n'
        f'lang = st.selectbox("Language", ["en", "ko"], index={0 if lang == "en" else 1}, key="test_language")\n'
        'if render_storage(lang):\n'
        f'    render_passport(lang, product={PRODUCT!r} if {product_context!r} else None)\n'
    )
    return AppTest.from_string(source, default_timeout=10).run()


def text_on_screen(app):
    return '\n'.join(str(item.value) for kind in ('markdown', 'info', 'success', 'warning', 'error', 'caption', 'text')
                     for item in getattr(app, kind))


def quiz_radio(app, quiz_id):
    return next(item for item in app.radio if '_quiz_' + quiz_id + '_' in item.key)


class PassportWorkflowTests(TestCase):
    def setUp(self):
        self.bridge = MemoryDeviceBridge()
        bridge_patch = patch('medilens_storage._bridge', side_effect=self.bridge)
        bridge_patch.start()
        self.addCleanup(bridge_patch.stop)

    def healthy(self, app):
        self.assertFalse(app.exception, [item.value for item in app.exception])

    def test_empty_home_passport_has_a_native_search_action(self):
        app = passport_app()
        self.healthy(app)
        app.button(key='ml_passport_find').click().run()
        self.healthy(app)
        self.assertEqual(app.session_state['ml_mobile_requested_view'], 'search')
        self.assertEqual(app.session_state['ml_learning'], empty_learning())

    def test_current_product_can_be_discovered_with_feedback_and_only_names_and_roles_are_saved(self):
        app = passport_app(product_context=True)
        self.healthy(app)
        app.button(key='ml_passport_add_current').click().run()
        self.healthy(app)
        progress = app.session_state['ml_learning']
        self.assertEqual(len(progress['entries']), len(PRODUCT['ingredients']))
        self.assertEqual({learning_key(item) for item in progress['entries']},
                         {learning_key(item) for item in PRODUCT['ingredients']})
        self.assertTrue(all(item.get('amount') is None and set(item) <= {'kind', 'name', 'amount'} for item in progress['entries']))
        self.assertEqual(self.bridge.saved['learning'], progress)
        self.assertTrue(self.bridge.writes)
        self.assertTrue(any('3' in item.value for item in list(app.success) + list(app.info)))
        if not app.button(key='ml_passport_add_current').disabled:
            app.button(key='ml_passport_add_current').click().run()
            self.assertEqual(app.session_state['ml_learning'], progress)
            self.assertTrue(any('already' in item.value.lower() for item in list(app.success) + list(app.info)))

    def test_wrong_answer_feedback_survives_unrelated_input_activity_and_language_changes(self):
        source = (
            'import streamlit as st\n'
            'from medilens_storage import render_storage\n'
            'from pharmacy_ui import render_pharmacy\n'
            'lang = st.selectbox("Language", ["en", "ko"], key="test_language")\n'
            'if render_storage(lang):\n'
            f'    render_pharmacy({PRODUCT!r}, lang)\n'
        )
        app = AppTest.from_string(source, default_timeout=10).run()
        def launch(feature):
            next(b for b in app.button if b.key.startswith('ml_pharmacy_open_' + feature + '_')).click().run()
            self.healthy(app)
        launch('passport')
        quiz = QUIZZES[0]
        quiz_radio(app, quiz['id']).set_value('zero').run()
        next(b for b in app.button if b.key.endswith('_submit_' + quiz['id'])).click().run()
        self.assertIn(quiz['explanation']['en'], text_on_screen(app))
        quiz_radio(app, QUIZZES[1]['id']).set_value('assume-safe').run()
        self.assertIn(quiz['explanation']['en'], text_on_screen(app))
        launch('tour')
        launch('passport')
        self.assertIn(quiz['explanation']['en'], text_on_screen(app))
        app.selectbox(key='test_language').set_value('ko').run()
        self.healthy(app)
        self.assertIn(quiz['explanation']['ko'], text_on_screen(app))
        quiz_radio(app, quiz['id']).set_value(quiz['correctId']).run()
        self.assertNotIn(quiz['explanation']['ko'], text_on_screen(app))
        next(b for b in app.button if b.key.endswith('_submit_' + quiz['id'])).click().run()
        self.healthy(app)
        self.assertIn(quiz['id'], app.session_state['ml_learning']['earnedQuizIds'])
        self.assertIn(quiz['explanation']['ko'], text_on_screen(app))

    def test_records_and_stickers_restore_across_sessions_and_clear_can_be_undone(self):
        app = passport_app(product_context=True)
        app.button(key='ml_passport_add_current').click().run()
        quiz = QUIZZES[0]
        quiz_radio(app, quiz['id']).set_value(quiz['correctId']).run()
        app.button(key='ml_passport_submit_' + quiz['id']).click().run()
        self.healthy(app)
        original = deepcopy(app.session_state['ml_learning'])
        self.assertEqual(original['earnedQuizIds'], [quiz['id']])
        restored = passport_app()
        self.healthy(restored)
        self.assertEqual(restored.session_state['ml_learning'], original)
        self.assertIn(quiz['explanation']['en'], text_on_screen(restored))
        app.button(key='ml_passport_clear').click().run()
        self.healthy(app)
        self.assertEqual(app.session_state['ml_learning'], empty_learning())
        self.assertEqual(self.bridge.saved['learning'], empty_learning())
        app.selectbox(key='test_language').set_value('ko').run()
        app.button(key='ml_passport_undo').click().run()
        self.healthy(app)
        self.assertEqual(app.session_state['ml_learning'], original)
        self.assertEqual(self.bridge.saved['learning'], original)
        fresh_after_undo = passport_app()
        self.healthy(fresh_after_undo)
        self.assertEqual(fresh_after_undo.session_state['ml_learning'], original)
        self.assertIn(quiz['explanation']['en'], text_on_screen(fresh_after_undo))

    def test_partial_add_at_capacity_reports_the_limit_and_never_discards_old_records(self):
        old_records = [learning_record(n) for n in range(299)]
        self.bridge.saved['learning'] = {'version': 1, 'entries': deepcopy(old_records), 'earnedQuizIds': []}
        app = passport_app(product_context=True)
        app.button(key='ml_passport_add_current').click().run()
        self.healthy(app)
        progress = app.session_state['ml_learning']
        self.assertEqual(progress['entries'][:299], old_records)
        self.assertEqual(len(progress['entries']), 300)
        warning = '\n'.join(item.value for item in app.warning)
        self.assertIn('2 ingredients', warning)
        self.assertIn('300', warning)
        self.assertIn('preserved', warning)
        self.assertEqual(self.bridge.saved['learning'], progress)

    def test_undo_merges_learning_and_stickers_earned_after_clearing(self):
        old = add_learning(empty_learning(), learning_record(1))
        old = earn_quiz(old, QUIZZES[0]['id'], QUIZZES[0]['correctId'])
        self.bridge.saved['learning'] = old
        app = passport_app(product_context=True)
        app.button(key='ml_passport_clear').click().run()
        app.button(key='ml_passport_add_current').click().run()
        quiz = QUIZZES[1]
        quiz_radio(app, quiz['id']).set_value(quiz['correctId']).run()
        app.button(key='ml_passport_submit_' + quiz['id']).click().run()
        current = deepcopy(app.session_state['ml_learning'])
        self.assertEqual(len(current['entries']), 3)
        app.button(key='ml_passport_undo').click().run()
        self.healthy(app)
        restored = app.session_state['ml_learning']
        self.assertEqual({learning_key(item) for item in restored['entries']},
                         {learning_key(item) for item in old['entries'] + current['entries']})
        self.assertEqual(set(restored['earnedQuizIds']), {QUIZZES[0]['id'], QUIZZES[1]['id']})
        self.assertEqual(self.bridge.saved['learning'], restored)

    def test_undo_over_capacity_keeps_current_records_and_the_original_snapshot(self):
        original = {'version': 1, 'entries': [learning_record(n) for n in range(300)], 'earnedQuizIds': []}
        self.bridge.saved['learning'] = deepcopy(original)
        app = passport_app(product_context=True)
        app.button(key='ml_passport_clear').click().run()
        app.button(key='ml_passport_add_current').click().run()
        current = deepcopy(app.session_state['ml_learning'])
        app.button(key='ml_passport_undo').click().run()
        self.healthy(app)
        self.assertEqual(app.session_state['ml_learning'], current)
        self.assertEqual(self.bridge.saved['learning'], current)
        self.assertEqual(app.session_state['ml_learning_undo']['learning'], original)
        self.assertTrue(any('300' in item.value and 'retained' in item.value for item in app.warning))
        self.assertTrue(any(button.key == 'ml_passport_undo' for button in app.button))
