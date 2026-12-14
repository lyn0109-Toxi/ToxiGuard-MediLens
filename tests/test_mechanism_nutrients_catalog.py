"""Nutrient education explains normal physiology without inventing treatment."""
import json
from pathlib import Path
import unittest
from urllib.parse import urlsplit


ROWS = json.loads(Path(__file__).resolve().parents[1].joinpath('ingredient_mechanisms_nutrients.json').read_text())
BY_KEY = {row['key']: row for row in ROWS}


class NutrientCatalogTests(unittest.TestCase):
    def test_eight_distinct_nutrients_have_short_bilingual_primary_source_records(self):
        self.assertEqual(len(BY_KEY), 8)
        for row in ROWS:
            with self.subTest(key=row['key']):
                self.assertEqual(urlsplit(row['sourceUrl']).hostname, 'ods.od.nih.gov')
                self.assertEqual(row['checkedAt'], '2026-12-13')
                self.assertIn(row['site'], {'cell', 'bone'})
                self.assertEqual(row['motion'], 'move')
                for lang, length in [('ko', 100), ('en', 180)]:
                    self.assertEqual(len(row['steps'][lang]), 3)
                    self.assertTrue(row['title'][lang] and row['organ'][lang])
                    self.assertLessEqual(len(row['summary'][lang]), length)
                    self.assertIn('normal', row['summary']['en'])
                    self.assertTrue(all(0 < len(s) <= 32 for s in row['steps'][lang]))

    def test_niacinamide_does_not_inherit_nicotinic_acid_cholesterol_drug_action(self):
        niacinamide = BY_KEY['niacinamide']
        self.assertNotIn('nicotinic acid', niacinamide['aliases'])
        self.assertNotIn('niacin', niacinamide['aliases'])
        self.assertNotIn('니코틴산', niacinamide['aliases'])
        self.assertIn('not nicotinic acid', niacinamide['summary']['en'])
        self.assertIn('NAD', niacinamide['summary']['en'])

    def test_d3_explanation_keeps_activation_before_normal_mineralization(self):
        d3 = BY_KEY['cholecalciferol']
        self.assertIn('liver and kidneys', d3['summary']['en'])
        self.assertIn('activation', d3['steps']['en'][0])
        self.assertIn('calcium absorption', d3['summary']['en'])
        self.assertNotIn('ergocalciferol', d3['aliases'])
        self.assertNotIn('calcitriol', d3['aliases'])

    def test_explicit_salts_and_simple_forms_do_not_expand_into_unknown_derivatives(self):
        aliases = [alias.casefold() for row in ROWS for alias in row['aliases']]
        self.assertEqual(len(aliases), len(set(aliases)))
        for alias in ['pyridoxine hydrochloride', 'thiamine nitrate', 'thiamine hydrochloride',
                      'calcium pantothenate', '피리독신염산염', '티아민질산염', '판토텐산칼슘']:
            self.assertIn(alias, aliases)
        for alias in ['pyridoxal phosphate', 'benfotiamine', 'pantethine', 'folinic acid',
                      'ascorbic acid USP', 'cholecalciferol unknown grade']:
            self.assertNotIn(alias.casefold(), aliases)


if __name__ == '__main__':
    unittest.main()
