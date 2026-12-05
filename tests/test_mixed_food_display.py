"""Visible source wording for sections mentioning both alcohol and food."""
import unittest
from html import escape

from label_safety_ui import safety_html


def sample(text, name='Product', setid='example-set'):
    product = {'name': name, 'ndc': '12345'}
    record = {'setid': setid, 'products': [product], 'version': '1',
              'sections': [{'code': '34071-1', 'title': 'Warnings', 'text': text}]}
    return record, product


def food_card(html):
    return html.split('<article class="safety-card safety-kind-food">', 1)[1].split('</article>', 1)[0]


class MixedFoodDisplayTests(unittest.TestCase):
    def test_bilingual_mixed_section_and_source_visible_before_disclosure(self):
        text = 'Avoid grapefruit. Alcohol may increase dizziness.'
        record, product = sample(text)
        for lang, label in [('ko', '추가 음식 관련 문구 확인'),
                            ('en', 'Review additional food-related wording')]:
            with self.subTest(lang=lang):
                html = safety_html(record, product, lang)
                card = food_card(html)
                visible = card.split('<details>', 1)[0]
                self.assertIn(label, visible)
                self.assertIn(text, visible)
                self.assertIn('lang="en"', visible)
                self.assertIn('https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=example-set', visible)
                self.assertIn('Original label and conditions' if lang == 'en' else '원문·적용 조건 보기', card)
                self.assertEqual(html.count('class="safety-mixed-food"'), 1)

    def test_alcohol_only_keeps_existing_display(self):
        record, product = sample('Alcohol may cause drowsiness.')
        for lang in ('ko', 'en'):
            card = food_card(safety_html(record, product, lang))
            self.assertNotIn('safety-mixed-food', card)
            self.assertNotIn('Alcohol may cause drowsiness.', card.split('<details>', 1)[0])

    def test_negations_and_exceptions_preserved_verbatim(self):
        for text in ('No need to avoid grapefruit. Ask about alcohol.',
                     'Avoid milk unless directed otherwise. Alcohol may be present.'):
            with self.subTest(text=text):
                record, product = sample(text)
                visible = food_card(safety_html(record, product)).split('<details>', 1)[0]
                self.assertIn(text, visible)

    def test_hostile_text_is_escaped_and_source_is_correctly_encoded(self):
        text = 'Avoid milk <script>alert(1)</script>. Alcohol & grapefruit.'
        record, product = sample(text, name='<img src=x onerror=alert(1)>', setid='test"<x>&')
        html = safety_html(record, product)
        visible = food_card(html).split('<details>', 1)[0]
        self.assertIn(escape(text), visible)
        self.assertNotIn('<script>', html)
        self.assertNotIn('<img src=x onerror=alert(1)>', html)
        self.assertIn('setid=test%22%3Cx%3E%26', visible)

    def test_unmatched_product_does_not_expose_the_section(self):
        record, product = sample('Avoid milk. Alcohol may increase dizziness.')
        wrong = {**product, 'ndc': 'different'}
        html = safety_html(record, wrong)
        self.assertIn('Safety source unavailable', html)
        self.assertNotIn('safety-mixed-food', html)
        self.assertNotIn('Avoid milk', html)


if __name__ == '__main__':
    unittest.main()
