"""Comparison tasks using captured SPLs and the native Streamlit controls."""
from copy import deepcopy
from functools import lru_cache
import json
from pathlib import Path
from unittest import TestCase

from streamlit.testing.v1 import AppTest

from composition import parse_spl
from medilens_us import products_from_record
from pharmacy import product_key


FIXTURES = Path(__file__).with_name('fixtures')


@lru_cache(maxsize=8)
def products(name):
    path = FIXTURES / (name + '.xml')
    if not path.exists():
        path = FIXTURES / 'medilens_us_followup' / (name + '.xml')
    return products_from_record(parse_spl(path.read_bytes(), retrieved_at='2026-12-09T19:00:00+00:00'))


def compare_app(left, others=(), *, switch_language=False):
    code = 'import streamlit as st\nfrom pharmacy_ui import _compare, remember_product\n'
    code += f'current = {left!r}\nothers = {list(others)!r}\n'
    code += ('if "comparison_fixture_ready" not in st.session_state:\n'
             '    st.session_state["ml_mobile_product"] = current\n'
             '    st.session_state["ml_mobile_view"] = "wallet"\n'
             '    st.session_state["comparison_fixture_ready"] = True\n'
             'remember_product(current)\n'
             'for other in others:\n    remember_product(other)\n')
    code += ('lang = st.selectbox("Test language", ["en", "ko"], key="test_compare_language")\n'
             if switch_language else 'lang = "en"\n')
    code += '_compare(current, lang)\n'
    return AppTest.from_string(code, default_timeout=15).run()


def visible_text(app):
    values = [item.value for kind in ('markdown', 'caption', 'info', 'warning') for item in app.get(kind)]

    def strings(value):
        if isinstance(value, dict):
            return [text for child in value.values() for text in strings(child)]
        if isinstance(value, list):
            return [text for child in value for text in strings(child)]
        return [str(value)]

    for item in app.json:
        values.extend(strings(json.loads(item.value)))
    return '\n'.join(values)


class ComparisonWorkflowTests(TestCase):
    def test_same_name_strengths_have_distinct_options_with_ndc_and_original_basis(self):
        variants = products('metoprolol-er')
        self.assertEqual(len(variants), 4)
        app = compare_app(variants[0], variants[1:])
        self.assertFalse(app.exception)
        options = app.selectbox[0].options
        self.assertEqual(len(set(options)), 3)
        for option, variant in zip(options, variants[1:]):
            self.assertIn(variant['ndc'], option)
            self.assertIn(variant['strength']['en'], option)
            self.assertIn(variant['form']['en'], option)
        text = visible_text(app)
        self.assertIn('25 mg / 1 unit (amount basis: METOPROLOL TARTRATE)', text)
        self.assertIn('50 mg / 1 unit (amount basis: METOPROLOL TARTRATE)', text)

    def test_selected_strength_and_both_original_amounts_survive_language_switch(self):
        variants = products('metoprolol-er')
        app = compare_app(variants[0], variants[1:], switch_language=True)
        chooser = next(box for box in app.selectbox if box.key.startswith('ml_compare_product_'))
        chooser.select(product_key(variants[-1])).run()
        self.assertFalse(app.exception)
        self.assertIn('200 mg / 1 unit (amount basis: METOPROLOL TARTRATE)', visible_text(app))
        app.selectbox(key='test_compare_language').select('ko').run()
        self.assertFalse(app.exception)
        chooser = next(box for box in app.selectbox if box.key.startswith('ml_compare_product_'))
        self.assertEqual(chooser.value, product_key(variants[-1]))
        text = visible_text(app)
        self.assertIn('25 mg / 1 unit (amount basis: METOPROLOL TARTRATE)', text)
        self.assertIn('200 mg / 1 unit (amount basis: METOPROLOL TARTRATE)', text)

    def test_zero_shared_names_still_exposes_both_products_quantities_and_sources(self):
        left, right = products('prednisolone-acetate')[0], products('metoprolol-er')[0]
        app = compare_app(left, [right])
        self.assertFalse(app.exception)
        text = visible_text(app)
        for product in (left, right):
            self.assertIn(product['ndc'], text)
            self.assertIn(product['form']['en'], text)
            self.assertIn(product['strength']['en'], text)
            for ingredient in product['ingredients']:
                self.assertIn(ingredient['name']['en'], text)
        self.assertIn('10 mg / 1 mL', text)
        self.assertIn('25 mg / 1 unit (amount basis: METOPROLOL TARTRATE)', text)
        urls = {link.proto.url for link in app.get('link_button')}
        self.assertTrue({left['sourceUrl'], right['sourceUrl']}.issubset(urls))

    def test_unique_injection_ingredients_keep_every_quantity_basis_and_full_declaration(self):
        left = deepcopy(products('docetaxel')[0])
        right = products('metoprolol-er')[0]
        original = 'Original source declaration with all basis conditions.\n' * 40
        left['ingredients'][0]['declarations'][0]['sourceText'] = original
        app = compare_app(left, [right])
        self.assertFalse(app.exception)
        text = visible_text(app)
        for amount in ('20 mg / 1 mL (amount basis: DOCETAXEL ANHYDROUS)',
                       '520 mg / 1 mL', '7 mg / 1 mL', '395 mg / 1 mL'):
            self.assertIn(amount, text)
        self.assertIn('CITRIC ACID MONOHYDRATE', text)
        self.assertIn('Amount basis substance: DOCETAXEL ANHYDROUS', text)
        self.assertIn(original, text)
        self.assertNotIn('TACROLIMUS', text)

    def test_cross_market_reviewed_name_keeps_each_original_name_amount_and_source(self):
        us = products('children-tylenol')[0]
        source = 'https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=202106092'
        kr = {'id': '202106092', 'market': 'KR', 'name': {'en': 'KR source tablet', 'ko': '한국 원문 정제'},
              'form': {'en': 'Tablet', 'ko': '정제'}, 'strength': {'en': '500 mg per tablet', 'ko': '1정당 500 mg'},
              'sourceUrl': source, 'ingredients': [
                  {'id': 'kr-active', 'name': {'en': '아세트아미노펜', 'ko': '아세트아미노펜'},
                   'kind': 'active', 'amount': {'en': '500 mg per tablet', 'ko': '1정당 500 mg'}, 'sourceUrl': source}]}
        app = compare_app(kr, [us])
        self.assertFalse(app.exception)
        text = visible_text(app)
        for value in ('아세트아미노펜', 'ACETAMINOPHEN', '500 mg per tablet', '160 mg / 5 mL'):
            self.assertIn(value, text)
        urls = {link.proto.url for link in app.get('link_button')}
        self.assertTrue({source, us['sourceUrl']}.issubset(urls))

    def test_empty_comparison_find_action_opens_search_and_keeps_original_anchor(self):
        product = products('children-tylenol')[0]
        app = compare_app(product)
        self.assertFalse(app.exception)
        actions = [button for button in app.button if button.key.startswith('ml_compare_find_')]
        self.assertEqual(len(actions), 1, 'An empty comparison needs an actionable route to search.')
        actions[0].click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state['ml_mobile_requested_view'], 'search')
        self.assertNotIn('ml_mobile_product', app.session_state)
        self.assertEqual(app.session_state['ml_pharmacy_compare_anchor'], product_key(product))
        self.assertEqual(app.session_state['ml_pharmacy_products'][product_key(product)], product)
