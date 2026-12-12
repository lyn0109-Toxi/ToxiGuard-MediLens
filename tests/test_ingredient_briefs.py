"""Ingredient education stays distinct from product-specific clinical evidence."""
from copy import deepcopy
from unittest import TestCase

from ingredient_briefs import _BRIEFS, ingredient_brief


def ingredient(name='METFORMIN HYDROCHLORIDE', kind='active'):
    return {'name': {'ko': name, 'en': name}, 'kind': kind,
            'amount': {'ko': '500 mg / 1 unit', 'en': '500 mg / 1 unit'},
            'sourceUrl': 'https://dailymed.nlm.nih.gov/record'}


class IngredientBriefTests(TestCase):
    def test_all_reviewed_spellings_have_short_bilingual_sourced_roles(self):
        for names, titles, texts, source in _BRIEFS:
            for name in names:
                for lang, position in (('ko', 0), ('en', 1)):
                    with self.subTest(name=name, lang=lang):
                        result = ingredient_brief(ingredient(name), lang=lang)
                        self.assertEqual(result, {'title': titles[position], 'text': texts[position],
                                                  'scope': 'general-ingredient', 'sourceUrl': source})
                        self.assertLessEqual(len(result['text']), 130 if lang == 'ko' else 200)
                        self.assertTrue(result['sourceUrl'].startswith('https://medlineplus.gov/'))

    def test_case_and_fullwidth_normalization_preserve_known_names(self):
        result = ingredient_brief(ingredient('  ＭＥＴＦＯＲＭＩＮ\tＨＹＤＲＯＣＨＬＯＲＩＤＥ  '), lang='en')
        self.assertEqual(result['scope'], 'general-ingredient')
        self.assertIn('type 2 diabetes', result['text'])
        self.assertEqual(result['sourceUrl'], 'https://medlineplus.gov/druginfo/meds/a696005.html')

    def test_unknown_salts_grades_and_qualifiers_are_not_removed(self):
        for name in ('METFORMIN HYDROCHLORIDE USP', 'METFORMIN HYDROCHLORIDE (USP)',
                     'METOPROLOL TARTRATE', 'ATORVASTATIN CALCIUM MONOHYDRATE',
                     'TACROLIMUS (OTHER GRADE)', 'METFORMIN + EMPAGLIFLOZIN'):
            with self.subTest(name=name):
                result = ingredient_brief(ingredient(name), lang='en')
                self.assertEqual(result['scope'], 'unverified')
                self.assertEqual(result['sourceUrl'], 'https://dailymed.nlm.nih.gov/record')

    def test_excipient_kind_blocks_even_a_known_active_name_and_product_indication(self):
        product = {'indication': {'en': 'Treats a product-specific disease.', 'ko': '제품 전체 용도'},
                   'sourceUrl': 'https://dailymed.nlm.nih.gov/product'}
        for name in ('METFORMIN HYDROCHLORIDE', 'MAGNESIUM STEARATE', 'POLYETHYLENE GLYCOL, UNSPECIFIED'):
            with self.subTest(name=name):
                result = ingredient_brief(ingredient(name, 'excipient'), product, 'en')
                self.assertEqual(result['scope'], 'listed-excipient')
                self.assertIn('not established', result['text'])
                self.assertNotIn('product-specific disease', result['text'])
                self.assertNotIn('Blood sugar', result['title'])

    def test_unknown_and_multiple_actives_do_not_inherit_combination_indication(self):
        product = {'ingredients': [ingredient('UNKNOWN'), ingredient('METFORMIN HYDROCHLORIDE')],
                   'indication': {'en': 'Entire combination product treats X in selected adults.', 'ko': '복합제 전체 용도'},
                   'sourceUrl': 'https://dailymed.nlm.nih.gov/product'}
        unknown = ingredient_brief(product['ingredients'][0], product, 'en')
        known = ingredient_brief(product['ingredients'][1], product, 'en')
        self.assertEqual(unknown['scope'], 'unverified')
        self.assertEqual(known['scope'], 'general-ingredient')
        self.assertNotIn('Entire combination', str(known) + str(unknown))
        self.assertNotIn('selected adults', str(known) + str(unknown))

    def test_missing_role_never_becomes_active_from_the_name(self):
        item = ingredient()
        for role in (None, '', 'unverified', 'unknown'):
            item['kind'] = role
            self.assertEqual(ingredient_brief(item)['scope'], 'unverified')
        for item in (None, {}, {'kind': 'active'}, {'kind': 'active', 'name': 12}):
            self.assertEqual(ingredient_brief(item)['scope'], 'unverified')

    def test_no_input_mutation_and_return_values_are_independent(self):
        item = ingredient()
        product = {'ingredients': [item], 'indication': {'en': 'Product uses'}}
        before = deepcopy((item, product))
        result = ingredient_brief(item, product, 'en')
        result['text'] = 'Modified locally'
        self.assertNotEqual(ingredient_brief(item, product, 'en')['text'], result['text'])
        self.assertEqual((item, product), before)

    def test_unsafe_fallback_links_are_rejected_and_safe_product_source_is_used(self):
        for url in ('javascript:alert(1)', 'data:text/html,test', 'https://user:secret@example.com/',
                    'https://example.com/\nrecord', 'https://[invalid'):
            with self.subTest(url=url):
                item = ingredient('UNKNOWN')
                item['sourceUrl'] = url
                self.assertEqual(ingredient_brief(item)['sourceUrl'], '')
                result = ingredient_brief(item, {'sourceUrl': 'https://dailymed.nlm.nih.gov/product'})
                self.assertEqual(result['sourceUrl'], 'https://dailymed.nlm.nih.gov/product')

    def test_case_study_ingredients_keep_names_amounts_and_basis_unchanged(self):
        for name in ('EMPAGLIFLOZIN', 'LOSARTAN POTASSIUM', 'ATORVASTATIN CALCIUM TRIHYDRATE', 'METOPROLOL SUCCINATE'):
            with self.subTest(name=name):
                item = ingredient(name)
                item['strengthBasis'] = 'ORIGINAL BASIS SUBSTANCE'
                before = deepcopy(item)
                self.assertEqual(ingredient_brief(item, lang='en')['scope'], 'general-ingredient')
                self.assertEqual(item, before)
