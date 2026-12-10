"""Backups must preserve the selected label and product, including warnings."""
from copy import deepcopy
import json
from pathlib import Path
from unittest import TestCase

from composition import parse_spl
from medilens_storage import empty_wallet, valid_wallet
from medilens_us import products_from_record
from medilens_wallet import save_product


class USStorageIdentityTests(TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).with_name('fixtures') / 'medilens_us' / 'tacrolimus.xml'
        cls.product = products_from_record(parse_spl(path.read_bytes()))[0]

    def test_current_spl_metadata_and_full_warning_survive_backup(self):
        state = save_product(empty_wallet(), self.product)
        restored = valid_wallet(json.loads(json.dumps(state)))
        self.assertEqual(restored, state)
        self.assertTrue(restored['entries'][0]['product']['boxedWarnings'])

    def test_mixed_identities_or_malformed_warning_cannot_be_restored(self):
        mutations = [
            {'setid': 'not-a-set-id'},
            {'setid': None},
            {'ndc': '99999-999'},
            {'sourceUrl': 'https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=202106092'},
            {'sourceUrl': self.product['sourceUrl'] + '\n'},
            {'sourceUrl': self.product['sourceUrl'].replace('dailymed.nlm.nih.gov/', 'dailymed.nlm.nih.gov:invalid/')},
            {'sourceUrl': 'https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=00000000-0000-0000-0000-000000000000'},
            {'packageNdcs': ['99999-999-01']},
            {'boxedWarnings': [{'kind': 'precaution', 'text': {'en': []}}]},
            {'scopeNote': []},
            {'labelProductCount': True},
        ]
        for change in mutations:
            with self.subTest(change=change):
                state = save_product(empty_wallet(), self.product)
                state['entries'][0]['product'].update(change)
                with self.assertRaises(ValueError):
                    valid_wallet(state)
        state = save_product(empty_wallet(), self.product)
        state['entries'][0]['product']['ingredients'][0]['sourceUrl'] = (
            'https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=00000000-0000-0000-0000-000000000000')
        with self.assertRaises(ValueError):
            valid_wallet(state)

    def test_legacy_us_sample_without_spl_metadata_remains_readable(self):
        value = deepcopy(self.product)
        for field in ('setid', 'ndc', 'packageNdcs'):
            value.pop(field)
        value['id'] = '60429-377'
        state = save_product(empty_wallet(), value)
        self.assertEqual(valid_wallet(state)['entries'][0]['product'], value)

    def test_fingerprint_without_verified_ndc_stays_explicit(self):
        value = deepcopy(self.product)
        value['ndc'] = ''
        value['packageNdcs'] = []
        value['id'] = value['setid'] + ':record-' + 'a' * 24
        self.assertEqual(save_product(empty_wallet(), value)['entries'][0]['product'], value)

    def test_korean_backup_cannot_use_another_mfds_item(self):
        from test_medilens_wallet import product
        state = save_product(empty_wallet(), product())
        state['entries'][0]['product']['sourceUrl'] = (
            'https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=202106093')
        with self.assertRaises(ValueError):
            valid_wallet(state)
