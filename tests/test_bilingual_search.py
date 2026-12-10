"""Search spelling connections preserve exact source products and quantities."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from medilens_search_names import resolve_search_name
from medilens_us import search_products
from mfds_mobile.search_queries import BRAND_ALIASES, alias
from mfds_mobile.snapshot_search import search_snapshot


LABELS = {'metadata': {'current_page': 1, 'total_pages': 1}, 'data': [
    {'setid': '583dac53-65e7-4710-912a-ecd89d07ad03', 'title': 'Original source name [Original labeler]'}]}


class BilingualNamesTests(TestCase):
    def test_reviewed_case_brands_and_active_names_connect_without_replacing_products(self):
        for ko, en, kind in [('자디앙', 'Jardiance', 'brand'), ('코자정', 'Cozaar', 'brand'),
                             ('리피토', 'Lipitor', 'brand'), ('메트포르민', 'Metformin', 'ingredient'),
                             ('엠파글리플로진', 'Empagliflozin', 'ingredient'), ('로사르탄', 'Losartan', 'ingredient'),
                             ('아토르바스타틴', 'Atorvastatin', 'ingredient'), ('아스피린', 'Aspirin', 'ingredient')]:
            with self.subTest(ko=ko):
                resolved = resolve_search_name(ko)
                self.assertEqual(resolved['resolvedQuery'], en)
                self.assertEqual(resolved['kind'], kind)
                self.assertTrue(resolved['sources'])
                self.assertEqual(resolved['originalQuery'], ko)

    def test_salts_grades_and_quantity_suffix_are_preserved(self):
        salt = resolve_search_name('메트포르민염산염 500 mg')
        self.assertEqual(salt['resolvedQuery'], 'Metformin Hydrochloride 500 mg')
        self.assertIn('4000', resolve_search_name('폴리에틸렌글리콜4000')['resolvedQuery'])
        self.assertIn('400', resolve_search_name('폴리에틸렌글리콜400')['resolvedQuery'])
        self.assertNotEqual(resolve_search_name('폴리에틸렌글리콜4000')['resolvedQuery'],
                            resolve_search_name('폴리에틸렌글리콜400')['resolvedQuery'])
        self.assertEqual(resolve_search_name('자디앙10mg')['resolvedQuery'], 'Jardiance 10mg')
        self.assertEqual(resolve_search_name('메트포르민 수화물')['resolvedQuery'], '메트포르민 수화물')

    def test_unknown_brands_and_identifiers_are_not_guessed_or_substituted(self):
        for query in ['다이아벡스', '자디앙플러스', '198500321', '69367-381',
                      '583dac53-65e7-4710-912a-ecd89d07ad03', 'metformin 500', 'Unknown Brand']:
            with self.subTest(query=query):
                self.assertEqual(resolve_search_name(query)['resolvedQuery'], query)

    def test_brand_in_active_scope_has_explicit_recovery_status(self):
        result = resolve_search_name('자디앙', scope='active')
        self.assertEqual(result['status'], 'scope-mismatch')
        self.assertFalse(result['changed'])
        self.assertEqual(result['resolvedQuery'], '자디앙')
        with patch('medilens_us.search_labels') as source:
            response = search_products('자디앙', scope='active')
        source.assert_not_called()
        self.assertTrue(response['metadata']['searchBlocked'])
        self.assertEqual(response['products'], [])

    def test_ambiguous_standard_name_is_not_chosen_automatically(self):
        entries = [{'name': name, 'kind': 'ingredient', 'source': {'title': 'source', 'url': 'https://example.org'}}
                   for name in ['Name one', 'Name two']]
        with patch('medilens_search_names._index', return_value={'중복이름': entries}):
            result = resolve_search_name('중복이름')
        self.assertEqual(result['status'], 'ambiguous')
        self.assertEqual(result['resolvedQuery'], '중복이름')

    def test_daily_med_receives_same_name_and_returns_original_label_for_both_languages(self):
        original = deepcopy(LABELS)
        for query in ['자디앙', 'Jardiance']:
            with self.subTest(query=query), patch('medilens_us.search_labels', return_value=LABELS) as source:
                result = search_products(query)
                source.assert_called_once_with('Jardiance', page=1, name_type='both')
                self.assertEqual(result['products'][0]['id'], LABELS['data'][0]['setid'])
                self.assertEqual(result['products'][0]['name']['en'], LABELS['data'][0]['title'])
                self.assertEqual(result['metadata']['searchName']['originalQuery'], query)
        self.assertEqual(LABELS, original)

    def test_korean_roster_name_connections_do_not_mix_unrelated_cozaar_brands(self):
        records = [dict(code=str(index), name=ko, english_name=en, company='Source maker', active_names='[]')
                   for index, (ko, en) in enumerate([('코자정', 'Cozaar Tab.'), ('코자미정', 'Cozami Tab.'),
                                                    ('리피토정80밀리그램', 'LIPITO TAB. 80MG')])]
        with patch('mfds_mobile.snapshot_search.snapshot_records', return_value=(records, {'asOf': '2026-12-07'})):
            ko = search_snapshot('코자', 'brand', 1)
            en = search_snapshot('Cozaar', 'brand', 1)
            lipitor = search_snapshot('Lipitor', 'brand', 1)
        self.assertEqual([row['ITEM_SEQ'] for row in ko[0]], [row['ITEM_SEQ'] for row in en[0]])
        self.assertEqual([row['ITEM_SEQ'] for row in ko[0]], ['0'])
        self.assertEqual(lipitor[0][0]['ITEM_ENG_NAME'], 'LIPITO TAB. 80MG')
        self.assertEqual(alias(BRAND_ALIASES, 'Diabex'), 'Diabex')


class BilingualSearchUITests(TestCase):
    def test_connected_name_is_visible_and_brand_scope_recovery_keeps_user_query(self):
        source = ('import streamlit as st\nfrom medilens_mobile_ui import _search_us\n_search_us("ko")')
        def search(query, page, scope):
            return {'products': [], 'page': page, 'hasMore': False,
                    'metadata': {'searchName': resolve_search_name(query, scope=scope)}}
        with patch('medilens_mobile_ui.find_us_products', side_effect=search):
            app = AppTest.from_string(source, default_timeout=10).run()
            app.text_input(key='ml_mobile_query').set_value('자디앙')
            app.segmented_control(key='ml_us_kind').set_value('active')
            app.button[0].click().run()
            self.assertFalse(app.exception)
            app.button(key='ml_us_retry_brand').click().run()
            self.assertFalse(app.exception)
            self.assertEqual(app.session_state['ml_us_search'], ('자디앙', 'all'))
            self.assertEqual(app.text_input(key='ml_mobile_query').value, '자디앙')
            self.assertTrue(any('자디앙 → Jardiance' in item.value for item in app.info))
