"""User-action regression: illustrated cards must open real, visible activities."""
from copy import deepcopy
from unittest import TestCase

from streamlit.testing.v1 import AppTest

from test_pharmacy import PRODUCT


def launch(app, feature):
    return next(button for button in app.button if button.key.startswith(f'ml_pharmacy_open_{feature}_')).click().run()


def selected_launch(app, feature):
    return next(button for button in app.button if button.key.startswith(f'ml_pharmacy_open_{feature}_'))


def create_app():
    second = deepcopy(PRODUCT)
    second.update(id='second-product', name={'ko': '두 번째 제품', 'en': 'Second product'})
    second['ingredients'][0]['amount'] = {'ko': '1정당 250 mg', 'en': '250 mg per tablet'}
    return AppTest.from_string(
        'import streamlit as st\nfrom pharmacy_ui import render_pharmacy\n'
        f'products = {dict(first=PRODUCT, second=second)!r}\n'
        'lang = st.selectbox("Test language", ["ko", "en"], key="test_language")\n'
        'chosen = st.selectbox("Test product", ["first", "second"], key="test_product")\n'
        'render_pharmacy(products[chosen], lang)'
    ).run()


class PharmacyLauncherTests(TestCase):
    def test_initial_view_has_five_real_launchers_and_no_hidden_activity_picker(self):
        app = create_app()
        self.assertFalse(app.exception)
        self.assertEqual(len([button for button in app.button if button.key.startswith('ml_pharmacy_open_')]), 5)
        self.assertEqual(len(app.radio), 0)
        self.assertFalse(any('노라의 작은 약국' in expander.label for expander in app.expander))
        self.assertTrue(any('활동 카드를 눌러 시작' in item.value for item in app.caption))
        self.assertFalse(any(item.value == '약 탐험' for item in app.subheader))

    def test_every_launcher_directly_opens_its_visible_content_and_selected_state(self):
        app = create_app()
        expected = {'tour': '약 정보', 'compare': '성분 비교', 'passport': '성분 도감',
                    'food': '음식·좋은 식사', 'questions': '약사 질문'}
        for feature, heading in expected.items():
            with self.subTest(feature=feature):
                launch(app, feature)
                self.assertFalse(app.exception)
                self.assertTrue(any(item.value == heading for item in app.subheader))
                self.assertEqual(selected_launch(app, feature).proto.type, 'primary')
                if feature == 'tour':
                    self.assertTrue(any('어떤 성분이 들어' in item.value for item in app.markdown))
                    self.assertTrue(any('통증' in item.value for item in app.markdown))
                elif feature == 'compare':
                    self.assertTrue(any('비교할 다른 품목' in item.value for item in app.info))
                elif feature == 'passport':
                    self.assertTrue(any('나의 성분 도감' == item.value for item in app.subheader))
                    self.assertEqual(len(app.radio), 3)
                elif feature == 'food':
                    self.assertTrue(any('음식·음료' in item.label for item in app.radio))
                else:
                    self.assertEqual(app.multiselect[0].max_selections, 3)

    def test_tour_step_buttons_reveal_complete_original_statement_and_source(self):
        product = deepcopy(PRODUCT)
        source_text = '환자군·병용요법의 조건을 포함한 원문입니다.\n' * 50
        product['summaries'].append({'kind': 'precaution', 'text': {'ko': source_text, 'en': source_text},
                                     'sourceUrl': product['sourceUrl'] + '#precaution'})
        app = AppTest.from_string(f'from pharmacy_ui import render_pharmacy\nrender_pharmacy({product!r}, "ko")').run()
        launch(app, 'tour')
        self.assertFalse(any(source_text.strip() == item.value for item in app.markdown))
        next(button for button in app.button if button.key.startswith('ml_pharmacy_tour_step_open_cautions_')).click().run()
        self.assertFalse(app.exception)
        self.assertTrue(any(source_text.strip() == item.value for item in app.markdown))
        self.assertTrue(any(link.proto.url == product['sourceUrl'] + '#precaution' for link in app.get('link_button')))
        next(button for button in app.button if button.key.startswith('ml_pharmacy_tour_step_open_food_')).click().run()
        self.assertTrue(any('복용 중 음주하지 마세요.' == item.value for item in app.markdown))

    def test_activity_topic_questions_and_tour_step_survive_language_and_product_switches(self):
        app = create_app()
        launch(app, 'food')
        app.radio[0].set_value('alcohol').run()
        next(button for button in app.button if button.key.startswith('ml_food_ask_')).click().run()
        extra = app.multiselect[0].value[0]
        app.multiselect[0].set_value([extra, 'effects']).run()
        launch(app, 'tour')
        next(button for button in app.button if button.key.startswith('ml_pharmacy_tour_step_open_cautions_')).click().run()
        app.selectbox(key='test_language').select('en').run()
        self.assertFalse(app.exception)
        self.assertTrue(any(item.value == 'Medicine guide' for item in app.subheader))
        self.assertEqual(next(button for button in app.button if button.key.startswith('ml_pharmacy_tour_step_open_cautions_')).proto.type, 'primary')
        app.selectbox(key='test_product').select('second').run()
        self.assertTrue(any('Choose an activity card' in item.value for item in app.caption))
        launch(app, 'compare')
        self.assertTrue(any(item.value == 'Compare' for item in app.subheader))
        self.assertIn('250 mg per tablet', '\n'.join(item.value for item in app.markdown))
        app.selectbox(key='test_product').select('first').run()
        self.assertTrue(any(item.value == 'Medicine guide' for item in app.subheader))
        launch(app, 'food')
        self.assertEqual(app.radio[0].value, 'alcohol')
        launch(app, 'questions')
        self.assertEqual(app.multiselect[0].value, [extra, 'effects'])
        self.assertFalse(app.exception)
