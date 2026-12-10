"""Exact package identity, ambiguity and stale-state regressions for U.S. scans."""
from copy import deepcopy
import io
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from PIL import Image
from streamlit.testing.v1 import AppTest
import zxingcpp as z

from composition import SourceError, parse_spl
from medilens_storage import empty_wallet, valid_wallet
from medilens_us import product_from_record
from package_scan import barcode_ndcs, manual_ndc, package_matches, scan_photo


FIXTURES = Path(__file__).with_name('fixtures')
PACKAGE = '82725-1202-1'
UPC = '382725120219'


def registry(record, metadata=None):
    return json.dumps({'data': [{'setid': record['setid']}],
                       'metadata': metadata or {'total_elements': 1}}).encode()


class USScanIdentityTests(TestCase):
    def setUp(self):
        self.record = parse_spl((FIXTURES / 'fexofenadine.xml').read_bytes())

    def test_same_product_ndc_with_conflicting_strength_never_returns_a_package_match(self):
        self.record['products'].append(deepcopy(self.record['products'][0]))
        self.record['products'][1]['ingredients'][0]['quantity']['numerator']['value'] = '999'
        with patch('package_scan.fetch', return_value=registry(self.record)), self.assertRaises(SourceError):
            package_matches((PACKAGE,), lambda _: self.record)

    def test_semantically_identical_ndc_can_have_different_packages_xml_and_ingredient_order(self):
        duplicate = deepcopy(self.record['products'][0])
        duplicate['package_ndcs'] = [PACKAGE, '82725-1202-9']
        duplicate['ingredients'].reverse()
        for ingredient in duplicate['ingredients']:
            ingredient['original_xml'] = 'Formatting differs without changing the evidence'
        self.record['products'].append(duplicate)
        with patch('package_scan.fetch', return_value=registry(self.record)):
            matches = package_matches((PACKAGE,), lambda _: self.record)
        self.assertEqual([index for _, index, _ in matches], [0, 1])

    def test_exact_package_does_not_accept_a_returned_label_with_another_set_id(self):
        other = {**self.record, 'setid': '11111111-1111-1111-1111-111111111111'}
        with patch('package_scan.fetch', return_value=registry(self.record)), self.assertRaises(SourceError):
            package_matches((PACKAGE,), lambda _: other)

    def test_incomplete_or_invalid_pagination_cannot_be_presented_as_a_complete_match(self):
        invalid = ({'total_elements': 2}, {'total_elements': True}, {'total_elements': -1},
                   {'total_elements': 1, 'current_page': 2},
                   {'total_elements': 1, 'total_pages': 2},
                   {'total_elements': 1, 'next_page': 2})
        for metadata in invalid:
            with self.subTest(metadata=metadata), patch('package_scan.fetch', return_value=registry(self.record, metadata)), self.assertRaises(SourceError):
                package_matches((PACKAGE,), lambda _: self.record)

    def test_invalid_package_candidates_do_not_reach_the_official_source(self):
        for value in ('202106092', '82725-1202', '8272512021', '82725-1202-01'):
            with self.subTest(value=value), patch('package_scan.fetch') as upstream, self.assertRaises(ValueError):
                package_matches((value,), lambda _: self.record)
            upstream.assert_not_called()

    def test_duplicate_candidates_and_shared_label_are_loaded_once(self):
        with patch('package_scan.fetch', return_value=registry(self.record)) as upstream, \
                patch.object(self, 'load', create=True, return_value=self.record) as loader:
            matches = package_matches((PACKAGE, PACKAGE, '82725-1202-2'), loader)
        self.assertEqual(upstream.call_count, 2)
        self.assertEqual(loader.call_count, 1)
        self.assertEqual({code for _, _, code in matches}, {PACKAGE, '82725-1202-2'})

    def test_ambiguous_billing_ndc_keeps_each_candidate_for_exact_source_matching(self):
        self.assertEqual(set(manual_ndc('01234-0567-08')),
                         {'1234-0567-08', '01234-567-08', '01234-0567-8'})

    def test_us_gtin_variants_match_but_korean_item_codes_and_barcodes_do_not(self):
        for value, format_name, symbology in ((UPC, 'UPCA', ''), ('0' + UPC, 'EAN13', ''),
                                              ('01' + '00' + UPC, 'DataMatrix', ']d2')):
            with self.subTest(value=value):
                self.assertIn(PACKAGE, barcode_ndcs(value, format_name, symbology))
        for value in ('202106092', '8806789000208'):
            self.assertFalse(barcode_ndcs(value, 'EAN13'))

    def test_two_distinct_supported_barcodes_are_rejected_without_choosing_one(self):
        images = []
        for digits in (UPC, '300450409102'):
            code = z.create_barcode(digits, z.UPCA)
            images.append(Image.fromarray(z.write_barcode_to_image(code, scale=4)).convert('RGB'))
        canvas = Image.new('RGB', (max(image.width for image in images) + 80,
                                   sum(image.height for image in images) + 120), 'white')
        offset = 30
        for image in images:
            canvas.paste(image, (40, offset))
            offset += image.height + 60
        raw = io.BytesIO()
        canvas.save(raw, format='PNG')
        decoded = z.read_barcodes(canvas)
        self.assertEqual(len({code.text for code in decoded if code.valid}), 2)
        with self.assertRaises(ValueError):
            scan_photo(raw.getvalue())

    def test_us_backup_round_trip_keeps_source_units_basis_warning_and_package_metadata(self):
        raw = parse_spl((FIXTURES / 'medilens_us' / 'tacrolimus.xml').read_bytes())
        product = product_from_record(raw, 0)
        wallet = empty_wallet()
        wallet['entries'] = [{'key': 'US:' + product['id'], 'product': product,
                              'active': True, 'savedAt': '2026-12-09T12:00:00Z'}]
        restored = valid_wallet(json.loads(json.dumps(wallet, ensure_ascii=False)))
        saved = restored['entries'][0]['product']
        for field in ('setid', 'ndc', 'packageNdcs', 'labelVersion', 'labelEffectiveDate',
                      'boxedWarnings', 'ingredients', 'summaries', 'sourceUrl'):
            self.assertEqual(saved[field], product[field])


class USScanStateTests(TestCase):
    def setUp(self):
        self.record = parse_spl((FIXTURES / 'fexofenadine.xml').read_bytes())

    def app(self):
        app = AppTest.from_string('from medilens_mobile_ui import _scan_us\n_scan_us("en")\n').run(timeout=20)
        app.text_input(key='ml_us_code').set_value(PACKAGE).run(timeout=20)
        return app

    def test_conflicting_source_clears_previous_product_and_returns_no_confirm_action(self):
        app = self.app()
        app.session_state['ml_mobile_product'] = product_from_record(self.record, 0)
        self.record['products'].append(deepcopy(self.record['products'][0]))
        self.record['products'][1]['ingredients'][0]['quantity']['numerator']['value'] = '999'
        with patch('package_scan.fetch', return_value=registry(self.record)), \
                patch('composition.load_label', return_value=self.record):
            app.button(key='ml_us_scan_submit').click().run(timeout=20)
        self.assertFalse(app.exception)
        self.assertTrue(app.error)
        self.assertNotIn('ml_mobile_product', app.session_state)
        self.assertFalse(any(button.key.startswith('ml_us_confirm_') for button in app.button))

    def test_changed_code_hides_stale_selection_and_failed_scan_clears_stale_product(self):
        app = self.app()
        with patch('package_scan.fetch', return_value=registry(self.record)), \
                patch('composition.load_label', return_value=self.record):
            app.button(key='ml_us_scan_submit').click().run(timeout=20)
        self.assertTrue(any(button.key.startswith('ml_us_confirm_') for button in app.button))
        app.session_state['ml_mobile_product'] = product_from_record(self.record, 0)
        app.text_input(key='ml_us_code').set_value('202106092').run(timeout=20)
        self.assertFalse(any(button.key.startswith('ml_us_confirm_') for button in app.button))
        with patch('package_scan.fetch') as upstream:
            app.button(key='ml_us_scan_submit').click().run(timeout=20)
        upstream.assert_not_called()
        self.assertFalse(app.exception)
        self.assertTrue(app.warning)
        self.assertNotIn('ml_mobile_product', app.session_state)
        self.assertNotIn('ml_us_scan_results', app.session_state)
