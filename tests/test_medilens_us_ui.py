from copy import deepcopy
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from composition import parse_spl
from medilens_storage import empty_wallet, valid_wallet
from medilens_us import USUnavailable, UnsupportedProductStructure, products_from_record


class USWorkspaceTests(TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).with_name('fixtures') / 'medilens_us' / 'tacrolimus.xml'
        cls.record = parse_spl(path.read_bytes(), retrieved_at='2026-12-09T12:00:00+00:00')
        cls.products = products_from_record(cls.record)
        # The adapter separately tests every full label section. These UI cases
        # retain one whole statement to focus on product selection and storage.
        for product in cls.products:
            product['summaries'] = product['summaries'][:1]
        cls.candidate = {'id': cls.record['setid'], 'setid': cls.record['setid'],
                         'name': {'ko': 'Tacrolimus', 'en': 'Tacrolimus'}, 'maker': 'Source labeler'}

    def app(self, lang='ko'):
        return AppTest.from_string(
            "import streamlit as st\nst.session_state['ml_storage_restored'] = True\n"
            f'from medilens_mobile_ui import render_mobile\nrender_mobile({lang!r})\n'
        ).run(timeout=20)

    def test_new_search_starts_with_dailymed_before_korea_in_both_languages(self):
        for lang, labels in (('ko', ['미국 · DailyMed', '한국 · 식약처']),
                             ('en', ['United States · DailyMed', 'Korea · MFDS'])):
            with self.subTest(lang=lang):
                app = self.app(lang)
                self.assertFalse(app.exception)
                selector = app.segmented_control(key='ml_mobile_market')
                self.assertEqual(selector.options, labels)
                self.assertEqual(selector.value, 'US')
                submit_label = '미국 의약품 찾기' if lang == 'ko' else 'Find U.S. medicine'
                self.assertTrue(any(button.label == submit_label for button in app.button))

    def test_explicit_korean_selection_and_market_handoff_survive_the_us_default(self):
        app = self.app()
        app.segmented_control(key='ml_mobile_market').set_value('KR').run(timeout=20)
        app.run(timeout=20)
        self.assertFalse(app.exception)
        self.assertEqual(app.segmented_control(key='ml_mobile_market').value, 'KR')
        self.assertTrue(any(button.label == '한국 의약품 찾기' for button in app.button))
        app.segmented_control(key='ml_mobile_market').set_value('US').run(timeout=20)
        app.session_state['ml_mobile_requested_market'] = 'KR'
        app.run(timeout=20)
        self.assertFalse(app.exception)
        self.assertEqual(app.segmented_control(key='ml_mobile_market').value, 'KR')
        self.assertNotIn('ml_mobile_requested_market', app.session_state)
        app.segmented_control(key='ml_mobile_market').set_value('US').run(timeout=20)
        self.assertEqual(app.segmented_control(key='ml_mobile_market').value, 'US')

    def test_us_label_requires_exact_product_choice_and_preserves_the_chosen_evidence_in_wallet(self):
        app = self.app()
        app.segmented_control(key='ml_mobile_market').set_value('US').run(timeout=20)
        app.text_input(key='ml_mobile_query').set_value('Tacrolimus')
        page = {'products': [self.candidate], 'page': 1, 'hasMore': False}
        with patch('medilens_mobile_ui.find_us_products', return_value=page), \
                patch('medilens_mobile_ui.load_us_products', return_value=deepcopy(self.products)):
            next(b for b in app.button if b.label == '미국 의약품 찾기').click().run(timeout=20)
            self.assertFalse(app.exception)
            app.button(key='ml_us_label_' + self.record['setid']).click().run(timeout=20)
            self.assertNotIn('ml_mobile_product', app.session_state)
            chosen = self.products[1]
            app.selectbox(key='ml_us_product_choice_' + self.record['setid']).select(chosen['id']).run(timeout=20)
            app.button(key='ml_us_confirm_' + self.record['setid']).click().run(timeout=20)
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state['ml_mobile_product']['id'], chosen['id'])
            app.button(key='ml_mobile_save_US:' + chosen['id']).click().run(timeout=20)
            self.assertFalse(app.exception)
        saved = app.session_state['ml_wallet']['entries'][0]['product']
        self.assertEqual(saved['ndc'], chosen['ndc'])
        self.assertEqual(saved['ingredients'], chosen['ingredients'])
        self.assertEqual(saved['summaries'], chosen['summaries'])
        app.segmented_control(key='ml_mobile_view').set_value('wallet').run(timeout=20)
        self.assertFalse(app.exception)

    def test_switching_country_clears_a_different_product_and_failed_us_lookup_never_uses_korean_fallback(self):
        app = self.app()
        app.segmented_control(key='ml_mobile_market').set_value('KR').run(timeout=20)
        app.button(key='ml_mobile_example_202106092').click().run(timeout=20)
        app.segmented_control(key='ml_mobile_market').set_value('US').run(timeout=20)
        self.assertNotIn('ml_mobile_product', app.session_state)
        app.text_input(key='ml_mobile_query').set_value('unavailable label')
        with patch('medilens_mobile_ui.find_us_products', side_effect=USUnavailable('offline')), \
                patch('medilens_mobile_ui.find_products') as korean:
            next(b for b in app.button if b.label == '미국 의약품 찾기').click().run(timeout=20)
        self.assertFalse(app.exception)
        self.assertTrue(app.error)
        korean.assert_not_called()
        self.assertNotIn('ml_mobile_product', app.session_state)

    def test_unsupported_kit_shows_exact_original_label_instead_of_an_outage(self):
        app = self.app('en')
        app.segmented_control(key='ml_mobile_market').set_value('US').run(timeout=20)
        app.text_input(key='ml_mobile_query').set_value('Paxlovid')
        page = {'products': [self.candidate], 'page': 1, 'hasMore': False}
        with patch('medilens_mobile_ui.find_us_products', return_value=page), \
                patch('medilens_mobile_ui.load_us_products', side_effect=UnsupportedProductStructure('unsupported')):
            next(b for b in app.button if b.label == 'Find U.S. medicine').click().run(timeout=20)
            app.button(key='ml_us_label_' + self.record['setid']).click().run(timeout=20)
        self.assertFalse(app.exception)
        self.assertTrue(any('not yet supported' in warning.value for warning in app.warning))
        self.assertFalse(app.error)
        self.assertNotIn('ml_mobile_product', app.session_state)
        self.assertTrue(any(self.record['setid'] in link.proto.url for link in app.get('link_button')))

    def test_language_switch_preserves_us_market_and_query_without_restoring_action_buttons(self):
        root = Path(__file__).resolve().parents[1]
        with patch('medilens_storage._bridge', return_value={'data': None, 'today': '2026-12-09'}), \
                patch('medilens_mobile_ui.find_us_products', return_value={'products': [], 'hasMore': False}):
            app = AppTest.from_file(str(root / 'app.py')).run(timeout=20)
            app.segmented_control(key='ml_mobile_market').set_value('US').run(timeout=20)
            app.text_input(key='ml_mobile_query').set_value('Allegra')
            next(b for b in app.button if b.label == 'Find U.S. medicine').click().run(timeout=20)
            app.segmented_control(key='medilens_language').set_value('ko').run(timeout=20)
            self.assertFalse(app.exception)
            self.assertEqual(app.segmented_control(key='ml_mobile_market').value, 'US')
            self.assertEqual(app.text_input(key='ml_mobile_query').value, 'Allegra')
            next(b for b in app.button if b.label == '미국 의약품 찾기').click().run(timeout=20)
            self.assertFalse(app.exception)

    def test_us_package_flow_opens_only_a_product_from_the_exact_package_match(self):
        app = self.app()
        app.segmented_control(key='ml_mobile_market').set_value('US').run(timeout=20)
        app.segmented_control(key='ml_mobile_mode').set_value('scan').run(timeout=20)
        app.text_input(key='ml_us_code').set_value('50580-488-10').run(timeout=20)
        with patch('package_scan.package_matches', return_value=[(self.record, 0, '50580-488-10')]), \
                patch('medilens_us.product_from_record', return_value=deepcopy(self.products[0])):
            app.button(key='ml_us_scan_submit').click().run(timeout=20)
        self.assertFalse(app.exception)
        confirm = next(b for b in app.button if b.key.startswith('ml_us_confirm_package-'))
        confirm.click().run(timeout=20)
        self.assertEqual(app.session_state['ml_mobile_product']['id'], self.products[0]['id'])

    def test_failed_new_label_or_package_never_leaves_an_old_product_save_action(self):
        app = self.app()
        app.segmented_control(key='ml_mobile_market').set_value('US').run(timeout=20)
        app.session_state['ml_mobile_product'] = deepcopy(self.products[0])
        app.session_state['ml_us_search'] = ('Tacrolimus', 'all')
        page = {'products': [self.candidate], 'page': 1, 'hasMore': False}
        with patch('medilens_mobile_ui.find_us_products', return_value=page), \
                patch('medilens_mobile_ui.load_us_products', side_effect=USUnavailable('offline')):
            app.run(timeout=20)
            app.button(key='ml_us_label_' + self.record['setid']).click().run(timeout=20)
        self.assertFalse(app.exception)
        self.assertNotIn('ml_mobile_product', app.session_state)
        self.assertFalse(any(b.key.startswith('ml_mobile_save_') for b in app.button))
        app.segmented_control(key='ml_mobile_mode').set_value('scan').run(timeout=20)
        app.session_state['ml_mobile_product'] = deepcopy(self.products[0])
        app.text_input(key='ml_us_code').set_value('not-an-ndc').run(timeout=20)
        app.button(key='ml_us_scan_submit').click().run(timeout=20)
        self.assertFalse(app.exception)
        self.assertNotIn('ml_mobile_product', app.session_state)
        self.assertFalse(any(b.key.startswith('ml_mobile_save_') for b in app.button))


class USOptionalEvidenceValidationTests(TestCase):
    def test_bad_indication_and_route_fields_reject_a_backup_without_changing_a_valid_wallet(self):
        product = deepcopy(USWorkspaceTests.products[0]) if hasattr(USWorkspaceTests, 'products') else products_from_record(
            parse_spl((Path(__file__).with_name('fixtures') / 'medilens_us' / 'tacrolimus.xml').read_bytes()))[0]
        wallet = empty_wallet()
        wallet['entries'] = [{'key': 'US:' + product['id'], 'product': product, 'active': True, 'savedAt': '2026-12-09T12:00:00Z'}]
        before = valid_wallet(wallet)
        for fields in ({'routes': 'ORAL'}, {'routes': ['ORAL', 1]}, {'indication': {'en': 1}},
                       {'indicationSourceUrl': 'javascript:alert(1)'}, {'indicationExcerpt': 'true'}):
            changed = deepcopy(wallet)
            changed['entries'][0]['product'].update(fields)
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                valid_wallet(changed)
        self.assertEqual(valid_wallet(wallet), before)
