from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch
from pathlib import Path

from streamlit.testing.v1 import AppTest

from medilens_mobile_ui import _status


class MobileUITests(TestCase):
    def test_app_language_switch_then_search_does_not_restore_button_state(self):
        root = Path(__file__).resolve().parents[1]
        with patch('medilens_storage._bridge', return_value={'data': None, 'today': '2026-12-08'}):
            app = AppTest.from_file(str(root / 'app.py')).run()
            self.assertFalse(app.exception)
            app.segmented_control(key='medilens_language').set_value('ko').run()
            self.assertFalse(app.exception)
            app.segmented_control(key='ml_mobile_market').set_value('KR').run()
            app.text_input(key='ml_mobile_query').set_value('Tylenol 500mg')
            with patch('medilens_mobile_ui.find_products', return_value={'products': [], 'hasMore': False}):
                next(button for button in app.button if button.label == '한국 의약품 찾기').click().run()
                self.assertFalse(app.exception)
                app.segmented_control(key='medilens_language').set_value('en').run()
                self.assertFalse(app.exception)
                self.assertEqual(app.text_input(key='ml_mobile_query').value, 'Tylenol 500mg')
            app.segmented_control(key='ml_mobile_view').set_value('wallet').run()
            app.segmented_control(key='medilens_language').set_value('ko').run()
            self.assertFalse(app.exception)
            self.assertEqual(app.segmented_control(key='ml_mobile_view').value, 'wallet')

    def test_initial_browser_restore_finishes_before_wallet_actions_are_available(self):
        with patch('medilens_storage._bridge', return_value=None):
            app = AppTest.from_string('from medilens_mobile_ui import render_mobile\nrender_mobile("en")').run()
            self.assertFalse(app.exception)
            self.assertFalse(app.text_input)
            self.assertFalse(app.segmented_control)
        with patch('medilens_storage._bridge', return_value={'data': None, 'today': '2026-12-08'}):
            app.run()
            self.assertFalse(app.exception)
            self.assertTrue(app.text_input)
            self.assertEqual(app.segmented_control(key='ml_mobile_view').value, 'search')

    def app(self, lang='ko'):
        return AppTest.from_string(
            "import streamlit as st\nst.session_state['ml_storage_restored'] = True\n"
            'from medilens_mobile_ui import render_mobile\n'
            f'render_mobile({lang!r})\n').run()

    def test_empty_amount_never_becomes_confirmed_or_assumed_unpublished(self):
        for amount in (None, {}, {'ko': '', 'en': ' '}):
            self.assertEqual(_status({'amount': amount, 'amountStatus': 'confirmed'}, 'ko')[0], 'unavailable')
            self.assertEqual(_status({'amount': amount}, 'ko')[0], 'unavailable')
            self.assertEqual(_status({'amount': amount, 'amountStatus': 'not-published'}, 'ko')[0], 'not-published')
        self.assertEqual(_status({'amount': {'ko': '', 'en': '0.395 g per mL'}}, 'ko')[0], 'confirmed')
        self.assertEqual(_status({'amount': {'en': 'basis unverified'}, 'amountStatus': 'unavailable'}, 'en')[0], 'unavailable')

    def test_open_sample_save_toggle_remove_undo_and_passport(self):
        app = self.app()
        self.assertFalse(app.exception)
        app.segmented_control(key='ml_mobile_market').set_value('KR').run()
        app.button(key='ml_mobile_example_202106092').click().run()
        self.assertFalse(app.exception)
        app.button(key='ml_mobile_save_KR:202106092').click().run()
        self.assertFalse(app.exception)
        saved = deepcopy(app.session_state['ml_wallet']['entries'][0])
        self.assertTrue(saved['active'])
        app.segmented_control(key='ml_mobile_view').set_value('wallet').run()
        self.assertFalse(app.exception)
        app.toggle(key='ml_active_KR:202106092').set_value(False).run()
        self.assertFalse(app.session_state['ml_wallet']['entries'][0]['active'])
        app.button(key='ml_wallet_remove_KR:202106092').click().run()
        self.assertEqual(app.session_state['ml_wallet']['entries'], [])
        app.button(key='ml_wallet_undo_button').click().run()
        self.assertFalse(app.exception)
        restored = app.session_state['ml_wallet']['entries'][0]
        self.assertFalse(restored['active'])
        self.assertEqual(restored['savedAt'], saved['savedAt'])
        app.button(key='ml_wallet_open_KR:202106092').click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.segmented_control(key='ml_mobile_view').value, 'search')
        self.assertTrue(app.session_state['ml_mobile_saved'])
        app.segmented_control(key='ml_mobile_view').set_value('passport').run()
        self.assertFalse(app.exception)

    def test_search_loads_exact_record_then_saves_partial_evidence(self):
        app = self.app('en')
        app.segmented_control(key='ml_mobile_market').set_value('KR').run()
        app.button(key='ml_mobile_example_202106092').click().run()
        fixture = deepcopy(app.session_state['ml_mobile_product'])
        fixture.pop('example', None)
        fixture['labelStatus'] = 'partial'
        fixture['ingredients'][1]['amountStatus'] = 'unavailable'
        candidate = {key: fixture[key] for key in ('id', 'name')}
        candidate['maker'] = 'Verified maker'
        page = {'products': [candidate], 'page': 1, 'hasMore': False, 'snapshot': {'asOf': '2026-12-07'}}
        with patch('medilens_mobile_ui.find_products', return_value=page), patch('medilens_mobile_ui.load_product', return_value=fixture):
            app.text_input(key='ml_mobile_query').set_value('Tylenol 500mg')
            next(button for button in app.button if button.label == 'Find Korean medicine').click().run()
            self.assertFalse(app.exception)
            app.button(key='ml_mobile_open_202106092').click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state['ml_mobile_product']['id'], '202106092')
            self.assertFalse(app.session_state['ml_mobile_saved'])
            app.button(key='ml_mobile_save_KR:202106092').click().run()
        self.assertFalse(app.exception)
        saved = app.session_state['ml_wallet']['entries'][0]['product']
        self.assertEqual(saved['labelStatus'], 'partial')
        self.assertEqual(saved['ingredients'][1]['amountStatus'], 'unavailable')
        self.assertEqual(saved['ingredients'][0]['amount'], fixture['ingredients'][0]['amount'])
        app.segmented_control(key='ml_mobile_view').set_value('wallet').run()
        self.assertFalse(app.exception)
        self.assertTrue(any('partial' in text.value.lower() for text in app.markdown))
