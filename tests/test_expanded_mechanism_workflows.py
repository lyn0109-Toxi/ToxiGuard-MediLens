"""The expanded registry reaches real product names without inferring identity."""
from copy import deepcopy
from pathlib import Path
from unittest import TestCase

from ingredient_briefs import ingredient_brief
from ingredient_mechanisms import SITES, _BY_NAME, ingredient_mechanism, mechanism_catalog, mechanism_count
from medilens_playground import build_playground_html
from test_medilens_playground import Document, execute, product


def ingredient(name, kind='active'):
    return {'kind': kind, 'name': {'ko': name, 'en': name},
            'amount': {'en': 'Original amount and basis', 'ko': '원문 함량·기준'},
            'amountStatus': 'confirmed'}


class ExpandedMechanismWorkflowTests(TestCase):
    def test_every_reviewed_exact_spelling_has_a_short_bilingual_action_and_existing_png(self):
        self.assertGreaterEqual(mechanism_count(), 120)
        self.assertGreaterEqual(len(_BY_NAME), 450)
        root = Path(__file__).parents[1]
        for name, key in _BY_NAME.items():
            for lang in ('ko', 'en'):
                with self.subTest(name=name, lang=lang):
                    row = ingredient(name)
                    before = deepcopy(row)
                    action = ingredient_mechanism(row, lang=lang)
                    self.assertEqual(action['key'], key)
                    self.assertEqual(action['scope'], 'general-ingredient')
                    self.assertEqual(len(action['steps']), 3)
                    path = root / 'assets/mobile/mechanisms' / (action['site'] + '-v1.png')
                    self.assertIn(action['site'], SITES)
                    with path.open('rb') as stream:
                        self.assertEqual(stream.read(8), b'\x89PNG\r\n\x1a\n')
                    brief = ingredient_brief(row, lang=lang)
                    self.assertEqual(brief['scope'], 'general-ingredient')
                    self.assertEqual(row, before)

    def test_real_korean_salt_and_hydrate_names_reach_the_expected_general_action(self):
        cases = {
            '암로디핀베실산염': ('amlodipine', 'heart'),
            '암로디핀캄실산염': ('amlodipine', 'heart'),
            '로수바스타틴칼슘': ('rosuvastatin', 'liver'),
            '시타글립틴인산염수화물': ('sitagliptin', 'cell'),
            '다파글리플로진프로판디올수화물': ('dapagliflozin', 'kidney'),
            '판토프라졸나트륨세스키히드레이트': ('pantoprazole', 'stomach'),
            '에스오메프라졸마그네슘삼수화물': ('esomeprazole', 'stomach'),
            '살부타몰황산염': ('albuterol', 'lung'),
            '아목시실린수화물': ('amoxicillin', 'microbe'),
            '도네페질염산염수화물': ('donepezil', 'brain'),
            '피리독신염산염': ('pyridoxine', 'cell'),
            '덱스트로메토르판브롬화수소산염수화물': ('dextromethorphan', 'brain'),
        }
        for name, expected in cases.items():
            with self.subTest(name=name):
                action = ingredient_mechanism(ingredient(name))
                self.assertEqual((action['key'], action['site']), expected)

    def test_unknown_grades_combination_names_and_excipient_roles_never_receive_a_guessed_action(self):
        names = ('AMLODIPINE BESYLATE USP', 'OMEPRAZOLE UNKNOWN GRADE',
                 'ROSUVASTATIN CALCIUM MONOHYDRATE', 'AMOXICILLIN + CLAVULANIC ACID',
                 'POLYETHYLENE GLYCOL', 'POLYETHYLENE GLYCOL 400', 'GABAPENTIN ENACARBIL')
        for name in names:
            with self.subTest(name=name):
                self.assertEqual(ingredient_mechanism(ingredient(name))['scope'], 'unverified')
        for name in ('AMLODIPINE BESYLATE', 'PYRIDOXINE HYDROCHLORIDE', 'POLYETHYLENE GLYCOL 3350'):
            self.assertEqual(ingredient_mechanism(ingredient(name, 'excipient'))['steps'], [])

    def test_cross_catalog_translated_name_conflicts_are_unverified_in_both_role_and_body_panels(self):
        row = ingredient('AMLODIPINE')
        row['name'] = {'ko': '오메프라졸', 'en': 'AMLODIPINE'}
        self.assertEqual(ingredient_mechanism(row)['scope'], 'unverified')
        self.assertEqual(ingredient_brief(row)['scope'], 'unverified')

    def test_selected_new_ingredients_swap_png_and_full_evidence_while_pause_remains_readable(self):
        source = product(3)
        source['ingredients'] = [ingredient('OMEPRAZOLE'), ingredient('ALBUTEROL SULFATE'), ingredient('AMOXICILLIN TRIHYDRATE')]
        before = deepcopy(source)
        html = build_playground_html(source, 'en')
        payload = Document(html).data
        self.assertEqual([row['asset'] for row in payload['ingredients']],
                         ['stomach-v1.png', 'lung-v1.png', 'microbe-v1.png'])
        first, second, third, paused = execute(html, [{'select': 1}, {'select': 2}, 'motion'])
        for snap, row in zip([first, second, third], payload['ingredients']):
            self.assertIn(row['mechanism']['summary'], snap['detailVisible'])
            self.assertIn('Original amount and basis', snap['detailVisible'])
            self.assertIn(row['mechanism']['sourceUrl'], [link['href'] for link in snap['links']])
        self.assertIn('not actual morphology', third['detailVisible'])
        self.assertFalse(paused['playing'])
        self.assertEqual(third['detailVisible'], paused['detailVisible'])
        self.assertEqual(source, before)

    def test_first_reviewed_active_is_shown_without_reordering_any_original_ingredient(self):
        source = product(3)
        source['ingredients'] = [ingredient('UNKNOWN ACTIVE'), ingredient('AMLODIPINE BESYLATE'), ingredient('MAGNESIUM STEARATE', 'excipient')]
        html = build_playground_html(source, 'en')
        initial, unknown = execute(html, [{'select': 0}])
        self.assertEqual(initial['selected'], [1])
        self.assertEqual(Document(html).data['ingredients'][0]['name'], 'UNKNOWN ACTIVE')
        self.assertEqual(unknown['selected'], [0])
        self.assertIn('Role needs review', unknown['detailVisible'])

    def test_route_specific_sites_use_structured_routes_and_never_guess_from_indications_or_brand_names(self):
        cases = [('IPRATROPIUM BROMIDE', ['NASAL'], 'nose'),
                 ('IPRATROPIUM BROMIDE', ['RESPIRATORY (INHALATION)'], 'lung'),
                 ('NITROGLYCERIN', ['RECTAL'], 'intestine'),
                 ('NITROGLYCERIN', ['SUBLINGUAL'], 'heart')]
        for name, routes, expected in cases:
            with self.subTest(name=name, routes=routes):
                action = ingredient_mechanism(ingredient(name), {'routes': routes}, 'en')
                self.assertEqual(action['site'], expected)
        for routes in ([], ['TOPICAL'], ['NASAL', 'RESPIRATORY (INHALATION)'], ['NASAL', 'UNVERIFIED']):
            self.assertEqual(ingredient_mechanism(ingredient('IPRATROPIUM BROMIDE'), {'routes': routes})['site'], 'cell')
        deceptive = {'name': 'Atrovent nasal', 'form': 'nasal spray', 'indication': 'Treats a runny nose'}
        self.assertEqual(ingredient_mechanism(ingredient('IPRATROPIUM BROMIDE'), deceptive)['site'], 'cell')
        nasal = ingredient_mechanism(ingredient('IPRATROPIUM BROMIDE'), {'routes': ['NASAL']}, 'en')
        self.assertIn('does not relieve nasal congestion', nasal['summary'])

    def test_catalog_consumers_cannot_mutate_the_registry_or_create_extra_substances_from_aliases(self):
        records = mechanism_catalog()
        count = mechanism_count()
        records[0]['steps']['en'][0] = 'altered'
        self.assertNotEqual(records, mechanism_catalog())
        self.assertEqual(count, len(mechanism_catalog()) + 17)
