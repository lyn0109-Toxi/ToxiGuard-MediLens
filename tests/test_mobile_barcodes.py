from html import escape
from pathlib import Path
import sys
from unittest import TestCase, mock

from mfds_mobile import barcodes
from mfds_mobile import worker
from mfds_mobile.mfds_live import MFDSUnavailable


# Identity and standard codes verified against the public MFDS label:
# https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=200710605
PRODUCT = {'ITEM_SEQ': '200710605', 'ITEM_NAME': '0.9%엔에이시엘.케이40주',
           'ENTP_NAME': '제이더블유생명과학(주)', 'ITEM_ENG_NAME': '0.9% NaCl.K 40 Inj.',
           'ACTIVE_NAMES': ('염화나트륨', '염화칼륨')}
BARCODE = '08806789000208'
DECLARATION = '8806789000208, 8806789000215, 8806789006606'


def identity_page(**overrides):
    fields = {'제품명': PRODUCT['ITEM_NAME'], '업체명': PRODUCT['ENTP_NAME'],
              '품목기준코드': PRODUCT['ITEM_SEQ'], '전문/일반': '전문의약품', '표준코드': DECLARATION}
    fields.update(overrides)
    return ('<table class="s-dr_table dr_table_type1">' + ''.join(
        f'<tr><th scope="row">{escape(label)}</th><td>{escape(value)}</td></tr>'
        for label, value in fields.items()) + '</table>').encode()


class BarcodeLookupTests(TestCase):
    def test_gtin_check_digit_and_zero_padding_keep_packaging_indicators(self):
        self.assertEqual(barcodes.canonical_barcode('8806789000208'), BARCODE)
        self.assertEqual(barcodes.canonical_barcode(BARCODE), BARCODE)
        self.assertEqual(barcodes.canonical_barcode('036000291452'), '00036000291452')
        self.assertEqual(barcodes.canonical_barcode('96385074'), '00000096385074')
        # Synthetic checksum fixture, never a product mapping.
        payload = '1880678900020'
        total = sum(int(c) * (3 if i % 2 == 0 else 1) for i, c in enumerate(reversed(payload)))
        carton = payload + str((10 - total % 10) % 10)
        self.assertEqual(barcodes.canonical_barcode(carton), carton)
        self.assertEqual(barcodes._registry_barcode(carton), carton)
        for invalid in ('', '8806789000209', '0000000000000', '202106092', '8806789000208x',
                        ' 8806789000208', '(01)08806789000208', None):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                barcodes.canonical_barcode(invalid)

    def test_only_complete_exact_standard_codes_verify_a_product(self):
        page = identity_page()
        self.assertEqual(barcodes._verify_identity(page, PRODUCT, BARCODE), PRODUCT)
        self.assertEqual(barcodes._verify_identity(page, PRODUCT, '08806789000215'), PRODUCT)
        self.assertIsNone(barcodes._verify_identity(page, PRODUCT, '08806789000222'))
        for declaration in ('8806789000208...', '8806789000209', '8806789000208 trailing text'):
            with self.subTest(declaration=declaration), self.assertRaises(ValueError):
                barcodes._verify_identity(identity_page(표준코드=declaration), PRODUCT, BARCODE)

    def test_barcode_cannot_override_product_identity_or_current_status(self):
        for fields in ({'품목기준코드': '200710606'}, {'제품명': '다른 함량의 제품'},
                       {'업체명': '다른 제조사'}, {'전문/일반': '의약외품'}):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                barcodes._verify_identity(identity_page(**fields), PRODUCT, BARCODE)
        self.assertIsNone(barcodes._verify_identity(identity_page(표준코드=''), PRODUCT, BARCODE))
        self.assertIsNone(barcodes._verify_identity(identity_page(**{'취소/취하일자': '2026-01-01'}), PRODUCT, BARCODE))

    def test_search_uses_official_standard_code_field_and_verifies_each_detail(self):
        with mock.patch.object(barcodes, '_search_page', return_value=([PRODUCT], False)) as search:
            with mock.patch.object(barcodes, '_verify_row', return_value=PRODUCT) as detail:
                self.assertEqual(barcodes.search_barcode(BARCODE), [PRODUCT])
        search.assert_called_once_with('stdrCodeName', '8806789000208', 1)
        detail.assert_called_once_with(PRODUCT, BARCODE)

    def test_substring_hits_and_incomplete_result_sets_never_auto_identify(self):
        with mock.patch.object(barcodes, '_search_page', return_value=([PRODUCT], False)):
            with mock.patch.object(barcodes, '_verify_row', return_value=None):
                self.assertEqual(barcodes.search_barcode(BARCODE), [])
        with mock.patch.object(barcodes, '_search_page', return_value=([PRODUCT], True)):
            with self.assertRaises(MFDSUnavailable):
                barcodes.search_barcode(BARCODE)
        with mock.patch.object(barcodes, '_search_page', return_value=([PRODUCT], False)):
            with mock.patch.object(barcodes, '_verify_row', side_effect=MFDSUnavailable('unreadable')):
                with self.assertRaises(MFDSUnavailable):
                    barcodes.search_barcode(BARCODE)

    def test_worker_returns_candidates_with_canonical_barcode_and_official_source(self):
        with mock.patch.object(worker, 'search_barcode', return_value=[PRODUCT]):
            response = worker.handle({'action': 'barcode', 'barcode': '8806789000208'}, '')
        self.assertEqual(response['status'], 200)
        self.assertEqual(response['body']['barcode'], BARCODE)
        candidate = response['body']['products'][0]
        self.assertEqual(candidate['id'], '200710605')
        self.assertEqual(candidate['activeNames'], ['염화나트륨', '염화칼륨'])
        self.assertEqual(candidate['sourceUrl'], worker.DETAIL + '200710605')
