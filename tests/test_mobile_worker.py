import io
import json
from copy import deepcopy
from unittest import TestCase, mock
from urllib.parse import parse_qs, urlsplit

from mfds_mobile import worker
from mfds_mobile.search_queries import parse_query, title_matches


TABLET = {
    'ITEM_SEQ': '202106092', 'ITEM_NAME': '타이레놀정500밀리그람', 'ENTP_NAME': '켄뷰코리아판매유한회사',
    'ACTIVE_NAMES': ('아세트아미노펜',),
}
VIAL = {'ITEM_SEQ': '201003669', 'ITEM_NAME': '탁소텔1-바이알주(도세탁셀수화물)', 'ENTP_NAME': '(주)보령'}


def ingredient(name, amount='', unit='', denominator='', denominator_unit='', **annotations):
    return {
        'name': name,
        'quantity': {'numerator': {'value': amount, 'unit': unit},
                     'denominator': {'value': denominator, 'unit': denominator_unit}},
        **annotations,
    }


class WorkerTests(TestCase):
    def test_korean_label_summary_keeps_complete_original_conditions_and_heading(self):
        original = ('면역억제제의 사용으로 인한 감염에 대한 감수성의 증가 및 림프종의 발생 가능성 때문에 '
                    '이식 환자 중 지정된 치료 조건에 해당하는 경우에만 평가한다. '
                    + '원문에 명시한 환자군과 병용요법 조건을 함께 확인해야 한다. ' * 40
                    + '면역억제 치료 경험이 있는 의사의 감독하에 사용한다.')
        sections = [{'kind': 'precautions', 'anchor': 'scroll_05', 'title': '사용상의 주의사항',
                     'blocks': [{'heading': '1. 경고', 'text': original}]}]
        before = deepcopy(sections)
        value = {'sourceUrl': worker.DETAIL + TABLET['ITEM_SEQ']}
        worker.add_label_content(value, sections)
        self.assertEqual(sections, before)
        summary = value['summaries'][0]
        self.assertEqual(summary['kind'], 'precaution')
        self.assertEqual(summary['text'], worker.localized(
            'The label warns of infection and lymphoma risk and calls for monitoring by clinicians experienced in immunosuppression.',
            '감염과 림프종 위험 때문에 면역억제 치료 경험이 있는 의료진의 관찰이 필요하다고 경고합니다.'))
        self.assertEqual(summary['sourceText'], original)
        self.assertGreater(len(summary['sourceText']), 600)
        self.assertIn('이식 환자 중 지정된 치료 조건', summary['sourceText'])
        self.assertEqual(summary['sectionTitle'], '1. 경고')
        self.assertEqual(summary['sourceUrl'], value['sourceUrl'] + '#scroll_05')
        self.assertTrue(summary['sectionId'].startswith('scroll_05-'))
        repeated = {'sourceUrl': value['sourceUrl']}
        worker.add_label_content(repeated, deepcopy(sections))
        self.assertEqual(repeated['summaries'], value['summaries'])
        summary['sourceText'] = 'Locally changed output'
        self.assertEqual(sections, before)
        self.assertEqual(repeated['summaries'][0]['sourceText'], original)

    def test_korean_label_summary_uses_section_title_when_block_heading_is_empty(self):
        sections = [{'kind': 'directions', 'anchor': 'scroll_04', 'title': '용법용량',
                     'blocks': [{'heading': '', 'text': '이 약은 식사와 관계없이 언제라도 투여할 수 있다.'}]}]
        value = {'sourceUrl': worker.DETAIL + TABLET['ITEM_SEQ']}
        worker.add_label_content(value, sections)
        self.assertEqual(value['summaries'][0]['sectionTitle'], '용법용량')
        self.assertEqual(value['summaries'][0]['sourceText'], sections[0]['blocks'][0]['text'])
        self.assertEqual(value['summaries'][0]['text']['ko'], '식사와 관계없이 투여할 수 있습니다.')

    def test_generic_exact_strength_uses_hydrate_declaration_not_equivalent_or_title(self):
        row = {'ITEM_SEQ': '202007585', 'ITEM_NAME': '뉴로미스캡슐0.5밀리그램(타크로리무스수화물)',
               'ITEM_ENG_NAME': 'Newromis 0.5mg cap.', 'ENTP_NAME': '안국뉴팜(주)',
               'ACTIVE_NAMES': ('타크로리무스수화물',), 'ACTIVE_MATCH_KIND': 'exact',
               'MATCHED_ACTIVE': ('Tacrolimus Hydrate',)}
        reported = {'name': row['ITEM_NAME'], 'maker': row['ENTP_NAME'], 'form': 'CAPSULE',
                    'actives': [ingredient('타크로리무스수화물', declared_strengths=[{
                        'amount': '0.51', 'unit': 'mg', 'basis': '1캡슐(110.01 밀리그램) 중',
                        'equivalent': '타크로리무스(으)로서 0.5 밀리그램', 'note': '일수화물',
                    }])]}
        with mock.patch.object(worker, 'public_search', return_value=([row], True)):
            with mock.patch.object(worker, 'load_detail', return_value=reported):
                wrong, more = worker.search_products('Tacrolimus hydrate 0.5 mg', 'generic', 1, '')
                exact, _ = worker.search_products('Tacrolimus hydrate 0.51 mg capsule', 'generic', 1, '')
                wrong_form, _ = worker.search_products('Tacrolimus hydrate 0.51 mg tablet', 'generic', 1, '')
        self.assertEqual(wrong, [])
        self.assertTrue(more)
        self.assertEqual(wrong_form, [])
        self.assertEqual([record['id'] for record in exact], ['202007585'])
        self.assertEqual(exact[0]['matchedStrengthDeclarations'][0], {
            'amount': '0.51', 'unit': 'mg', 'basis': '1캡슐(110.01 밀리그램) 중',
            'equivalent': '타크로리무스(으)로서 0.5 밀리그램', 'note': '일수화물',
            'sourceUrl': worker.DETAIL + '202007585#scroll_02',
        })

    def test_generic_exact_strength_compares_declared_denominator(self):
        row = {**VIAL, 'ACTIVE_NAMES': ('도세탁셀수화물',), 'ACTIVE_MATCH_KIND': 'exact',
               'MATCHED_ACTIVE': ('Docetaxel Hydrate',)}
        reported = {'name': VIAL['ITEM_NAME'], 'maker': VIAL['ENTP_NAME'], 'form': 'INJECTION VIAL',
                    'actives': [ingredient('도세탁셀수화물', declared_strengths=[{
                        'amount': '21.34', 'unit': 'mg', 'basis': '이 약 1mL 중',
                        'equivalent': '도세탁셀무수물(으)로서 20.0 밀리그램', 'note': '삼수화물',
                    }])]}
        with mock.patch.object(worker, 'public_search', return_value=([row], False)):
            with mock.patch.object(worker, 'load_detail', return_value=reported):
                right, _ = worker.search_products('Docetaxel hydrate 21.34 mg/mL', 'generic', 1, '')
                other_denominator, _ = worker.search_products('Docetaxel hydrate 21.34 mg/4mL', 'generic', 1, '')
        self.assertEqual([record['id'] for record in right], ['201003669'])
        self.assertEqual(other_denominator, [])

    def test_generic_exact_strength_reports_bounded_ingredient_checks(self):
        base = {**TABLET, 'ACTIVE_MATCH_KIND': 'exact', 'MATCHED_ACTIVE': ('Acetaminophen',)}
        rows = [{**base, 'ITEM_SEQ': str(202106090 + number)} for number in range(6)]
        request = {'query': 'Acetaminophen 500mg', 'nameType': 'generic', 'page': 1}
        with mock.patch.object(worker, 'public_search', return_value=(rows, True)):
            with mock.patch.object(worker, 'load_detail', side_effect=worker.MFDSUnavailable) as lookup:
                response = worker.search_page(request, '')
        self.assertEqual(lookup.call_count, worker.MAX_STRENGTH_DETAILS)
        self.assertEqual(response['strengthCoverage'], {'unverifiedCount': len(rows)})
        self.assertEqual(response['products'], [])
        self.assertTrue(response['hasMore'])

    def test_qualified_brand_keeps_exact_amount_and_form(self):
        tablet = {**TABLET, 'ITEM_NAME': '타이레놀정500밀리그람', 'ITEM_ENG_NAME': 'Tylenol Tablet 500mg'}
        powder = {**tablet, 'ITEM_SEQ': '202201300', 'ITEM_NAME': '타이레놀산500밀리그램',
                  'ITEM_ENG_NAME': 'Tylenol Powder 500mg'}
        weaker = {**tablet, 'ITEM_SEQ': '202106093', 'ITEM_NAME': '타이레놀정50밀리그람',
                  'ITEM_ENG_NAME': 'Tylenol Tablet 50mg'}
        with mock.patch.object(worker, 'public_search', return_value=([powder, tablet, weaker], False)) as search:
            rows, more = worker.search_products('Tylenol tablet 0.5 g', 'brand', 1, '')
        search.assert_called_once_with('Tylenol', name_type='brand', page=1)
        self.assertEqual([row['id'] for row in rows], ['202106092'])
        self.assertFalse(more)

    def test_korean_compact_retry_follows_empty_official_page(self):
        tablet = {**TABLET, 'ITEM_ENG_NAME': 'Tylenol Tablet 500mg'}
        with mock.patch.object(worker, 'public_search', side_effect=[([], False), ([tablet], False)]) as search:
            rows, more = worker.search_products('타이 레놀 500 밀리 그람', 'brand', 2, '')
        self.assertEqual(search.call_args_list, [
            mock.call('타이 레놀', name_type='brand', page=2),
            mock.call('타이레놀', name_type='brand', page=2),
        ])
        self.assertEqual([row['id'] for row in rows], ['202106092'])
        self.assertFalse(more)

    def test_verified_aliases_are_passed_to_their_official_field(self):
        pairs = [
            ('Neuromis', 'brand', 'Newromis'), ('타이레놀콜드에스', 'brand', '타이레놀콜드-에스'),
            ('파라세타몰', 'generic', '아세트아미노펜'), ('세마글루타이드', 'generic', '세마글루티드'),
            ('Tylenol Cold‑S', 'brand', 'Tylenol Cold-S'),
        ]
        for query, branch, term in pairs:
            with self.subTest(query=query), mock.patch.object(worker, 'public_search', return_value=([], False)) as search:
                worker.search_products(query, branch, 1, '')
                if query == '파라세타몰':
                    self.assertCountEqual(search.call_args_list, [
                        mock.call(query, name_type=branch, page=1),
                        mock.call(term, name_type=branch, page=1),
                    ])
                else:
                    search.assert_called_once_with(term, name_type=branch, page=1)

    def test_unreviewed_numeric_grade_search_uses_full_registered_active_name(self):
        row = {**TABLET, 'ACTIVE_NAMES': ('폴리에틸렌글리콜6000',),
               'ACTIVE_MATCH_KIND': 'exact', 'MATCHED_ACTIVE': ('Polyethylene Glycol 6000',)}
        with mock.patch.object(worker, 'known_material', return_value=None):
            with mock.patch.object(worker, 'public_search', return_value=([row], True)) as search:
                rows, more = worker.search_products('Polyethylene Glycol 6000', 'generic', 2, '')
        search.assert_called_once_with('Polyethylene Glycol 6000', name_type='generic', page=2)
        self.assertEqual(rows[0]['matchedActiveNames'], ['Polyethylene Glycol 6000'])
        self.assertTrue(more)

    def test_plain_reviewed_aliases_use_the_canonical_active_name(self):
        for query, registered in (('글리세롤', '글리세린'), ('만니톨', 'D-만니톨')):
            with self.subTest(query=query):
                raw = {**TABLET, 'ACTIVE_NAMES': (registered,), 'ACTIVE_MATCH_KIND': 'exact',
                       'MATCHED_ACTIVE': (registered,)}
                with mock.patch.object(worker, 'public_search', return_value=([raw], False)) as registry:
                    rows, _ = worker.search_products(query, 'generic', 1, '')
                self.assertCountEqual(registry.call_args_list, [
                    mock.call(query, name_type='generic', page=1),
                    mock.call(registered, name_type='generic', page=1),
                ])
                self.assertEqual(rows[0]['matchedActiveNames'], [registered])

    def test_combined_reviewed_alias_preserves_the_original_product_query(self):
        registered = '글리세린'
        raw = {**TABLET, 'ACTIVE_NAMES': (registered,), 'ACTIVE_MATCH_KIND': 'exact',
               'MATCHED_ACTIVE': (registered,)}
        def search(term, name_type, page):
            return ([raw], False) if name_type == 'generic' else ([], False)
        with mock.patch.object(worker, 'public_search', side_effect=search) as registry:
            rows, _ = worker.search_products('글리세롤', 'both', 1, '')
        self.assertCountEqual(registry.call_args_list, [
            mock.call('글리세린', name_type='generic', page=1),
            mock.call('글리세롤', name_type='generic', page=1),
            mock.call('글리세롤', name_type='brand', page=1),
        ])
        self.assertEqual(rows[0]['matchedActiveNames'], [registered])

    def test_reviewed_active_alias_retains_products_registered_under_original_name(self):
        original = {**TABLET, 'ACTIVE_NAMES': ('만니톨',),
                    'ACTIVE_MATCH_KIND': 'exact', 'MATCHED_ACTIVE': ('만니톨',)}
        canonical = {**TABLET, 'ITEM_SEQ': '202106093', 'ACTIVE_NAMES': ('D-만니톨',),
                     'ACTIVE_MATCH_KIND': 'exact', 'MATCHED_ACTIVE': ('D-만니톨',)}
        def search(term, name_type, page):
            return ([original], False) if term == '만니톨' else ([canonical], False)
        with mock.patch.object(worker, 'public_search', side_effect=search):
            rows, _ = worker.search_products('만니톨', 'generic', 1, '')
        self.assertEqual([row['id'] for row in rows], [original['ITEM_SEQ'], canonical['ITEM_SEQ']])
        self.assertEqual([row['matchedActiveNames'] for row in rows], [['만니톨'], ['D-만니톨']])

    def test_combined_numeric_grade_keeps_product_dose_and_full_ingredient_search(self):
        brand = worker.candidate({**TABLET, 'ITEM_NAME': '테스트정6000', 'ITEM_ENG_NAME': 'Test 6000'})
        active = worker.candidate({**TABLET, 'ITEM_SEQ': '202106093',
                                   'ACTIVE_MATCH_KIND': 'exact', 'MATCHED_ACTIVE': ('Test 6000',)})
        def lookup(term, branch, page, key):
            return ([active], True) if branch == 'generic' else ([brand], False)
        with mock.patch.object(worker, 'known_material', return_value=None):
            with mock.patch.object(worker, 'registry_lookup', side_effect=lookup) as search:
                rows, more = worker.search_products('Test 6000', 'both', 1, '')
        self.assertCountEqual(search.call_args_list, [
            mock.call('Test 6000', 'generic', 1, ''), mock.call('Test', 'brand', 1, ''),
        ])
        self.assertEqual([row['id'] for row in rows], [brand['id'], active['id']])
        self.assertTrue(more)

    def test_registered_active_concentration_is_searched_as_a_whole_name(self):
        name = '글루콘산클로르헥시딘액20%'
        raw = {**TABLET, 'ACTIVE_NAMES': (name,), 'ACTIVE_MATCH_KIND': 'exact', 'MATCHED_ACTIVE': (name,)}
        def search(term, name_type, page):
            return ([raw], False) if term == name and name_type == 'generic' else ([], False)
        for scope in ('generic', 'both'):
            with self.subTest(scope=scope):
                with mock.patch.object(worker, 'known_material', return_value=None):
                    with mock.patch.object(worker, 'public_search', side_effect=search) as registry:
                        with mock.patch.object(worker, 'load_detail') as detail:
                            rows, more = worker.search_products(name, scope, 1, '')
                self.assertEqual(rows[0]['matchedActiveNames'], [name])
                self.assertIn(mock.call(name, name_type='generic', page=1), registry.call_args_list)
                detail.assert_not_called()
                self.assertFalse(more)

    def test_known_active_concentration_uses_its_full_registered_bilingual_name(self):
        query, registered = 'B-Carotene Suspension 30%', 'B-카로틴 현탁액 30%'
        raw = {**TABLET, 'ACTIVE_NAMES': (registered,), 'ACTIVE_MATCH_KIND': 'exact', 'MATCHED_ACTIVE': (query,)}
        def search(term, name_type, page):
            return ([raw], False) if term == query else ([], False)
        with mock.patch.object(worker, 'known_material', return_value=(registered, query)):
            with mock.patch.object(worker, 'public_search', side_effect=search) as registry:
                rows, _ = worker.search_products(query, 'generic', 1, '')
        self.assertEqual(rows[0]['matchedActiveNames'], [query])
        self.assertIn(mock.call(query, name_type='generic', page=1), registry.call_args_list)

    def test_literal_active_lookup_does_not_bypass_a_mismatched_declared_dose(self):
        raw = {**TABLET, 'ACTIVE_MATCH_KIND': 'exact', 'MATCHED_ACTIVE': ('Acetaminophen',)}
        report = {'name': TABLET['ITEM_NAME'], 'maker': TABLET['ENTP_NAME'],
                  'actives': [ingredient('아세트아미노펜', '500', 'mg', '1', '정')]}
        with mock.patch.object(worker, 'public_search', return_value=([raw], False)) as registry:
            with mock.patch.object(worker, 'load_detail', return_value=report):
                rows, more = worker.search_products('Acetaminophen 650mg', 'generic', 1, '')
        self.assertEqual(rows, [])
        self.assertFalse(more)
        self.assertCountEqual(registry.call_args_list, [
            mock.call('Acetaminophen 650mg', name_type='generic', page=1),
            mock.call('Acetaminophen', name_type='generic', page=1),
        ])

    def test_literal_concentration_requires_the_percent_sign_in_the_registered_name(self):
        query = '글루콘산클로르헥시딘액20%'
        raw = {**TABLET, 'ACTIVE_MATCH_KIND': 'exact', 'MATCHED_ACTIVE': (query[:-1],)}
        def search(term, name_type, page):
            return ([raw], False) if term == query else ([], False)
        with mock.patch.object(worker, 'known_material', return_value=None):
            with mock.patch.object(worker, 'public_search', side_effect=search):
                rows, _ = worker.search_products(query, 'generic', 1, '')
        self.assertEqual(rows, [])

    def test_generic_strength_does_not_assign_combo_name_amount_to_an_ingredient(self):
        acetaminophen = {**TABLET, 'ACTIVE_MATCH_KIND': 'exact', 'MATCHED_ACTIVE': ('Acetaminophen',)}
        combo = {**acetaminophen, 'ITEM_SEQ': '202106095', 'ITEM_NAME': '겹침정500밀리그램(아세트아미노펜)',
                 'ACTIVE_NAMES': ('아세트아미노펜', '카페인')}
        with mock.patch.object(worker, 'public_search', return_value=([combo], True)):
            with mock.patch.object(worker, 'load_detail', return_value={
                    'name': combo['ITEM_NAME'], 'maker': combo['ENTP_NAME'], 'form': 'TABLET',
                    'actives': [ingredient('아세트아미노펜', '300', 'mg', '1', '정'),
                                ingredient('카페인', '500', 'mg', '1', '정')]}):
                rows, more = worker.search_products('acetaminophen 500mg', 'generic', 2, '')
        self.assertEqual(rows, [])
        self.assertTrue(more)

    def test_title_qualifiers_preserve_order_and_units(self):
        combinations = [
            ('Twynsta Tablets 40/5 mg', 'Twynsta 40mg/5mg', True),
            ('Twynsta Tablets 40/5 mg', 'Twynsta 5mg/40mg', False),
            ('Twynsta Tablets 40/5 mg', 'Twynsta 5mg', False),
            ('Humalog Kwikpen Injection 100unit/ml', 'Humalog 100 단위/밀리 리터', True),
            ('Humalog Kwikpen Injection 100unit/ml', 'Humalog 100 IU/mL', False),
            ('Oral Liquid 500mg/5mL', 'Oral Liquid 500mg/5mL', True),
            ('Oral Liquid 500mg/5mL', 'Oral Liquid 500mg', False),
            ('Protopic Ointment 0.1%', 'Protopic 0.1 %', True),
            ('Protopic Ointment 0.1%', 'Protopic 1%', False),
            ('Wegovy Pre-filled Pen 0.25(Semaglutide)', 'Wegovy 0.25', True),
            ('Wegovy Pre-filled Pen 0.25(Semaglutide)', 'Wegovy 0.25 mg', False),
        ]
        for title, term, expected in combinations:
            with self.subTest(term=term):
                self.assertEqual(title_matches({'name': worker.localized(title)}, parse_query(term)), expected)

    def test_keyed_search_uses_service_fields_and_only_selects_current_matches(self):
        keyed_row = {**TABLET, 'CANCEL_NAME': '정상', 'CANCEL_DATE': None,
                     'MAIN_ITEM_INGR': '[M040353]아세트아미노펜'}
        payload = {'header': {'resultCode': '00'}, 'body': {'totalCount': 28, 'items': [
            keyed_row, {**keyed_row, 'ITEM_SEQ': '200100001', 'CANCEL_NAME': '취하'},
            {**keyed_row, 'ITEM_SEQ': '200200002', 'ITEM_NAME': '다른의약품'},
        ]}}
        with mock.patch.object(worker, 'build_opener') as opener:
            opener.return_value.open.return_value = io.BytesIO(json.dumps(payload).encode())
            rows, more = worker.keyed_search('타이레놀', 'fixture%2Bkey', 2)
        self.assertEqual([row['ITEM_SEQ'] for row in rows], ['202106092'])
        self.assertEqual(rows[0]['ACTIVE_NAMES'], ('아세트아미노펜',))
        self.assertTrue(more)
        url = urlsplit(opener.return_value.open.call_args.args[0])
        self.assertEqual(url.hostname, 'apis.data.go.kr')
        self.assertEqual(parse_qs(url.query), {
            'serviceKey': ['fixture+key'], 'item_name': ['타이레놀'], 'type': ['json'],
            'pageNo': ['2'], 'numOfRows': [str(worker.PAGE_SIZE)],
        })

    def test_keyed_combined_keeps_public_page_and_matching_names(self):
        public = {**TABLET, 'ACTIVE_MATCH_KIND': 'exact', 'MATCHED_ACTIVE': ('아세트아미노펜',)}
        keyed = {**TABLET, 'ITEM_ENG_NAME': 'Tylenol Tablet 500 mg'}
        extra = {**TABLET, 'ITEM_SEQ': '202106099'}
        with mock.patch.object(worker, 'public_search', return_value=([public], True)) as registry:
            with mock.patch.object(worker, 'keyed_search', return_value=([keyed, extra], False)) as api:
                rows, more = worker.search_products('타이레놀', 'both', 3, 'fixture')
        registry.assert_called_once_with('타이레놀', name_type='both', page=3)
        api.assert_called_once_with('타이레놀', 'fixture', 3)
        self.assertTrue(more)
        self.assertEqual(rows[0]['sourceName'], worker.PUBLIC_SOURCE)
        self.assertEqual(rows[0]['name']['en'], 'Tylenol Tablet 500 mg')
        self.assertEqual(rows[0]['matchedActiveNames'], ['아세트아미노펜'])
        self.assertEqual([row['id'] for row in rows], ['202106092'])

    def test_generic_search_uses_the_registry_even_if_a_key_exists(self):
        with mock.patch.object(worker, 'public_search', return_value=([TABLET], False)) as registry:
            with mock.patch.object(worker, 'keyed_search') as api:
                rows, more = worker.search_products('acetaminophen', 'generic', 1, 'fixture')
        registry.assert_called_once_with('acetaminophen', name_type='generic', page=1)
        api.assert_not_called()
        self.assertFalse(more)
        self.assertEqual(rows[0]['sourceUrl'], worker.DETAIL + '202106092')

    def test_known_registry_identity_preserves_partial_api_strength(self):
        row = {**TABLET, 'MAIN_ITEM_INGR': '[M040353]아세트아미노펜',
               'MATERIAL_NAME': '총량: 1정|성분명: 아세트아미노펜|분량: 500|단위: 밀리그램'}
        with mock.patch.object(worker, 'load_detail', side_effect=worker.MFDSUnavailable):
            with mock.patch.object(worker, 'public_search', return_value=([TABLET], False)):
                with mock.patch.object(worker, 'keyed_search', return_value=([row], False)):
                    result = worker.get_product('202106092', 'fixture')
        self.assertEqual(result['labelStatus'], 'partial')
        self.assertEqual(result['art'], 'neutral')
        self.assertEqual(len(result['ingredients']), 1)
        self.assertEqual(result['ingredients'][0]['amount'], {'en': '500 mg per tablet', 'ko': '1정당 500 mg'})
        self.assertNotIn('indication', result)

    def test_verified_label_preserves_scoped_amounts_unpublished_names_and_role(self):
        reported = {
            'item_code': VIAL['ITEM_SEQ'], 'name': VIAL['ITEM_NAME'], 'maker': VIAL['ENTP_NAME'], 'form': '',
            'actives': [ingredient('도세탁셀수화물', declared_strengths=[{
                'amount': '21.34', 'unit': 'mg', 'basis': '1밀리리터', 'display_basis': '1 mL당',
                'equivalent': '무수 도세탁셀로서 20.0 mg', 'note': '삼수화물',
            }])],
            'excipients': [ingredient('폴리소르베이트80'), ingredient('무수에탄올', declared_strengths=[{
                'amount': '0.395', 'unit': 'g', 'basis': '1 mL', 'display_basis': '1 mL당',
                'equivalent': '', 'note': '', 'source_anchor': 'scroll_05',
                'source_text': '27) 첨가제 : 이 약은 0.395 g/mL의 에탄올(무수)을 포함하고 있다. '
                               '(20 mg/1 mL 바이알: 0.395 g, 80 mg/4 mL 바이알: 1.58 g)',
            }]), ingredient('질소')],
            'label_sections': [{'kind': 'indications', 'anchor': 'scroll_03', 'title': '효능효과',
                                'blocks': [{'heading': '', 'text': '○ 국소적으로 진행된 또는 전이성 유방암'}]}],
        }
        result = worker.product_from_detail(reported, {**VIAL, 'ITEM_ENG_NAME': 'TAXOTERE 1-VIAL INJ'})
        self.assertEqual(result['labelStatus'], 'verified')
        self.assertEqual(result['art'], 'vial')
        self.assertEqual(result['indication'], worker.localized('○ 국소적으로 진행된 또는 전이성 유방암'))
        self.assertEqual(result['indicationSourceUrl'], worker.DETAIL + VIAL['ITEM_SEQ'] + '#scroll_03')
        active, polysorbate, ethanol, nitrogen = result['ingredients']
        self.assertEqual(active['amount'], {'en': '21.34 mg per mL', 'ko': '1 mL당 21.34 mg'})
        self.assertIn('무수 도세탁셀로서 20.0 mg', active['note']['ko'])
        self.assertIsNone(polysorbate['amount'])
        self.assertIsNone(nitrogen['amount'])
        self.assertEqual(ethanol['sourceUrl'], worker.DETAIL + VIAL['ITEM_SEQ'] + '#scroll_05')
        self.assertIn('80 mg/4 mL 바이알: 1.58 g', ethanol['declarations'][0]['sourceText'])

    def test_unknown_item_differs_from_unavailable_registry(self):
        with mock.patch.object(worker, 'load_detail', side_effect=worker.MFDSUnavailable):
            request = {'action': 'detail', 'id': '999999999'}
            with mock.patch.object(worker, 'public_search', return_value=([], False)):
                self.assertEqual(worker.handle(request, '')['status'], 404)
            with mock.patch.object(worker, 'public_search', side_effect=worker.MFDSUnavailable):
                with self.assertRaises(worker.MFDSUnavailable):
                    worker.handle(request, '')
