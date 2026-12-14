"""Independent quality checks for the expanded common-medicine action catalog."""
from pathlib import Path
import json
import unicodedata
from unittest import TestCase
from urllib.parse import urlsplit


DATA = json.loads(Path(__file__).parents[1].joinpath('ingredient_mechanisms_common.json').read_text())
BY_KEY = {entry['key']: entry for entry in DATA}
SITES = {'kidney', 'liver', 'heart', 'brain', 'immune', 'nose', 'cell', 'stomach',
         'intestine', 'lung', 'bone', 'thyroid', 'eye', 'microbe', 'urinary'}
MOTIONS = {'excrete', 'reduce', 'move', 'block', 'pulse', 'quiet', 'growth', 'release', 'relax', 'bind', 'retain'}


class CommonMechanismCatalogTests(TestCase):
    def test_reviewed_entries_have_three_short_bilingual_parts_and_primary_sources(self):
        self.assertGreaterEqual(len(DATA), 50)
        self.assertEqual(len(DATA), len(BY_KEY))
        seen = {}
        for entry in DATA:
            with self.subTest(key=entry['key']):
                self.assertIn(entry['site'], SITES)
                self.assertIn(entry['motion'], MOTIONS)
                self.assertEqual(entry['checkedAt'], '2026-12-13')
                parts = urlsplit(entry['sourceUrl'])
                self.assertEqual(parts.scheme, 'https')
                self.assertIn(parts.hostname, {'medlineplus.gov', 'dailymed.nlm.nih.gov'})
                for lang in ('ko', 'en'):
                    self.assertTrue(entry['title'][lang])
                    self.assertTrue(entry['organ'][lang])
                    self.assertLessEqual(len(entry['summary'][lang]), 180 if lang == 'en' else 100)
                    self.assertEqual(len(entry['steps'][lang]), 3)
                    self.assertTrue(all(0 < len(text) <= 32 for text in entry['steps'][lang]))
                self.assertIn(entry['key'], entry['aliases'])
                for alias in entry['aliases']:
                    normalized = ' '.join(unicodedata.normalize('NFKC', alias).casefold().split())
                    self.assertNotIn(normalized, seen, (alias, seen.get(normalized), entry['key']))
                    seen[normalized] = entry['key']

    def test_exact_real_roster_hydrates_and_brand_label_substances_are_present(self):
        cases = {
            'amoxicillin': ['아목시실린수화물', 'amoxicillin hydrate', 'amoxicillin trihydrate'],
            'tramadol': ['트라마돌염산염', 'tramadol hydrochloride'],
            'donepezil': ['도네페질염산염수화물', 'donepezil hydrochloride monohydrate'],
            'guaifenesin': ['구아이페네신'],
            'montelukast': ['몬테루카스트나트륨'],
            'albuterol': ['살부타몰황산염', 'salbutamol sulfate'],
            'pantoprazole': ['판토프라졸나트륨세스키히드레이트'],
            'esomeprazole': ['에스오메프라졸마그네슘삼수화물'],
        }
        for key, aliases in cases.items():
            for alias in aliases:
                with self.subTest(key=key, alias=alias):
                    self.assertIn(alias, BY_KEY[key]['aliases'])
        all_aliases = {alias for entry in DATA for alias in entry['aliases']}
        self.assertNotIn('polyethylene glycol', all_aliases)
        self.assertNotIn('polyethylene glycol 400', all_aliases)
        self.assertNotIn('gabapentin enacarbil', all_aliases)
        self.assertNotIn('cephalexin pivoxil hydrochloride', all_aliases)

    def test_digestive_airway_eye_bone_and_urinary_sites_do_not_collapse_to_a_generic_organ(self):
        cases = {'omeprazole': 'stomach', 'lactulose': 'intestine', 'loperamide': 'intestine',
                 'polyethylene glycol 3350': 'intestine', 'sucralfate': 'intestine',
                 'albuterol': 'lung', 'guaifenesin': 'lung', 'latanoprost': 'eye',
                 'alendronate': 'bone', 'tamsulosin': 'urinary', 'amoxicillin': 'microbe'}
        for key, site in cases.items():
            self.assertEqual(BY_KEY[key]['site'], site)
        self.assertIn('fluid', BY_KEY['latanoprost']['summary']['en'])
        self.assertNotIn('glucose', BY_KEY['latanoprost']['summary']['en'])

    def test_multi_form_steroids_and_disease_course_are_not_overstated(self):
        for key in ('budesonide', 'fluticasone'):
            self.assertEqual(BY_KEY[key]['site'], 'immune')
            self.assertIn('formulation', BY_KEY[key]['summary']['en'])
        for key in ('donepezil', 'memantine'):
            self.assertIn('does not cure', BY_KEY[key]['summary']['en'])
            self.assertIn('progression', BY_KEY[key]['summary']['en'])
        for key in ('sertraline', 'escitalopram', 'fluoxetine'):
            self.assertIn('reuptake', BY_KEY[key]['summary']['en'])
            self.assertIn('not fully understood', BY_KEY[key]['summary']['en'])
            self.assertEqual(BY_KEY[key]['motion'], 'retain')
        self.assertEqual(BY_KEY['donepezil']['motion'], 'retain')
        self.assertEqual(BY_KEY['finasteride']['site'], 'cell')
        self.assertIn('DHT', BY_KEY['finasteride']['title']['en'])
        self.assertIn('product and dose', BY_KEY['finasteride']['summary']['en'])

    def test_three_pathogen_groups_and_gout_mechanisms_stay_distinct(self):
        self.assertIn('bacteria', BY_KEY['amoxicillin']['summary']['en'])
        self.assertIn('viruses', BY_KEY['acyclovir']['summary']['en'])
        self.assertIn('fungi', BY_KEY['fluconazole']['summary']['en'])
        self.assertIn('does not work against cold viruses', BY_KEY['amoxicillin']['summary']['en'])
        self.assertIn('production', BY_KEY['allopurinol']['summary']['en'])
        self.assertIn('does not itself lower uric acid', BY_KEY['colchicine']['summary']['en'])
