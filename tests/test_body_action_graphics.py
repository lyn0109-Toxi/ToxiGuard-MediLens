"""Ingredient selection shows distinct, source-bound body action explanations."""
from copy import deepcopy
from pathlib import Path
from unittest import TestCase

from ingredient_briefs import _BRIEFS
from ingredient_mechanisms import ingredient_mechanism
from medilens_playground import _image, build_playground_html
from test_medilens_playground import Document, execute, product


def action_product(names):
    result = product(len(names))
    for row, name in zip(result['ingredients'], names):
        row.update(name={'ko': name, 'en': name}, kind='active')
    return result


class BodyActionGraphicsTests(TestCase):
    def test_distinct_ingredients_select_the_correct_body_png_and_three_causal_parts(self):
        value = action_product(['EMPAGLIFLOZIN', 'METFORMIN HYDROCHLORIDE', 'METOPROLOL SUCCINATE'])
        original = deepcopy(value)
        html = build_playground_html(value, 'en')
        doc = Document(html)
        for row, site in zip(doc.data['ingredients'], ['kidney', 'liver', 'heart']):
            self.assertEqual(row['mechanism']['site'], site)
            self.assertEqual(row['asset'], site + '-v1.png')
            self.assertEqual(len(row['mechanism']['steps']), 3)
            self.assertTrue(doc.data['artwork'][row['asset']].startswith('data:image/png;base64,'))
        snapshots = execute(html, [{'selector': True}, {'select': 1}, {'selector': True}, {'select': 2}])
        for snap, row in zip([snapshots[0], snapshots[2], snapshots[4]], doc.data['ingredients']):
            self.assertIn(row['name'], snap['detailVisible'])
            self.assertIn(row['mechanism']['title'], snap['detailVisible'])
            self.assertIn(row['mechanism']['organ'], snap['detailVisible'])
            for step in row['mechanism']['steps']:
                self.assertIn(step, snap['detailVisible'])
            self.assertFalse(snap['selectorOpen'])
            self.assertTrue(any(link['href'] == row['mechanism']['sourceUrl'] for link in snap['links']))
        self.assertEqual(value, original)

    def test_all_reviewed_actives_have_a_real_png_and_sources_remain_in_optional_evidence(self):
        for names, *_ in _BRIEFS:
            with self.subTest(name=names[0]):
                source = action_product([names[0]])
                info = ingredient_mechanism(source['ingredients'][0], source, 'en')
                html = build_playground_html(source, 'en')
                doc = Document(html)
                row = doc.data['ingredients'][0]
                self.assertEqual(row['mechanism']['scope'], 'general-ingredient')
                initial, opened = execute(html, [{'disclosure': 0}])
                self.assertIn(info['title'], initial['detailVisible'])
                self.assertNotIn('The full original statement, with its conditions.', initial['detailVisible'])
                self.assertIn('The full original statement, with its conditions.', initial['detail'])
                self.assertIn(info['sourceUrl'], [link['href'] for link in opened['links']])
                self.assertIn('25 mg / 1 unit (amount basis: METOPROLOL TARTRATE)', initial['detailVisible'])

    def test_excipient_unknown_and_unlisted_salt_never_inherit_a_bodily_therapy_animation(self):
        source = action_product(['METFORMIN HYDROCHLORIDE', 'METFORMIN CITRATE', 'UNKNOWN'])
        source['ingredients'][0]['kind'] = 'excipient'
        source['indication'] = {'en': 'Product-wide cure must never be assigned to a part'}
        doc = Document(build_playground_html(source, 'en'))
        self.assertTrue(all(row['mechanism'] is None for row in doc.data['ingredients']))
        self.assertNotIn('Product-wide cure', str(doc.data))
        self.assertFalse(any(name.endswith(('-kidney.png', 'kidney-v1.png')) for name in doc.data['artwork']))

    def test_pausing_shared_motion_and_device_reduction_keep_each_step_readable(self):
        source = action_product(['EMPAGLIFLOZIN'])
        html = build_playground_html(source, 'en')
        initial, paused, resumed, reduced = execute(html, ['motion', 'motion', {'reduce': True}])
        self.assertTrue(initial['playing'])
        self.assertFalse(paused['playing'])
        self.assertTrue(resumed['playing'])
        self.assertFalse(reduced['playing'])
        self.assertEqual(initial['detailVisible'], paused['detailVisible'])
        self.assertEqual(initial['detailVisible'], reduced['detailVisible'])
        self.assertFalse(execute(build_playground_html(source, 'en', False))[0]['playing'])
        css = Path(__file__).parents[1].joinpath('medilens_mechanism.css').read_text()
        self.assertIn('@media(prefers-reduced-motion:reduce)', css)
        self.assertNotIn('__MECHANISM_CSS__', html)

    def test_conflicting_translated_names_do_not_select_an_arbitrary_role_or_body_action(self):
        source = action_product(['METFORMIN HYDROCHLORIDE'])
        source['ingredients'][0]['name'] = {'ko': '메트포르민염산염', 'en': 'ATORVASTATIN CALCIUM'}
        html = build_playground_html(source, 'en')
        row = Document(html).data['ingredients'][0]
        self.assertIsNone(row['mechanism'])
        self.assertEqual(row['brief']['scope'], 'unverified')
        visible = execute(html)[0]['detailVisible']
        self.assertNotIn('Blood sugar control', visible)
        self.assertNotIn('Cholesterol control', visible)
        self.assertIn(row['brief']['text'], visible)

    def test_artwork_loader_does_not_accept_remote_or_traversal_paths(self):
        for name in ('../../kidney-v1.png', 'https://example.com/kidney-v1.png', 'kidney-v2.png'):
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    _image(name)
