"""Illustrated actions require explicit active roles and exact reviewed names."""
from copy import deepcopy
from unittest import TestCase
from urllib.parse import urlsplit

from ingredient_briefs import _BRIEFS
from ingredient_mechanisms import SITES, MOTIONS, _MECHANISMS, ingredient_mechanism


def item(name='METFORMIN HYDROCHLORIDE', kind='active'):
    return {'name': {'ko': name, 'en': name}, 'kind': kind,
            'amount': '500 mg / 1 unit', 'strengthBasis': 'ORIGINAL BASIS',
            'sourceUrl': 'https://dailymed.nlm.nih.gov/record'}


class IngredientMechanismTests(TestCase):
    def test_all_seventeen_reviewed_ingredients_and_explicit_spellings_have_three_sourced_steps(self):
        self.assertEqual(len(_MECHANISMS), 17)
        for names, *_ in _BRIEFS:
            for name in names:
                for lang in ('ko', 'en'):
                    with self.subTest(name=name, lang=lang):
                        result = ingredient_mechanism(item(name), lang=lang)
                        self.assertEqual(result['key'], names[0])
                        self.assertEqual(result['scope'], 'general-ingredient')
                        self.assertIn(result['site'], SITES)
                        self.assertIn(result['motion'], MOTIONS)
                        self.assertEqual(len(result['steps']), 3)
                        self.assertTrue(all(isinstance(step, str) and step for step in result['steps']))
                        self.assertTrue(result['title'] and result['organ'] and result['summary'])
                        self.assertLessEqual(len(result['summary']), 130 if lang == 'ko' else 200)
                        self.assertIn(urlsplit(result['sourceUrl']).hostname,
                                      {'medlineplus.gov', 'www.cancer.gov', 'dailymed.nlm.nih.gov'})
                        self.assertLessEqual(max(map(len, result['steps'])), 32)

    def test_case_fullwidth_and_whitespace_normalize_but_no_unlisted_salt_or_grade_is_removed(self):
        self.assertEqual(ingredient_mechanism(item(' ＭＥＴＦＯＲＭＩＮ\tＨＹＤＲＯＣＨＬＯＲＩＤＥ '))['key'], 'metformin')
        for name in ('METFORMIN HYDROCHLORIDE USP', 'METOPROLOL TARTRATE',
                     'ATORVASTATIN CALCIUM MONOHYDRATE', 'METFORMIN + EMPAGLIFLOZIN',
                     'TACROLIMUS (OTHER GRADE)', '</script><img onerror=alert(1)>'):
            with self.subTest(name=name):
                result = ingredient_mechanism(item(name), lang='en')
                self.assertEqual(result['scope'], 'unverified')
                self.assertEqual(result['steps'], [])
                self.assertEqual(result['site'], 'none')
                self.assertEqual(result['motion'], 'none')

    def test_inactive_and_missing_roles_never_inherit_a_bodily_mechanism_from_name_or_product(self):
        product = {'indication': {'en': 'Entire product treats disease X.'},
                   'sourceUrl': 'https://dailymed.nlm.nih.gov/product'}
        for role in ('excipient', 'unknown', None, '', 'unverified'):
            result = ingredient_mechanism(item(kind=role), product, 'en')
            self.assertEqual(result['steps'], [])
            self.assertEqual(result['site'], 'none')
            self.assertEqual(result['motion'], 'none')
            self.assertEqual(result['scope'], 'listed-excipient' if role == 'excipient' else 'unverified')
            self.assertNotIn('disease X', str(result))
            self.assertNotIn('Liver glucose', str(result))

    def test_conflicting_recognized_translated_names_do_not_choose_a_mechanism_by_order(self):
        for names in ({'ko': '메트포르민', 'en': 'ATORVASTATIN'},
                      {'en': 'ATORVASTATIN', 'ko': '메트포르민'}):
            ingredient = item()
            ingredient['name'] = names
            result = ingredient_mechanism(ingredient)
            self.assertEqual(result['scope'], 'unverified')
            self.assertEqual(result['steps'], [])
            self.assertEqual(result['site'], 'none')

    def test_malformed_input_and_unsafe_fallback_links_are_handled(self):
        for value in (None, [], '', 12, {}, {'kind': 'active'}, {'kind': 'active', 'name': 12},
                      {'kind': 'active', 'name': {'en': ['metformin']}}):
            self.assertEqual(ingredient_mechanism(value, product=12)['scope'], 'unverified')
        for source in ('javascript:alert(1)', 'data:text/html,test', 'https://user:secret@example.com/',
                       'https://example.com/\nrecord', 'https://example.com:70000/record',
                       'https://example.com:not-a-port/record'):
            ingredient = item('UNKNOWN')
            ingredient['sourceUrl'] = source
            self.assertEqual(ingredient_mechanism(ingredient)['sourceUrl'], '')
            self.assertEqual(ingredient_mechanism(ingredient, {'sourceUrl': 'https://dailymed.nlm.nih.gov/product'})['sourceUrl'],
                             'https://dailymed.nlm.nih.gov/product')

    def test_original_inputs_and_nested_result_lists_remain_independent(self):
        ingredient = item()
        product = {'ingredients': [ingredient], 'indication': {'en': 'Product uses'}}
        before = deepcopy((ingredient, product))
        first = ingredient_mechanism(ingredient, product, 'en')
        first['steps'][0] = 'changed'
        first['summary'] = 'changed'
        second = ingredient_mechanism(ingredient, product, 'en')
        self.assertNotEqual(first, second)
        self.assertEqual((ingredient, product), before)

    def test_different_glucose_paths_and_different_liver_targets_do_not_collapse_into_a_category(self):
        metformin = ingredient_mechanism(item('METFORMIN'), lang='en')
        insulin = ingredient_mechanism(item('INSULIN LISPRO'), lang='en')
        empagliflozin = ingredient_mechanism(item('EMPAGLIFLOZIN'), lang='en')
        atorvastatin = ingredient_mechanism(item('ATORVASTATIN'), lang='en')
        self.assertEqual([r['site'] for r in (metformin, insulin, empagliflozin)], ['liver', 'cell', 'kidney'])
        self.assertIn('urine', empagliflozin['summary'])
        self.assertIn('reabsorption', empagliflozin['summary'])
        self.assertIn('tissues', insulin['summary'])
        self.assertIn('cholesterol', atorvastatin['summary'])
        self.assertNotIn('cholesterol', metformin['summary'])
        self.assertNotEqual(metformin['steps'], atorvastatin['steps'])

    def test_mechanism_limits_remain_visible_for_pain_reliever_aspirin_cough_and_cytotoxic_drug(self):
        acetaminophen = ingredient_mechanism(item('ACETAMINOPHEN'), lang='en')
        aspirin = ingredient_mechanism(item('ASPIRIN'), lang='en')
        cough = ingredient_mechanism(item('DEXTROMETHORPHAN'), lang='en')
        docetaxel = ingredient_mechanism(item('DOCETAXEL'), lang='en')
        ibuprofen = ingredient_mechanism(item('IBUPROFEN'), lang='en')
        self.assertIn('not fully understood', acetaminophen['summary'])
        self.assertIn('product and dose', aspirin['summary'])
        self.assertIn('does not treat the cause', cough['summary'])
        self.assertIn('Normal cells can also be affected', docetaxel['summary'])
        self.assertEqual(aspirin['site'], 'cell')
        self.assertIn('Platelets', aspirin['organ'])
        self.assertEqual(ibuprofen['site'], 'cell')
        self.assertNotIn('brain', ibuprofen['organ'].lower())
