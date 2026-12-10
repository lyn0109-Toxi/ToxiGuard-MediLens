"""Regression coverage from the synthetic diabetes/cardiovascular app walkthrough."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

from streamlit.testing.v1 import AppTest
from test_pharmacy import PRODUCT


def food_app(profile):
    product = deepcopy(PRODUCT)
    product['summaries'] = [{'kind': 'food', 'text': {'en': 'Pediatric population: keep all original conditions with meals.',
                                                    'ko': '소아 대상 원문 조건과 식사 문구를 함께 보존합니다.'},
                             'sourceUrl': product['sourceUrl']}]
    return AppTest.from_string(
        'import streamlit as st\nfrom pharmacy_ui import _food\n'
        f'st.session_state["ml_wallet"] = {{"profile": {profile!r}}}\n'
        f'_food({product!r}, "en")', default_timeout=10).run()


class PatientContextWorkflowTests(TestCase):
    def test_health_or_allergy_settings_withhold_general_ideas_but_preserve_label_and_question_action(self):
        for profile in ({'careNeeds': ['blood-sugar'], 'foodAllergies': []},
                        {'careNeeds': [], 'foodAllergies': ['soy']}):
            with self.subTest(profile=profile):
                app = food_app(profile)
                self.assertFalse(app.exception)
                self.assertTrue(any('withheld' in item.value for item in app.info))
                self.assertFalse(any('General meal ideas' in item.value for item in app.markdown))
                self.assertTrue(any('Pediatric population: keep all original conditions with meals.' == item.value for item in app.markdown))
                self.assertTrue(any('not a personalized instruction' in item.value for item in app.caption))
                self.assertTrue(any('Add to pharmacist questions' == item.label for item in app.button))

    def test_without_diet_constraints_general_ideas_remain_available(self):
        app = food_app({'careNeeds': [], 'foodAllergies': []})
        self.assertFalse(app.exception)
        self.assertTrue(any('General meal ideas' in item.value for item in app.markdown))

    def test_search_from_an_open_product_finishes_in_the_stable_search_layout(self):
        product = deepcopy(PRODUCT)
        product.update(market='US', ndc='12345-678', form={'en': 'Tablet', 'ko': '정제'})
        source = ('import streamlit as st\nfrom medilens_mobile_ui import render_mobile\n'
                  'st.session_state["ml_storage_session_only"] = True\n'
                  'if "case_initialized" not in st.session_state:\n'
                  f'    st.session_state["ml_mobile_product"] = {product!r}\n'
                  '    st.session_state["ml_mobile_market"] = "US"\n'
                  '    st.session_state["case_initialized"] = True\n'
                  'render_mobile("en")')
        result = {'products': [], 'page': 1, 'hasMore': False, 'metadata': {}}
        with patch('medilens_mobile_ui.find_us_products', return_value=result):
            app = AppTest.from_string(source, default_timeout=10).run()
            self.assertFalse(app.exception)
            app.text_input(key='ml_mobile_query').set_value('losartan')
            next(button for button in app.button if button.label == 'Find U.S. medicine').click().run()
            self.assertFalse(app.exception)
            self.assertNotIn('ml_mobile_product', app.session_state)
            self.assertFalse(any('Find another medicine' in expander.label for expander in app.expander))
            self.assertEqual(app.text_input(key='ml_mobile_query').value, 'losartan')
