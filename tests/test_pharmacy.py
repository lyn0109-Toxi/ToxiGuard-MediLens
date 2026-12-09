from copy import deepcopy
import json
from unittest import TestCase

from streamlit.testing.v1 import AppTest

from pharmacy import (
    QUIZZES, add_learning, amount_text, compare_ingredients, earn_quiz,
    empty_learning, food_guidance, medicine_tour_steps, question_card,
    restore_learning, same_ingredient,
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


class PharmacyUITests(TestCase):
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
        app.button[0].click().run()
        self.assertFalse(app.exception)
        self.assertTrue(any(item.value == "questions" for item in app.radio))
        self.assertEqual(len(app.multiselect[0].value), 1)
        self.assertTrue(any("약사님, 함께 확인해 주세요" in item.value for item in app.markdown))
        app.radio[0].set_value("tour").run()
        self.assertFalse(app.exception)
        next(button for button in app.button if "전체 성분" in button.label).click().run()
        self.assertEqual(len(app.session_state["ml_learning"]["entries"]), 2)
        app.radio[0].set_value("passport").run()
        self.assertFalse(app.exception)
        quiz_answer = next(item for item in app.radio if "0이라는" in item.label)
        quiz_answer.set_value("not-stated").run()
        next(button for button in app.button if "submit_amount-not-zero" in button.key).click().run()
        self.assertFalse(app.exception)
        self.assertIn("amount-not-zero", app.session_state["ml_learning"]["earnedQuizIds"])

    def test_feature_switch_keeps_food_topic_and_question_selection(self):
        app = self.app()
        app.radio[1].set_value("alcohol").run()
        app.button[0].click().run()
        extra = app.multiselect[0].value[0]
        app.multiselect[0].set_value([extra, "effects"]).run()
        app.radio[0].set_value("food").run()
        self.assertEqual(app.radio[1].value, "alcohol")
        app.radio[0].set_value("questions").run()
        self.assertEqual(app.multiselect[0].value, [extra, "effects"])
        self.assertFalse(app.exception)
