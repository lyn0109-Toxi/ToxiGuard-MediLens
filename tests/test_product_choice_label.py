import ast
from copy import deepcopy
from decimal import Decimal, InvalidOperation
from pathlib import Path
import unittest

from streamlit.testing.v1 import AppTest


def extract(path, names, scope):
    tree = ast.parse((Path(__file__).resolve().parents[1] / path).read_text())
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
    exec(compile(ast.Module(body=nodes, type_ignores=[]), path, "exec"), scope)


scope = {"Decimal":Decimal, "InvalidOperation":InvalidOperation}
extract("composition.py", {"number", "strength"}, scope)
extract("composition_ui.py", {"_product_choice_label"}, scope)
choice = scope["_product_choice_label"]


def ingredient(name, value, unit="mg", active=True):
    return {"active":active, "name":name, "quantity":{"numerator":{"value":value,"unit":unit},
            "denominator":{"value":"1","unit":"1"}}}


def product(ingredients, ndc="01234-5678"):
    return {"name":"Synthetic product", "form":"TABLET", "ndc":ndc, "ingredients":ingredients}


class ProductChoiceTests(unittest.TestCase):
    def test_mapped_strengths_distinguish_combinations_without_mutation(self):
        first = product([ingredient("Alpha","5"), ingredient("Beta","10")])
        second = product([ingredient("Beta","5"), ingredient("Alpha","10")])
        original = deepcopy([first,second])
        for lang in ("ko","en"):
            self.assertIn("Alpha: 5 mg / 1 unit; Beta: 10 mg / 1 unit", choice(first,lang))
            self.assertIn("Beta: 5 mg / 1 unit; Alpha: 10 mg / 1 unit", choice(second,lang))
            self.assertNotEqual(choice(first,lang), choice(second,lang))
            self.assertIn("NDC 01234-5678", choice(first,lang))
        self.assertEqual([first,second], original)

    def test_missing_name_and_missing_amount_do_not_cross_assign(self):
        sample = product([ingredient("", "5"), ingredient("Beta",None), ingredient("Inactive","999",active=False)], ndc=None)
        for lang in ("ko","en"):
            text = choice(sample,lang)
            self.assertIn(("성분명 미기재" if lang=="ko" else "Ingredient name not reported")+": 5 mg / 1 unit",text)
            self.assertIn("Beta: "+("함량 미확인" if lang=="ko" else "Strength not available"),text)
            self.assertIn("NDC —",text)
            self.assertNotIn("Inactive",text)
        self.assertEqual(sample["ingredients"][1]["quantity"]["numerator"]["value"],None)

    def test_full_long_labels_and_html_strings_remain_plain_selectbox_options(self):
        label = "Very long ingredient name " * 20 + '<img src=x onerror="alert(1)">'
        first = product([ingredient(label,"5"), ingredient("Beta","10")])
        rendered = choice(first,"en")
        self.assertIn(label, rendered)
        self.assertTrue(rendered.endswith("NDC 01234-5678"))
        script = """
import streamlit as st
from test_product_choice_label import choice
products=st.session_state["products"]
st.selectbox("Product", range(len(products)), index=None, format_func=lambda i:choice(products[i],"en"), key="choice")
"""
        app = AppTest.from_string(script, default_timeout=30)
        app.session_state["products"] = [first]
        app.run()
        self.assertFalse(app.exception, [e.message for e in app.exception])
        self.assertEqual(app.selectbox(key="choice").options, [rendered])
        self.assertIsNone(app.selectbox(key="choice").value)


if __name__ == "__main__":
    unittest.main()
