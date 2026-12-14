"""Expanded exact-name education distinguishes clinically different pathways."""
import json
from pathlib import Path
import unittest
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parents[1]
ROWS = json.loads((ROOT / 'ingredient_mechanisms_cardiometabolic.json').read_text())
BY_KEY = {row['key']: row for row in ROWS}


class CardiometabolicCatalogTests(unittest.TestCase):
    def test_records_have_bilingual_short_action_and_primary_source(self):
        self.assertGreaterEqual(len(ROWS), 35)
        self.assertEqual(len(ROWS), len(BY_KEY))
        allowed_sites = {'heart', 'kidney', 'liver', 'intestine', 'cell', 'thyroid'}
        allowed_motions = {'quiet', 'reduce', 'block', 'excrete', 'pulse', 'move', 'release', 'relax'}
        for row in ROWS:
            with self.subTest(key=row['key']):
                self.assertIn(row['site'], allowed_sites)
                self.assertIn(row['motion'], allowed_motions)
                self.assertEqual(row['checkedAt'], '2026-12-13')
                self.assertIn(urlsplit(row['sourceUrl']).hostname,
                              {'medlineplus.gov', 'dailymed.nlm.nih.gov', 'www.medsafe.govt.nz', 'www.accessdata.fda.gov'})
                for lang, length in [('ko', 100), ('en', 180)]:
                    self.assertTrue(row['title'][lang] and row['organ'][lang])
                    self.assertLessEqual(len(row['summary'][lang]), length)
                    self.assertEqual(len(row['steps'][lang]), 3)
                    self.assertTrue(all(0 < len(step) <= 32 for step in row['steps'][lang]))

    def test_closed_aliases_cover_actual_roster_salts_without_wildcards_or_brand_names(self):
        aliases = {}
        for row in ROWS:
            for alias in row['aliases']:
                normalized = alias.casefold().strip()
                self.assertNotIn(normalized, aliases)
                self.assertNotIn('*', alias)
                aliases[normalized] = row['key']
        for alias, key in {
            '암로디핀베실산염': 'amlodipine', '암로디핀캄실산염': 'amlodipine',
            '로수바스타틴칼슘': 'rosuvastatin', '올메사르탄메독소밀': 'olmesartan',
            '칸데사르탄실렉세틸': 'candesartan',
            '시타글립틴염산염수화물': 'sitagliptin', '시타글립틴인산염수화물': 'sitagliptin',
            '다파글리플로진프로판디올수화물': 'dapagliflozin',
            '레보티록신나트륨수화물': 'levothyroxine',
        }.items():
            self.assertEqual(aliases[alias.casefold()], key)
        for alias in ['amlodipine USP', 'rosuvastatin potassium', 'sitagliptin unknown hydrate',
                      'Januvia', 'Farxiga', 'amlodipine + valsartan']:
            self.assertNotIn(alias.casefold(), aliases)

    def test_different_kidney_actions_do_not_turn_water_and_salt_into_glucose(self):
        glucose = BY_KEY['dapagliflozin']
        self.assertIn('SGLT2', glucose['summary']['en'])
        self.assertIn('glucose', glucose['summary']['en'])
        for key in ['hydrochlorothiazide', 'furosemide', 'spironolactone']:
            row = BY_KEY[key]
            self.assertEqual(row['site'], 'kidney')
            self.assertIn('water and salt', row['summary']['en'])
            self.assertNotIn('glucose', row['summary']['en'])
        self.assertIn('potassium', BY_KEY['spironolactone']['summary']['en'])

    def test_clotting_pathways_remain_distinct(self):
        self.assertIn('platelet', BY_KEY['clopidogrel']['summary']['en'])
        self.assertIn('vitamin K', BY_KEY['warfarin']['summary']['en'])
        self.assertIn('Xa', BY_KEY['apixaban']['summary']['en'])
        self.assertIn('Xa', BY_KEY['rivaroxaban']['summary']['en'])
        self.assertIn('thrombin', BY_KEY['dabigatran']['summary']['en'])
        self.assertNotIn('platelet', BY_KEY['dabigatran']['summary']['en'])

    def test_nitroglycerin_without_known_route_does_not_assume_angina_or_heart_site(self):
        row = BY_KEY['nitroglycerin']
        self.assertEqual(row['site'], 'cell')
        self.assertEqual(row['motion'], 'relax')
        self.assertIn('product and route', row['summary']['en'])
        self.assertIn('smooth muscle', row['summary']['en'])
        self.assertNotIn('heart', row['organ']['en'])
        self.assertNotIn('oxygen', row['summary']['en'])

    def test_hormone_replacement_is_not_stimulation_of_a_gland(self):
        thyroid = BY_KEY['levothyroxine']
        insulin = BY_KEY['insulin glargine']
        self.assertEqual(thyroid['motion'], 'move')
        self.assertIn('replaces thyroid hormone', thyroid['summary']['en'])
        self.assertNotIn('release', thyroid['summary']['en'])
        self.assertEqual(insulin['motion'], 'move')
        self.assertIn('replaces insulin', insulin['summary']['en'])
        for key in ['sitagliptin', 'linagliptin', 'semaglutide', 'liraglutide', 'dulaglutide']:
            row = BY_KEY[key]
            self.assertEqual(row['motion'], 'release')
            self.assertIn('blood sugar', row['summary']['en'])
            self.assertNotIn('replaces insulin', row['summary']['en'])


if __name__ == '__main__':
    unittest.main()
