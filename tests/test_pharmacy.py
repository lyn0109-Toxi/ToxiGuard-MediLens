from copy import deepcopy
import json
from unittest import TestCase
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory

from streamlit.testing.v1 import AppTest

from pharmacy import (
    QUIZZES, add_learning, amount_text, compare_ingredients, earn_quiz,
    empty_learning, food_guidance, medicine_tour_steps, question_card,
    restore_learning, same_ingredient, match_ingredient_identity,
    has_explicit_non_oral_form,
)


def ingredient(en="Acetaminophen", ko="아세트아미노펜", kind="active", amount=None):
    return {"name": {"en": en, "ko": ko}, "kind": kind, "amount": amount}


PRODUCT = {
    "id": "202106092", "market": "KR", "name": {"ko": "예시정", "en": "Example tablet"},
    "form": {"ko": "정제", "en": "Tablet"}, "strength": {"ko": "1정당 500 mg", "en": "500 mg per tablet"},
    "sourceUrl": "https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=202106092",
    "ingredients": [ingredient(amount={"ko": "1정당 500 mg", "en": "500 mg per tablet"}),
                    ingredient("Lactose hydrate", "유당수화물", "excipient")],
    "summaries": [{"kind": "food", "text": {"ko": "복용 중 음주하지 마세요.", "en": "Avoid alcohol during use."}}],
}


class PharmacyTests(TestCase):
    def test_food_guidance_requires_explicit_food_summary_and_source(self):
        product = deepcopy(PRODUCT)
        product["ingredients"].append(ingredient("Ethanol", "에탄올", "excipient"))
        product["summaries"].append({"kind": "precaution", "text": {"ko": "우유 주의", "en": "Check milk"}})
        self.assertEqual(food_guidance(product, "milk")["status"], "unverified")
        self.assertEqual(food_guidance(product, "alcohol")["status"], "label")
        self.assertEqual(food_guidance(product, "alcohol")["statements"][0]["sourceUrl"], PRODUCT["sourceUrl"])
        product["sourceUrl"] = ""
        self.assertEqual(food_guidance(product, "alcohol")["status"], "unverified")

    def test_food_does_not_translate_or_invent_missing_language(self):
        product = deepcopy(PRODUCT)
        product["summaries"] = [{"kind": "food", "text": {"ko": "", "en": "Take with food."}, "sourceUrl": PRODUCT["sourceUrl"]}]
        self.assertEqual(food_guidance(product, "meal", "ko")["statements"][0]["text"], "Take with food.")
        self.assertEqual(food_guidance(product, "milk")["statements"], [])

    def test_comparison_preserves_salts_hydrates_roles_and_quantities(self):
        self.assertFalse(same_ingredient(ingredient("Tacrolimus", ""), ingredient("Tacrolimus hydrate", "")))
        self.assertFalse(same_ingredient(ingredient("Metformin", ""), ingredient("Metformin hydrochloride", "")))
        self.assertFalse(same_ingredient(ingredient(), ingredient(kind="excipient")))
        right = deepcopy(PRODUCT)
        right["ingredients"][0]["amount"] = {"ko": "1정당 300 mg", "en": "300 mg per tablet"}
        result = compare_ingredients(PRODUCT, right)
        self.assertEqual(result["activeCount"], 1)
        self.assertEqual(result["excipientCount"], 1)
        self.assertEqual(amount_text(result["shared"][0]["left"]), "1정당 500 mg")
        self.assertEqual(amount_text(result["shared"][0]["right"]), "1정당 300 mg")
        self.assertEqual(PRODUCT["ingredients"][0]["amount"]["ko"], "1정당 500 mg")

    def test_passport_contains_only_names_roles_and_known_stickers(self):
        progress = add_learning(empty_learning(), PRODUCT["ingredients"][0])
        self.assertEqual(progress["entries"][0]["amount"], None)
        self.assertEqual(len(add_learning(progress, PRODUCT["ingredients"][0])["entries"]), 1)
        self.assertEqual(earn_quiz(progress, "amount-not-zero", "zero")["earnedQuizIds"], [])
        self.assertEqual(earn_quiz(progress, "unknown", "yes")["earnedQuizIds"], [])
        quiz = QUIZZES[0]
        earned = earn_quiz(progress, quiz["id"], quiz["correctId"])
        self.assertEqual(earn_quiz(earned, quiz["id"], quiz["correctId"])["earnedQuizIds"], [quiz["id"]])
        restored = restore_learning(json.dumps({"version": 1, "entries": [{"kind": "active", "name": {"ko": "<script>", "en": "X"}, "amount": {"ko": "5 mg"}}, None], "earnedQuizIds": ["unknown", "amount-not-zero", "amount-not-zero", {}]}))
        self.assertEqual(len(restored["entries"]), 1)
        self.assertIsNone(restored["entries"][0]["amount"])
        self.assertEqual(restored["earnedQuizIds"], ["amount-not-zero"])
        self.assertEqual(restore_learning('{"version":1}'), empty_learning())

    def test_question_card_is_limited_to_three_distinct_questions(self):
        card = question_card(PRODUCT, ["A", "A", "B", "C", "D"])
        self.assertEqual(card["questions"], ["A", "B", "C"])
        self.assertEqual(card["id"], PRODUCT["id"])
        self.assertEqual(card["activeNames"], "아세트아미노펜")

    def test_tour_unknown_roles_and_missing_summaries_stay_unverified(self):
        product = {**PRODUCT, "ingredients": [ingredient("Unknown", "미확인성분")], "summaries": []}
        result = medicine_tour_steps(product)
        self.assertEqual([step["needsVerification"] for step in result], [True, True, True])
        self.assertEqual(result[0]["sources"], [PRODUCT["sourceUrl"]])

    def test_reviewed_micronized_relationship_keeps_original_records_and_prefers_exact_match(self):
        plain = ingredient("Acetaminophen", "아세트아미노펜", amount={"ko": "1정당 500 mg", "en": "500 mg per tablet"})
        micronized = ingredient("아세트아미노펜(미분화)", "아세트아미노펜(미분화)", amount={"ko": "100 mL당 3.2 g", "en": "3.2 g per 100 mL"})
        self.assertFalse(same_ingredient(plain, micronized))
        result = compare_ingredients({"ingredients": [plain]}, {"ingredients": [micronized]})
        self.assertEqual(result['reviewedCount'], 1)
        self.assertEqual(result['shared'][0]['match']['relationship']['id'], 'mfds-acetaminophen-micronized')
        self.assertIs(result['shared'][0]['left'], plain)
        self.assertIs(result['shared'][0]['right'], micronized)
        exact = compare_ingredients({"ingredients": [plain]}, {"ingredients": [micronized, plain]})
        self.assertEqual(exact['exactCount'], 1)
        self.assertIs(exact['shared'][0]['right'], plain)
        self.assertEqual(amount_text(result['shared'][0]['right'], 'en'), '3.2 g per 100 mL')

    def test_only_explicitly_reviewed_english_korean_names_connect_across_markets(self):
        us = ingredient('ACETAMINOPHEN', 'ACETAMINOPHEN')
        kr = ingredient('아세트아미노펜', '아세트아미노펜')
        self.assertEqual(match_ingredient_identity(us, kr)['kind'], 'reviewed')
        for other in [ingredient('Paracetamol', ''), ingredient('Acetaminophen hydrate', ''),
                      ingredient('아세트아미노펜(미분화분말)', '아세트아미노펜(미분화분말)'),
                      ingredient('Acetaminophen', '아세트아미노펜', kind='excipient')]:
            self.assertIsNone(match_ingredient_identity(us, other))
        self.assertIsNone(match_ingredient_identity(ingredient('Tacrolimus', ''), ingredient('Tacrolimus hydrate', '')))

    def test_nonoral_requires_explicit_form_or_recorded_route_not_strength_or_product_name(self):
        for form in [{'ko': '점안액', 'en': 'Eye drops'}, {'ko': '외용 연고제', 'en': 'Topical ointment'},
                     {'ko': '주사제', 'en': 'Injection'}]:
            self.assertTrue(has_explicit_non_oral_form({'form': form}))
        self.assertTrue(has_explicit_non_oral_form({'form': {'ko': '', 'en': 'Solution'}, 'routes': ['INTRAVENOUS']}))
        self.assertFalse(has_explicit_non_oral_form({'name': {'en': 'Injection example'}, 'form': {'ko': '제형 미확인', 'en': 'Form unverified'}, 'strength': {'en': '3 mg per mL'}}))

    def test_unknown_active_tour_uses_the_full_product_indication_without_clipping(self):
        text = '환자군·병용요법은 원문의 조건에서 확인합니다.\n' * 25
        product = {**PRODUCT, 'ingredients': [ingredient('Unknown', '미확인성분')],
                   'indication': {'ko': text, 'en': ''}, 'indicationSourceUrl': PRODUCT['sourceUrl'] + '#scroll_03'}
        step = medicine_tour_steps(product, 'en')[0]
        self.assertFalse(step['needsVerification'])
        self.assertTrue(step['body'][0].endswith(text.strip()))
        self.assertEqual(step['sources'], [product['indicationSourceUrl']])
        self.assertNotIn('…', step['body'][0])
        self.assertTrue(step['body'][0].startswith('From the approved uses of this product\n'))

    def test_us_tour_describes_label_uses_without_claiming_approval(self):
        product = deepcopy(PRODUCT)
        text = 'The label states these uses for its specified population.\n' * 20
        product.update(market='US', indication={'ko': text, 'en': text},
                       indicationSourceUrl='https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=fixture')
        product['ingredients'] = [ingredient('Unknown source ingredient', '원문 성분')]
        for lang, heading in (('en', 'Uses stated in this product label'), ('ko', '레이블에 기재된 용도')):
            step = medicine_tour_steps(product, lang)[0]
            self.assertEqual(step['body'][0], heading + '\n' + text.strip())
            self.assertEqual(step['sources'], [product['indicationSourceUrl']])
            self.assertNotIn('approved', step['body'][0])
            self.assertNotIn('허가', step['body'][0])


class PharmacyUITests(TestCase):
    def launch(self, app, feature):
        return next(button for button in app.button if button.key.startswith(f'ml_pharmacy_open_{feature}_')).click().run()

    def app(self):
        return AppTest.from_string(
            "import streamlit as st\n"
            "from pharmacy_ui import render_pharmacy\n"
            f"product = {PRODUCT!r}\n"
            "render_pharmacy(product, 'ko')\n"
        ).run()

    def test_food_to_question_and_tour_to_passport(self):
        app = self.app()
        self.assertFalse(app.exception)
        self.launch(app, 'food')
        next(button for button in app.button if button.key.startswith('ml_food_ask_')).click().run()
        self.assertFalse(app.exception)
        self.assertTrue(any(item.value == "약사 질문" for item in app.subheader))
        self.assertEqual(len(app.multiselect[0].value), 1)
        self.assertTrue(any("약사님, 함께 확인해 주세요" in item.value for item in app.markdown))
        self.launch(app, 'tour')
        self.assertFalse(app.exception)
        next(button for button in app.button if "전체 성분" in button.label).click().run()
        self.assertEqual(len(app.session_state["ml_learning"]["entries"]), 2)
        self.launch(app, 'passport')
        self.assertFalse(app.exception)
        quiz_answer = next(item for item in app.radio if "0이라는" in item.label)
        quiz_answer.set_value("not-stated").run()
        next(button for button in app.button if "submit_amount-not-zero" in button.key).click().run()
        self.assertFalse(app.exception)
        self.assertIn("amount-not-zero", app.session_state["ml_learning"]["earnedQuizIds"])

    def test_feature_switch_keeps_food_topic_and_question_selection(self):
        app = self.app()
        self.launch(app, 'food')
        app.radio[0].set_value("alcohol").run()
        next(button for button in app.button if button.key.startswith('ml_food_ask_')).click().run()
        extra = app.multiselect[0].value[0]
        app.multiselect[0].set_value([extra, "effects"]).run()
        self.launch(app, 'food')
        self.assertEqual(app.radio[0].value, "alcohol")
        self.launch(app, 'questions')
        self.assertEqual(app.multiselect[0].value, [extra, "effects"])
        self.assertFalse(app.exception)

    def test_us_and_kr_comparison_shows_separate_names_forms_amounts_and_sources(self):
        kr = deepcopy(PRODUCT)
        kr['ingredients'][0]['name'] = {'ko': '아세트아미노펜', 'en': '아세트아미노펜'}
        us = deepcopy(PRODUCT)
        us.update(id='us-spl-fixture', market='US', name={'ko': 'US source tablet', 'en': 'US source tablet'},
                  form={'ko': 'CAPLET', 'en': 'CAPLET'}, sourceUrl='https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=fixture')
        us['ingredients'][0] = ingredient('ACETAMINOPHEN', 'ACETAMINOPHEN', amount={'ko': '325 mg per caplet', 'en': '325 mg per caplet'})
        app = AppTest.from_string(
            'from pharmacy_ui import remember_product, render_pharmacy\n'
            f'remember_product({us!r})\nrender_pharmacy({kr!r}, "en")'
        ).run()
        self.launch(app, 'compare')
        self.assertFalse(app.exception)
        texts = '\n'.join(item.value for item in app.markdown)
        self.assertIn('325 mg per caplet', texts)
        self.assertIn('500 mg per tablet', texts)
        self.assertIn('ACETAMINOPHEN', texts)
        self.assertTrue(any('US · CAPLET' in item.value for item in app.caption))
        urls = [item.proto.url for item in app.get('link_button')]
        self.assertIn(us['sourceUrl'], urls)
        self.assertIn(PRODUCT['sourceUrl'], urls)
        self.assertTrue(any('Reviewed ingredient connection' in item.value for item in app.info))

    def test_nonoral_food_view_retains_label_food_notes_but_hides_general_meal_ideas(self):
        item = deepcopy(PRODUCT)
        item['form'] = {'ko': '주사제', 'en': 'Injection'}
        original = 'This source explicitly records a grapefruit precaution for its stated patient group.'
        item['summaries'] = [{'kind': 'food', 'text': {'ko': original, 'en': original}, 'sourceUrl': item['sourceUrl']}]
        app = AppTest.from_string(f'from pharmacy_ui import render_pharmacy\nrender_pharmacy({item!r}, "en")').run()
        self.launch(app, 'food')
        self.assertFalse(app.exception)
        self.assertTrue(any('injection' in note.value for note in app.info))
        self.assertTrue(any(original in note.value for note in app.markdown))
        self.assertFalse(any('General meal ideas' in note.value for note in app.markdown))
        self.assertFalse(any(link.proto.url == 'https://medlineplus.gov/nutrition.html' for link in app.get('link_button')))

    def test_png_activity_cards_use_only_local_assets_and_escape_labels(self):
        from pharmacy_ui import activity_cards_html
        with TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ('medicine-guide-v4.png', 'medicine-compare-v4.png', 'passport-book-v3.png'):
                (root / name).write_bytes(b'fixture-for-html-only')
            with patch('pharmacy_ui.ART', root):
                html = activity_cards_html('en')
                self.assertEqual(html.count('data-activity='), 3)
                self.assertEqual(html.count('data:image/png;base64,'), 3)
                self.assertIn('ml-pharmacy-cards', html)
                self.assertNotIn('https://', html)
