from unittest import TestCase, mock

from mfds_mobile import worker
from mfds_mobile.mfds_public_detail import _ingredients


def composition_row(name='아세트아미노펜', amount='500', unit='밀리그램', basis='1정 중', **extra):
    return {
        'ingrName': name, 'ingrTotqy': amount, 'ingrUnitName': unit, 'totqyCont': basis,
        'ingrMainName': '유효성분:아세트아미노펜', 'ingrSubName': '첨가제:무수에탄올,정제수',
        **extra,
    }


class ExcipientAmountTests(TestCase):
    def normalized_excipients(self, rows):
        _, excipients, _ = _ingredients(rows, 'ko')
        return [worker.normalize_ingredient(item, 'excipient', worker.DETAIL + '202106092')
                for item in excipients]

    def test_source_excipient_amount_is_kept_with_its_own_basis(self):
        rows = [composition_row(), composition_row('무수에탄올', '0.395', '그램', '1 mL 중')]
        ethanol, water = self.normalized_excipients(rows)
        self.assertEqual(ethanol['amount']['ko'], '(1 mL 중) 0.395 g')
        self.assertEqual(ethanol['declarations'][0]['basis'], '1 mL 중')
        self.assertEqual(ethanol['amountStatus'], 'confirmed')
        self.assertIsNone(water['amount'])
        self.assertEqual(water['amountStatus'], 'not-published')

    def test_a_name_only_list_does_not_borrow_the_active_ingredient_amount(self):
        ethanol, water = self.normalized_excipients([composition_row()])
        for item in (ethanol, water):
            self.assertIsNone(item['amount'])
            self.assertEqual(item['amountStatus'], 'not-published')
            self.assertNotIn('declarations', item)

    def test_explicit_zero_and_percent_are_not_silently_dropped(self):
        rows = [composition_row(), composition_row('무수에탄올', '0%', '%', '100 mL 중')]
        ethanol, _ = self.normalized_excipients(rows)
        self.assertEqual(ethanol['declarations'][0]['amount'], '0')
        self.assertEqual(ethanol['declarations'][0]['unit'], '%')
        self.assertEqual(ethanol['amountStatus'], 'confirmed')
        self.assertIn('0 %', ethanol['amount']['ko'])

    def test_unfamiliar_source_unit_is_reported_without_converting_it(self):
        rows = [composition_row(), composition_row('무수에탄올', '1,000', 'K.I.U.', '1 mL 중')]
        ethanol, _ = self.normalized_excipients(rows)
        self.assertEqual(ethanol['declarations'][0]['amount'], '1,000')
        self.assertEqual(ethanol['declarations'][0]['unit'], 'K.I.U.')
        self.assertEqual(ethanol['amountStatus'], 'confirmed')

    def test_a_source_quantity_without_a_basis_is_shown_as_unscoped(self):
        rows = [composition_row(), composition_row('무수에탄올', '0.395', '그램', '')]
        ethanol, _ = self.normalized_excipients(rows)
        self.assertEqual(ethanol['amount']['ko'], '0.395 g (표시 기준 미공개)')
        self.assertEqual(ethanol['amountStatus'], 'confirmed')
        self.assertNotIn('declarations', ethanol)

    def test_unreadable_source_quantity_differs_from_an_undisclosed_amount(self):
        rows = [composition_row(), composition_row('무수에탄올', '확인 필요', '그램')]
        ethanol, water = self.normalized_excipients(rows)
        self.assertIsNone(ethanol['amount'])
        self.assertEqual(ethanol['amountStatus'], 'unavailable')
        self.assertEqual(water['amountStatus'], 'not-published')

    def test_a_repeated_but_disagreeing_unit_is_not_accepted(self):
        rows = [composition_row(), composition_row('무수에탄올', '0.395 mg', '그램')]
        ethanol, _ = self.normalized_excipients(rows)
        self.assertIsNone(ethanol['amount'])
        self.assertEqual(ethanol['amountStatus'], 'unavailable')

    def test_partial_identity_only_record_marks_quantity_as_unavailable(self):
        row = {'ITEM_SEQ': '202106092', 'ITEM_NAME': '타이레놀정', 'ENTP_NAME': '제조사',
               'ACTIVE_NAMES': ('아세트아미노펜',)}
        product = worker.partial_product(row, worker.PUBLIC_SOURCE, '')
        self.assertEqual(product['ingredients'][0]['amountStatus'], 'unavailable')

    def test_verified_detail_does_not_wait_for_a_second_registry_lookup(self):
        detail = {
            'item_code': '202106092', 'name': '타이레놀정', 'maker': '제조사', 'form': 'TABLET',
            'actives': [{'name': '아세트아미노펜', 'quantity': {
                'numerator': {'value': '500', 'unit': 'mg'},
                'denominator': {'value': '1', 'unit': '정'},
            }}], 'excipients': [],
        }
        identity = {'ITEM_SEQ': '202106092', 'ITEM_NAME': detail['name'], 'ENTP_NAME': detail['maker'],
                    'ITEM_ENG_NAME': 'Tylenol tablet'}
        with mock.patch.object(worker, 'load_detail', return_value=detail):
            with mock.patch.object(worker, 'snapshot_identity', return_value=identity):
                with mock.patch.object(worker, 'exact_candidate', side_effect=AssertionError('redundant HTTP')):
                    product = worker.get_product('202106092', '')
        self.assertEqual(product['name']['en'], 'Tylenol tablet')
        self.assertEqual(product['ingredients'][0]['amount']['ko'], '1정당 500 mg')

    def test_stale_snapshot_name_cannot_replace_the_verified_detail_identity(self):
        detail = {
            'item_code': '202106092', 'name': '현재 제품', 'maker': '현재 제조사', 'form': 'TABLET',
            'actives': [], 'excipients': [],
        }
        stale = {'ITEM_NAME': '과거 제품', 'ENTP_NAME': '과거 제조사', 'ITEM_ENG_NAME': 'Stale name'}
        product = worker.product_from_detail(detail, stale)
        self.assertEqual(product['name']['en'], '현재 제품')

    def test_single_active_with_a_published_unscoped_amount_does_not_crash(self):
        detail = {
            'item_code': '202106092', 'name': '현재 제품', 'maker': '제조사', 'form': '',
            'actives': [{'name': '아세트아미노펜', 'quantity': {
                'numerator': {'value': '500', 'unit': 'mg'},
                'denominator': {'value': '', 'unit': ''},
            }}], 'excipients': [],
        }
        product = worker.product_from_detail(detail, None)
        active = product['ingredients'][0]
        self.assertEqual(active['amount']['ko'], '500 mg (표시 기준 미공개)')
        self.assertEqual(active['amountStatus'], 'confirmed')
        self.assertNotIn('declarations', active)
        self.assertNotIn('당', active['amount']['ko'])
        self.assertEqual(product['strength']['ko'], '허가 함량 확인')

