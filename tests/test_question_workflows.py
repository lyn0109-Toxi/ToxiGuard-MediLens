"""Questions retain their selected context through real pharmacy UI actions."""
from copy import deepcopy
from html import unescape
from pathlib import Path
import re
from unittest import TestCase
from unittest.mock import patch

import streamlit as st
from streamlit.testing.v1 import AppTest

from composition import parse_spl
from medilens_us import products_from_record
from pharmacy import QUESTION_OPTIONS


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / 'tests' / 'fixtures'


def product_fixture(name):
    return products_from_record(parse_spl((FIXTURES / name).read_bytes()))


class QuestionWorkflowTests(TestCase):
    def app(self, product=None, other=None, language_control=False):
        product = product or product_fixture('fexofenadine.xml')[0]
        prefix = ('from app import render_brand\nlang = render_brand()\n'
                  if language_control else 'lang = "en"\n')
        source = prefix + 'from pharmacy_ui import render_pharmacy, remember_product\n'
        if other:
            source += f'remember_product({other!r})\n'
        source += f'render_pharmacy({product!r}, lang)\n'
        return AppTest.from_string(source).run(timeout=20)

    def launch(self, app, feature):
        next(button for button in app.button if button.key.startswith(f'ml_pharmacy_open_{feature}_')).click().run(timeout=20)
        self.assertFalse(app.exception)

    def add_food_question(self, app, topic):
        self.launch(app, 'food')
        next(radio for radio in app.radio if radio.key.startswith('ml_pharmacy_food_')).set_value(topic).run(timeout=20)
        next(button for button in app.button if button.key.startswith('ml_food_ask_')).click().run(timeout=20)
        self.assertFalse(app.exception)

    def card_questions(self, app):
        cards = [node.value for node in app.markdown if 'class="ml-pharmacist-card"' in node.value]
        self.assertEqual(len(cards), 1)
        return [unescape(re.sub('<[^>]+>', '', value)) for value in re.findall(r'<li>(.*?)</li>', cards[0], flags=re.S)]

    def question_selection(self, app):
        return next(select for select in app.multiselect if select.key.startswith('ml_question_selection_'))

    def test_five_context_additions_keep_the_recent_three_visible_questions(self):
        app = self.app()
        previous = []
        for number, topic in enumerate(('coffee', 'milk', 'grapefruit', 'alcohol', 'meal'), 1):
            with self.subTest(topic=topic):
                self.add_food_question(app, topic)
                current = self.card_questions(app)
                self.assertEqual(len(current), min(number, 3))
                self.assertEqual(len(self.question_selection(app).value), min(number, 3))
                self.assertEqual(current[:-1], previous[-2:])
                previous = current

    def test_readding_a_selected_context_does_not_remove_other_selected_questions(self):
        app = self.app()
        for topic in ('coffee', 'milk', 'grapefruit'):
            self.add_food_question(app, topic)
        previous = self.card_questions(app)
        self.add_food_question(app, 'coffee')
        self.assertEqual(set(self.card_questions(app)), set(previous))
        self.assertEqual(len(self.question_selection(app).value), 3)

    def test_empty_card_exposes_native_quick_questions_and_four_additions_stay_within_limit(self):
        app = self.app()
        self.launch(app, 'questions')
        self.assertFalse(any('class="ml-pharmacist-card"' in node.value for node in app.markdown))
        for identifier, _ in QUESTION_OPTIONS:
            self.assertTrue(any(button.key.startswith(f'ml_question_add_{identifier}_') for button in app.button))
        for identifier, _ in QUESTION_OPTIONS[:4]:
            next(button for button in app.button if button.key.startswith(f'ml_question_add_{identifier}_')).click().run(timeout=20)
            self.assertFalse(app.exception)
        self.assertEqual(len(self.card_questions(app)), 3)
        self.assertEqual(len(self.question_selection(app).value), 3)
        self.assertEqual(self.question_selection(app).proto.max_selections, 3)

    def test_selected_context_survives_language_and_activity_changes_in_download_payload(self):
        product = product_fixture('fexofenadine.xml')[0]
        app = self.app(product, language_control=True)
        self.add_food_question(app, 'alcohol')
        previous = self.card_questions(app)
        app.segmented_control(key='medilens_language').set_value('ko').run(timeout=20)
        self.launch(app, 'food')
        self.launch(app, 'questions')
        self.assertEqual(self.card_questions(app), previous)
        original_download = st.download_button
        with patch('pharmacy_ui.st.download_button', wraps=original_download) as download:
            app.run(timeout=20)
        self.assertFalse(app.exception)
        payload = download.call_args.args[1]
        for text in previous + [product['id'], product['sourceUrl'], product['name']['ko']]:
            self.assertIn(text, payload)
        self.assertEqual(download.call_args.kwargs['file_name'], 'medilens-pharmacist-questions.txt')

    def test_comparison_download_retains_both_exact_products_and_their_sources(self):
        product = product_fixture('metoprolol-er.xml')[0]
        other = product_fixture('fexofenadine.xml')[0]
        app = self.app(product, other)
        self.launch(app, 'compare')
        next(button for button in app.button if button.key.startswith('ml_compare_ask_')).click().run(timeout=20)
        self.assertFalse(app.exception)
        original_download = st.download_button
        with patch('pharmacy_ui.st.download_button', wraps=original_download) as download:
            app.run(timeout=20)
        payload = download.call_args.args[1]
        for record in (product, other):
            for value in (record['name']['en'], record['strength']['en'], record['ndc'], record['sourceUrl']):
                self.assertIn(value, payload)
        self.assertEqual(len(self.card_questions(app)), 1)

    def test_long_food_source_remains_whole_in_collapsed_evidence_with_question_action_available(self):
        product = deepcopy(product_fixture('fexofenadine.xml')[0])
        source_text = ('This alcohol statement applies only to the population and conditions in this source. ' * 12
                       + 'END OF THE ORIGINAL CONDITION.')
        product['summaries'] = [{'kind': 'food', 'text': {'ko': source_text, 'en': source_text},
                                 'sourceUrl': product['sourceUrl']}]
        app = self.app(product)
        self.launch(app, 'food')
        next(radio for radio in app.radio if radio.key.startswith('ml_pharmacy_food_')).set_value('alcohol').run(timeout=20)
        self.assertFalse(app.exception)
        self.assertTrue(any(button.key.startswith('ml_food_ask_') for button in app.button))
        evidence = [block for block in app.expander if any(source_text == node.value for node in block.markdown)]
        self.assertTrue(evidence, 'The complete source statement must remain available inside an expander.')
        self.assertTrue(all(not block.proto.expanded for block in evidence))
        self.assertTrue(any(link.proto.url == product['sourceUrl'] for link in app.get('link_button')))
