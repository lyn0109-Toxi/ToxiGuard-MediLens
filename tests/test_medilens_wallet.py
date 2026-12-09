from copy import deepcopy
import json
from unittest import TestCase

from medilens_storage import empty_wallet, valid_wallet
from medilens_wallet import daily_care, save_product


def product(code='202106092', name='아세트아미노펜', english='Acetaminophen'):
    url = 'https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=' + code
    return {
        'id': code, 'market': 'KR', 'name': {'ko': '시험정 ' + code, 'en': 'Test tablet ' + code},
        'form': {'ko': '정제', 'en': 'Tablet'},
        'strength': {'ko': '1정당 500 mg', 'en': '500 mg per tablet'},
        'sourceName': 'MFDS', 'sourceUrl': url, 'labelStatus': 'verified',
        'ingredients': [
            {'kind': 'active', 'name': {'ko': name, 'en': english},
             'amount': {'ko': '1정당 500 mg', 'en': '500 mg per tablet'},
             'amountStatus': 'confirmed', 'sourceUrl': url + '#scroll_02',
             'declarations': [{'amount': '500', 'unit': 'mg', 'basis': '1정당',
                               'equivalent': '', 'note': '', 'sourceText': '1정 중 500 mg',
                               'sourceUrl': url + '#scroll_02'}]},
            {'kind': 'excipient', 'name': {'ko': '유당수화물', 'en': 'Lactose hydrate'},
             'amount': None, 'amountStatus': 'not-published'}],
        'summaries': [{'kind': 'food', 'text': {'ko': '복용 중 음주를 피하세요.', 'en': 'Avoid alcohol during use.'},
                       'sourceUrl': url + '#scroll_05'}],
    }


class WalletTests(TestCase):
    def test_save_is_independent_evidence_snapshot_and_update_preserves_date(self):
        original = product()
        state = empty_wallet()
        saved = save_product(state, original)
        self.assertEqual(state['entries'], [])
        self.assertEqual(saved['entries'][0]['product'], original)
        original['ingredients'][0]['amount']['ko'] = 'changed'
        self.assertEqual(saved['entries'][0]['product']['ingredients'][0]['amount']['ko'], '1정당 500 mg')
        saved['entries'][0]['active'] = False
        saved_at = saved['entries'][0]['savedAt']
        updated = product()
        updated['labelStatus'] = 'partial'
        updated['ingredients'][1]['amountStatus'] = 'unavailable'
        result = save_product(saved, updated)
        self.assertEqual(len(result['entries']), 1)
        self.assertEqual(result['entries'][0]['savedAt'], saved_at)
        self.assertTrue(result['entries'][0]['active'])
        self.assertEqual(result['entries'][0]['product']['labelStatus'], 'partial')
        self.assertEqual(result['entries'][0]['product']['ingredients'][1]['amountStatus'], 'unavailable')

    def test_cap_rejects_new_product_without_mutating_existing_wallet(self):
        state = empty_wallet()
        for number in range(100):
            state = save_product(state, product(str(200000000 + number)))
        before = deepcopy(state)
        with self.assertRaises(ValueError):
            save_product(state, product('299999999'))
        self.assertEqual(state, before)
        self.assertEqual(len(save_product(state, product('200000000'))['entries']), 100)

    def test_storage_rejects_oversize_without_truncating_source_text(self):
        state = save_product(empty_wallet(), product())
        text = '주의사항 원문. ' * 7000
        state['entries'][0]['product']['summaries'] = [
            {'kind': 'precaution', 'text': {'ko': text, 'en': text}} for _ in range(20)]
        with self.assertRaises(ValueError):
            valid_wallet(state)
        self.assertEqual(state['entries'][0]['product']['summaries'][0]['text']['ko'], text)

    def test_invalid_nested_evidence_or_identity_cannot_enter_wallet(self):
        base = save_product(empty_wallet(), product())
        mutations = [
            lambda v: v['entries'][0]['product']['ingredients'][0]['name'].update(ko=[]),
            lambda v: v['entries'][0]['product']['ingredients'][0]['amount'].update(en=12),
            lambda v: v['entries'][0]['product']['summaries'][0]['text'].update(en={}),
            lambda v: v['entries'][0]['product'].update(sourceUrl='javascript:alert(1)'),
            lambda v: v['entries'][0]['product']['ingredients'][0]['declarations'][0].update(basis=[]),
            lambda v: v['entries'][0].update(savedAt='yesterday'),
            lambda v: v['profile']['foodAllergies'].append({}),
            lambda v: v['entries'].append(deepcopy(v['entries'][0])),
        ]
        for mutate in mutations:
            with self.subTest(mutation=mutate):
                value = deepcopy(base)
                mutate(value)
                with self.assertRaises(ValueError):
                    valid_wallet(value)

    def test_profile_and_partial_evidence_survive_json_round_trip(self):
        source = product()
        source['labelStatus'] = 'partial'
        state = save_product(empty_wallet(), source)
        state['profile'] = {'vegetarian': True, 'foodAllergies': ['soy'], 'careNeeds': ['kidney']}
        restored = valid_wallet(json.loads(json.dumps(state, ensure_ascii=False)))
        self.assertEqual(restored, state)
        self.assertIsNot(restored, state)
        plan = daily_care(restored, 'ko', '2026-12-08')
        self.assertEqual(plan['menuStatus'], 'needs-review')
        self.assertEqual(plan['menus'], [])
        self.assertTrue(any(note['kind'] == 'unverified' and '일부' in note['text'] for note in plan['notes']))

    def test_duplicate_active_names_preserve_chemical_qualifiers_and_roles(self):
        state = save_product(empty_wallet(), product('200000001', '타크로리무스', 'Tacrolimus'))
        state = save_product(state, product('200000002', '타크로리무스수화물', 'Tacrolimus hydrate'))
        state = save_product(state, product('200000003', ' 타크로리무스 ', 'TACROLIMUS'))
        state = save_product(state, product('200000004', '타크로리무스', 'Tacrolimus'))
        state['entries'][-1]['active'] = False
        plan = daily_care(state, 'ko', '2026-12-08')
        self.assertEqual(plan['activeCount'], 3)
        self.assertEqual(len(plan['duplicates']), 1)
        self.assertEqual({e['key'] for e in plan['duplicates'][0]['entries']}, {'KR:200000001', 'KR:200000003'})
        self.assertEqual(state['entries'][0]['product']['ingredients'][0]['amount']['ko'], '1정당 500 mg')

    def test_today_care_uses_only_active_records_and_preserves_each_source(self):
        state = save_product(empty_wallet(), product('200000001'))
        state = save_product(state, product('200000002'))
        state = save_product(state, product('200000003'))
        state['entries'][-1]['active'] = False
        plan = daily_care(state, 'en', '2026-12-08')
        foods = [note for note in plan['notes'] if note['kind'] == 'food']
        self.assertEqual(len(foods), 1)
        self.assertEqual(len(foods[0]['products']), 2)
        self.assertEqual(set(foods[0]['sources']), {
            'https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=200000001#scroll_05',
            'https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=200000002#scroll_05'})

    def test_missing_notes_remain_unverified(self):
        item = product()
        item['summaries'] = []
        plan = daily_care(save_product(empty_wallet(), item), 'ko', '2026-12-08')
        self.assertEqual([note['kind'] for note in plan['notes']], ['unverified'])

    def test_menu_filters_and_individual_review_override(self):
        state = save_product(empty_wallet(), product())
        state['profile'].update(vegetarian=True, foodAllergies=['soy'])
        plan = daily_care(state, 'ko', '2026-12-08')
        self.assertEqual([menu['id'] for menu in plan['menus']], ['vegetable-rice'])
        state['entries'][0]['product']['summaries'][0]['text']['en'] = 'Check carrots with your pharmacist.'
        plan = daily_care(state, 'ko', '2026-12-08')
        self.assertEqual(plan['menuStatus'], 'no-matching-menu')
        self.assertEqual(plan['menus'], [])
        for need in ('blood-sugar', 'kidney', 'pregnancy', 'prescribed-diet'):
            state['profile']['careNeeds'] = [need]
            self.assertEqual(daily_care(state, 'ko', '2026-12-08')['menuStatus'], 'needs-review')
        state['entries'][0]['active'] = False
        self.assertEqual(daily_care(state, 'ko', '2026-12-08')['menuStatus'], 'empty-wallet')
