"""Compact optional tools retain real evidence-bound actions without the tour."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

import streamlit as st
from streamlit.testing.v1 import AppTest

from pharmacy_ui import _key
from test_pharmacy import PRODUCT


def app_for(product=None, previous=None):
    product = deepcopy(product or PRODUCT)
    key = _key(product)
    source = ('import streamlit as st\nfrom pharmacy_ui import render_pharmacy\n'
              'lang = st.selectbox("Language", ["en", "ko"], key="test_language")\n'
              'full = st.checkbox("Full workspace", key="test_full")\n')
    if previous is not None:
        source += (f'if "seeded" not in st.session_state:\n'
                   f'    st.session_state["ml_pharmacy_feature_{key}"] = {previous!r}\n'
                   '    st.session_state["seeded"] = True\n')
    source += f'render_pharmacy({product!r}, lang, compact=not full)\n'
    return AppTest.from_string(source, default_timeout=15).run()


def launch(app, feature):
    next(button for button in app.button
         if button.key.startswith(f'ml_pharmacy_open_{feature}_')).click().run(timeout=15)


class SimplePharmacyToolsTests(TestCase):
    def healthy(self, app):
        self.assertFalse(app.exception, [element.value for element in app.exception])

    def test_default_compact_view_has_three_native_png_tools_without_duplicate_guide(self):
        app = app_for()
        self.healthy(app)
        actions = [button for button in app.button if button.key.startswith('ml_pharmacy_open_')]
        self.assertEqual([button.label for button in actions], ['Compare', 'Food notes', 'Questions'])
        art = [node.value for node in app.markdown if 'ml-pharmacy-launch-visual' in node.value]
        self.assertEqual(len(art), 3)
        self.assertTrue(all('<img ' in html and 'data:image/png;base64,' in html for html in art))
        self.assertFalse(any('tour' in button.key or 'ml_discover_' in button.key for button in app.button))
        self.assertEqual(len(app.radio), 0)
        passport = next(expander for expander in app.expander if expander.label == 'Ingredient passport')
        self.assertFalse(passport.proto.expanded)
        self.assertFalse(any('My ingredient passport' == item.value for item in app.subheader))
        self.assertTrue(any(button.key.startswith('ml_compact_passport_open_') for button in app.button))

    def test_each_native_tool_opens_its_real_panel_and_keeps_selection_on_language_change(self):
        app = app_for()
        for feature, title in [('compare', 'Compare'), ('food', 'Food notes'), ('questions', 'Questions')]:
            with self.subTest(feature=feature):
                launch(app, feature)
                self.healthy(app)
                self.assertTrue(any(item.value == title for item in app.subheader))
                chosen = next(button for button in app.button if button.key.startswith(f'ml_pharmacy_open_{feature}_'))
                self.assertEqual(chosen.proto.type, 'primary')
                if feature == 'compare':
                    self.assertTrue(any(button.label == 'Find another medicine to compare' for button in app.button))
                elif feature == 'food':
                    self.assertTrue(any(radio.label == 'Choose a food or drink' for radio in app.radio))
                else:
                    self.assertEqual(app.multiselect[0].proto.max_selections, 3)
        app.selectbox(key='test_language').select('ko').run(timeout=15)
        self.healthy(app)
        self.assertTrue(any(item.value == '약사 질문' for item in app.subheader))
        chosen = next(button for button in app.button if button.key.startswith('ml_pharmacy_open_questions_'))
        self.assertEqual(chosen.proto.type, 'primary')

    def test_old_tour_or_passport_selection_does_not_auto_open_duplicate_compact_content(self):
        for previous in ('tour', 'passport'):
            with self.subTest(previous=previous):
                app = app_for(previous=previous)
                self.healthy(app)
                self.assertFalse(any(item.value in ('Medicine guide', 'My ingredient passport') for item in app.subheader))
                self.assertEqual(len(app.radio), 0)
                self.assertEqual(app.session_state[f'ml_pharmacy_feature_{_key(PRODUCT)}'], previous)
                app.checkbox(key='test_full').check().run(timeout=15)
                self.healthy(app)
                self.assertTrue(any(item.value == ('Medicine guide' if previous == 'tour' else 'My ingredient passport')
                                    for item in app.subheader))

    def test_passport_is_only_rendered_after_explicit_open_and_can_close_without_losing_entries(self):
        app = app_for(previous='passport')
        next(button for button in app.button if button.key.startswith('ml_compact_passport_open_')).click().run(timeout=15)
        self.healthy(app)
        self.assertTrue(any(item.value == 'My ingredient passport' for item in app.subheader))
        next(button for button in app.button if button.key.endswith('_add_current')).click().run(timeout=15)
        self.healthy(app)
        saved = deepcopy(app.session_state['ml_learning'])
        self.assertEqual(len(saved['entries']), len(PRODUCT['ingredients']))
        self.assertTrue(all(item.get('amount') is None for item in saved['entries']))
        next(button for button in app.button if button.key.startswith('ml_compact_passport_close_')).click().run(timeout=15)
        self.healthy(app)
        self.assertFalse(any(item.value == 'My ingredient passport' for item in app.subheader))
        self.assertEqual(app.session_state['ml_learning'], saved)

    def test_food_question_handoff_keeps_context_and_exact_product_source_in_download(self):
        app = app_for()
        launch(app, 'food')
        next(radio for radio in app.radio if radio.key.startswith('ml_pharmacy_food_')).set_value('alcohol').run(timeout=15)
        next(button for button in app.button if button.key.startswith('ml_food_ask_')).click().run(timeout=15)
        self.healthy(app)
        self.assertTrue(any(item.value == 'Questions' for item in app.subheader))
        self.assertEqual(len(app.multiselect[0].value), 1)
        self.assertTrue(any('alcohol' in node.value for node in app.markdown if 'ml-pharmacist-card' in node.value))
        original = st.download_button
        with patch('pharmacy_ui.st.download_button', wraps=original) as download:
            app.run(timeout=15)
        payload = download.call_args.args[1]
        self.assertIn(PRODUCT['id'], payload)
        self.assertIn(PRODUCT['sourceUrl'], payload)
        self.assertTrue(all(link.proto.url.startswith('https://') for link in app.get('link_button')))

    def test_untrusted_source_never_becomes_an_active_question_link(self):
        product = deepcopy(PRODUCT)
        product['sourceUrl'] = 'javascript:alert(1)'
        app = app_for(product)
        launch(app, 'questions')
        next(button for button in app.button if button.key.startswith('ml_question_add_effects_')).click().run(timeout=15)
        self.healthy(app)
        self.assertFalse(any(link.proto.url.startswith('javascript:') for link in app.get('link_button')))
        self.assertFalse(any('href="javascript:' in node.value for node in app.markdown))
