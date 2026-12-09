from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase, mock
from urllib.parse import parse_qs, urlsplit
import os
import sys
import json

# The worker configures the import path for the standalone ZIP's official parsers.
from mfds_mobile import worker
from mfds_mobile import excipients


PRODUCT = {'ITEM_SEQ': '201003669', 'ITEM_NAME': '탁소텔1-바이알주(도세탁셀수화물)',
           'ITEM_ENG_NAME': 'TAXOTERE 1-VIAL INJ', 'ENTP_NAME': '(주)보령'}


class ExcipientSearchTests(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        environment = mock.patch.dict(os.environ, {
            'MFDS_INGREDIENT_INDEX': str(Path(directory.name) / 'ingredient-index.sqlite3'),
        })
        environment.start()
        self.addCleanup(environment.stop)

    def test_roster_uses_whole_labels_and_never_the_truncated_last_token(self):
        self.assertEqual(excipients.listed_excipients('무수에탄올,옥수수전...'), (('무수에탄올',), False))
        self.assertEqual(excipients.listed_excipients('폴리소르베이트80...'), ((), False))
        self.assertEqual(excipients.listed_excipients('에탄올(무수),1,2-펜탄디올,질소'),
                         (('에탄올(무수)', '1,2-펜탄디올', '질소'), True))
        self.assertEqual(excipients.listed_excipients('옥수수전분,유당(일수화물, 분무건...'),
                         (('옥수수전분',), False))

    def test_alias_search_uses_korean_term_and_keeps_exact_source_name(self):
        source = [(PRODUCT, '무수에탄올,폴리소르베이트80,질소...')]
        with mock.patch.object(excipients, 'registry_material_page', return_value=(source, True, 40)) as fetch:
            with mock.patch.object(excipients, 'load_detail') as detail:
                rows, more, unresolved = excipients.search_excipients('Polysorbate 80', 2, '201003669')
        fetch.assert_called_once_with('폴리소르베이트 80', '201003669', 2)
        detail.assert_not_called()
        self.assertEqual(rows[0]['MATCHED_EXCIPIENTS'], ['폴리소르베이트80'])
        self.assertTrue(more)
        self.assertEqual(unresolved, 0)

    def test_public_lexicon_only_uses_exact_bilingual_matches(self):
        def row(ko, en, stand_ko, stand_en):
            columns = ['1', ko, en, '경구', '정제', '10', 'mg', stand_ko, stand_en]
            return '<tr>' + ''.join(f'<td>{value}</td>' for value in columns) + '</tr>'

        html = '<table class="tb_list"><tbody>' + row('겔화전분[I000123]', 'Gelled starch', '겔화전분', 'Gelled starch')
        html += row('가공겔화전분[I000124]', 'Processed gelled starch', '가공겔화전분', 'Processed gelled starch') + '</tbody></table>'
        with mock.patch.object(excipients, 'fetch_html', return_value=html) as fetch:
            actual = excipients.lexical_names('Gelled starch')
        self.assertEqual(parse_qs(urlsplit(fetch.call_args.args[0]).query)['searchGbn'], ['ingrEngName'])
        self.assertEqual(actual[0], '겔화전분')
        self.assertNotIn('가공겔화전분', actual[1])

    def test_source_standard_index_rejects_ambiguous_normalized_names(self):
        source = {'entries': [['만니톨', 'Mannitol'], ['히프로멜로오스2910', 'Hypromellose 2910'],
                              ['유당수화물', 'Lactose'], ['무수유당', 'Ｌａｃｔｏｓｅ']]}
        path = mock.Mock()
        path.read_text.return_value = json.dumps(source)
        index = excipients.standard_name_index(path)
        self.assertEqual(index['mannitol'], ('만니톨', 'Mannitol'))
        self.assertEqual(index['hypromellose2910'], ('히프로멜로오스2910', 'Hypromellose 2910'))
        self.assertNotIn('lactose', index)

    def test_detail_fallback_checks_later_truncated_rows_on_the_same_page(self):
        candidates = [({**PRODUCT, 'ITEM_SEQ': str(201003660 + n)}, '잘린 이름...') for n in range(13)]
        candidates.append(({**PRODUCT, 'ITEM_SEQ': '201003673'}, '에탄올(99.5),질소'))

        def exact_label(code, lang):
            if code == '201003661':
                raise excipients.MFDSUnavailable
            names = [{'name': '무수에탄올'}] if code == '201003672' else []
            return {'name': PRODUCT['ITEM_NAME'], 'maker': PRODUCT['ENTP_NAME'], 'excipients': names}

        with mock.patch.object(excipients, 'registry_material_page', return_value=(candidates, True, 120)):
            with mock.patch.object(excipients, 'filtered_export') as export:
                with mock.patch.object(excipients, 'load_detail', side_effect=exact_label) as lookup:
                    rows, more, unresolved = excipients.search_excipients('Anhydrous ethanol', 1)
        export.assert_not_called()
        self.assertEqual(lookup.call_count, 13)
        self.assertEqual([row['ITEM_SEQ'] for row in rows], ['201003672'])
        self.assertTrue(more)
        self.assertEqual(unresolved, 1)

    def test_product_refinement_does_not_depend_on_public_ingredient_filter(self):
        self.assertEqual(excipients.registry_parameters('질소', '201003669', 1), {
            'searchYn': 'true', 'makeMaterialGb': '01', 'page': 1, 'itemSeq': '201003669',
        })
        source = [(PRODUCT, '무수에탄올,폴리소르베이트80')]
        report = {'name': PRODUCT['ITEM_NAME'], 'maker': PRODUCT['ENTP_NAME'], 'excipients': [{'name': '질소'}]}
        with mock.patch.object(excipients, 'registry_material_page', return_value=(source, False, 1)):
            with mock.patch.object(excipients, 'load_detail', return_value=report) as lookup:
                rows, more, unresolved = excipients.search_excipients('질소', 1, '201003669')
        lookup.assert_called_once_with('201003669', 'ko')
        self.assertEqual(rows[0]['MATCHED_EXCIPIENTS'], ['질소'])
        self.assertEqual((more, unresolved), (False, 0))

    def test_narrow_export_requires_identical_official_product_and_role(self):
        second = {**PRODUCT, 'ITEM_SEQ': '201003668'}
        candidates = [(PRODUCT, '무수에...'), (second, '무수에...')]
        row = {'A': '201003669', 'B': PRODUCT['ITEM_NAME'], 'D': PRODUCT['ENTP_NAME'],
               'I': '정상', 'J': '', 'O': '완제의약품', 'L': '폴리소르베이트80,무수에탄올'}
        export_rows = {'201003669': row, '201003668': {**row, 'A': '201003668', 'D': '다른회사'}}
        other = {'name': PRODUCT['ITEM_NAME'], 'maker': PRODUCT['ENTP_NAME'], 'excipients': []}
        with mock.patch.object(excipients, 'registry_material_page', return_value=(candidates, False, 2)):
            with mock.patch.object(excipients, 'filtered_export', return_value=export_rows) as export:
                with mock.patch.object(excipients, 'load_detail', return_value=other) as lookup:
                    rows, more, unresolved = excipients.search_excipients('무수에탄올', 1)
        export.assert_called_once_with('무수에탄올', '', 2)
        lookup.assert_called_once_with('201003668', 'ko')
        self.assertEqual([item['ITEM_SEQ'] for item in rows], ['201003669'])
        self.assertEqual((more, unresolved), (False, 0))

    def test_combined_page_preserves_active_and_excipient_evidence_for_same_item(self):
        active = worker.candidate({**PRODUCT, 'ACTIVE_MATCH_KIND': 'exact', 'MATCHED_ACTIVE': ('Polysorbate 80',)})
        excipient = {**PRODUCT, 'MATCHED_EXCIPIENTS': ['폴리소르베이트80']}
        with mock.patch.object(worker, 'registry_lookup', return_value=([active], False)) as registry:
            with mock.patch.object(worker, 'search_excipients', return_value=([excipient], True, 2)):
                page = worker.search_page({'query': 'Polysorbate 80', 'nameType': 'all', 'page': 1}, '')
        self.assertIn(mock.call('Polysorbate 80', 'generic', 1, ''), registry.call_args_list)
        self.assertEqual(len(page['products']), 1)
        self.assertEqual(page['products'][0]['matchedActiveNames'], ['Polysorbate 80'])
        self.assertEqual(page['products'][0]['matchedExcipientNames'], ['폴리소르베이트80'])
        self.assertEqual(page['products'][0]['ingredientSourceUrl'], worker.DETAIL + '201003669#scroll_02')
        self.assertEqual(page['coverage'], {'kind': 'verified-label-excipients', 'unverifiedCount': 2})
        self.assertTrue(page['hasMore'])

    def test_all_mode_keeps_strength_search_and_checks_full_excipient_name(self):
        with mock.patch.object(worker, 'search_products', return_value=([], True)) as active:
            with mock.patch.object(worker, 'search_excipients', return_value=([], False, 0)) as excipient:
                page = worker.search_page({'query': '타크로리무스 0.5 mg', 'nameType': 'all', 'page': 3}, '')
        active.assert_called_once_with('타크로리무스 0.5 mg', 'both', 3, '', {})
        excipient.assert_called_once_with('타크로리무스 0.5 mg', 3)
        self.assertEqual(page['products'], [])
        self.assertTrue(page['hasMore'])

    def test_all_mode_finds_excipient_names_containing_a_concentration(self):
        raw = {**PRODUCT, 'MATCHED_EXCIPIENTS': ['D-소르비톨액 70%']}
        with mock.patch.object(worker, 'search_products', return_value=([], False)) as active:
            with mock.patch.object(worker, 'search_excipients', return_value=([raw], False, 0)) as excipient:
                page = worker.search_page({'query': 'D-소르비톨액 70%', 'nameType': 'all', 'page': 1}, '')
        active.assert_called_once_with('D-소르비톨액 70%', 'both', 1, '', {})
        excipient.assert_called_once_with('D-소르비톨액 70%', 1)
        self.assertEqual(page['products'][0]['matchedExcipientNames'], ['D-소르비톨액 70%'])

    def test_complete_index_match_is_dated_and_drives_its_own_pagination(self):
        indexed = {**PRODUCT, 'MATCHED_EXCIPIENTS': ['무수에탄올'], 'INDEX_AS_OF': '2026-12-07'}
        local = mock.Mock(side_effect=[([indexed], False), ([], False), ([indexed], False)])
        module = SimpleNamespace(IndexUnavailable=IOError, search_index=local)
        path = str(Path(__file__).resolve())
        with mock.patch.dict(sys.modules, {'mfds_mobile.ingredient_index': module}):
            with mock.patch.dict(os.environ, {'MFDS_INGREDIENT_INDEX': path}):
                with mock.patch.object(excipients, 'registry_material_page') as live:
                    page = worker.search_page({'query': 'Anhydrous ethanol', 'nameType': 'excipient', 'page': 1}, '')
                    following = excipients.search_excipients('Anhydrous ethanol', 2)
        self.assertEqual(page['products'][0]['indexedOn'], '2026-12-07')
        self.assertEqual(page['coverage']['indexedOn'], '2026-12-07')
        self.assertEqual(following, ([], False, 0))
        self.assertEqual([call.args[1] for call in local.call_args_list], [1, 2, 1])
        self.assertIn('무수에탄올', local.call_args.kwargs['aliases'])
        live.assert_not_called()

    def test_empty_or_unavailable_index_falls_back_to_live(self):
        local = mock.Mock(side_effect=[([], False), IOError('index unavailable')])
        module = SimpleNamespace(IndexUnavailable=IOError, search_index=local)
        with mock.patch.dict(sys.modules, {'mfds_mobile.ingredient_index': module}):
            with mock.patch.dict(os.environ, {'MFDS_INGREDIENT_INDEX': str(Path(__file__).resolve())}):
                with mock.patch.object(excipients, 'registry_material_page', return_value=([], False, 0)) as live:
                    for _ in range(2):
                        self.assertEqual(excipients.search_excipients('Anhydrous ethanol', 1), ([], False, 0))
        self.assertEqual(live.call_count, 2)

    def test_deep_index_page_never_requests_an_unsupported_live_page(self):
        with mock.patch.object(excipients, 'indexed_excipients', return_value=None) as index:
            with mock.patch.object(excipients, 'registry_material_page') as live:
                self.assertEqual(excipients.search_excipients('스테아르산마그네슘', 1500), ([], False, 0))
        index.assert_called_once()
        live.assert_not_called()

    def test_all_mode_keeps_verified_excipients_when_product_source_fails(self):
        row = {**PRODUCT, 'MATCHED_EXCIPIENTS': ['무수에탄올']}
        with mock.patch.object(worker, 'search_products', side_effect=worker.MFDSUnavailable):
            with mock.patch.object(worker, 'search_excipients', return_value=([row], False, 0)):
                page = worker.search_page({'query': '무수에탄올', 'nameType': 'all', 'page': 1}, '')
        self.assertEqual(page['products'][0]['id'], '201003669')
        self.assertTrue(page['coverage']['productSourceUnavailable'])

    def test_all_unreviewed_active_name_also_searches_excipients(self):
        active = worker.candidate({**PRODUCT, 'ACTIVE_MATCH_KIND': 'exact', 'MATCHED_ACTIVE': ('염화나트륨',)})
        excipient = {**PRODUCT, 'ITEM_SEQ': '201003668', 'MATCHED_EXCIPIENTS': ['염화나트륨']}
        with mock.patch.object(worker, 'known_material', return_value=None):
            with mock.patch.object(worker, 'search_products', return_value=([active], False)):
                with mock.patch.object(worker, 'search_excipients', return_value=([excipient], True, 0)) as search:
                    page = worker.search_page({'query': '염화나트륨', 'nameType': 'all', 'page': 1}, '')
        search.assert_called_once_with('염화나트륨', 1)
        self.assertEqual(page['products'][0]['matchedActiveNames'], ['염화나트륨'])
        self.assertEqual(page['products'][1]['matchedExcipientNames'], ['염화나트륨'])
        self.assertTrue(page['hasMore'])

    def test_all_brand_match_still_searches_unreviewed_excipients(self):
        brand = worker.candidate(PRODUCT)
        excipient = {**PRODUCT, 'ITEM_SEQ': '201003668', 'MATCHED_EXCIPIENTS': ['기재성분'],
                     'INDEX_AS_OF': '2026-12-07'}
        with mock.patch.object(worker, 'known_material', return_value=None):
            with mock.patch.object(worker, 'search_products', return_value=([brand], False)):
                with mock.patch.object(worker, 'search_excipients', return_value=([excipient], False, 0)) as search:
                    page = worker.search_page({'query': '기재성분', 'nameType': 'all', 'page': 1}, '')
        search.assert_called_once_with('기재성분', 1)
        self.assertEqual([row['id'] for row in page['products']], ['201003669', '201003668'])
        self.assertEqual(page['products'][1]['matchedExcipientNames'], ['기재성분'])

    def test_unreviewed_excipient_failure_is_reported_even_when_a_brand_matches(self):
        brand = worker.candidate(PRODUCT)
        with mock.patch.object(worker, 'known_material', return_value=None):
            with mock.patch.object(worker, 'search_products', return_value=([brand], False)):
                with mock.patch.object(worker, 'search_excipients', side_effect=worker.MFDSUnavailable):
                    page = worker.search_page({'query': '기재성분', 'nameType': 'all', 'page': 1}, '')
        self.assertEqual(page['products'], [brand])
        self.assertTrue(page['coverage']['sourceUnavailable'])

    def test_all_source_failure_is_not_reported_as_no_matches(self):
        with mock.patch.object(worker, 'search_products', side_effect=worker.MFDSUnavailable):
            with mock.patch.object(worker, 'search_excipients', side_effect=worker.MFDSUnavailable):
                with self.assertRaises(worker.MFDSUnavailable):
                    worker.search_page({'query': '기재성분', 'nameType': 'all', 'page': 1}, '')

    def test_all_mode_continues_index_pages_after_live_registry_limit(self):
        excipient = {**PRODUCT, 'MATCHED_EXCIPIENTS': ['스테아르산마그네슘'], 'INDEX_AS_OF': '2026-12-07'}
        with mock.patch.object(worker, 'search_products') as products:
            with mock.patch.object(worker, 'search_excipients', return_value=([excipient], True, 0)) as search:
                page = worker.search_page({'query': '스테아르산마그네슘', 'nameType': 'all', 'page': 1500}, '')
        products.assert_not_called()
        search.assert_called_once_with('스테아르산마그네슘', 1500)
        self.assertEqual(page['products'][0]['matchedExcipientNames'], ['스테아르산마그네슘'])
        self.assertTrue(page['hasMore'])

    def test_numeric_concentration_name_continues_index_pages_after_registry_limit(self):
        excipient = {**PRODUCT, 'MATCHED_EXCIPIENTS': ['D-소르비톨액 70%']}
        with mock.patch.object(worker, 'search_products') as products:
            with mock.patch.object(worker, 'search_excipients', return_value=([excipient], False, 0)) as search:
                page = worker.search_page({'query': 'D-소르비톨액 70%', 'nameType': 'all', 'page': 1000}, '')
        products.assert_not_called()
        search.assert_called_once_with('D-소르비톨액 70%', 1000)
        self.assertEqual(page['products'][0]['matchedExcipientNames'], ['D-소르비톨액 70%'])

    def test_exact_code_all_search_never_requests_unsupported_registry_page(self):
        with mock.patch.object(worker, 'search_products') as products:
            with mock.patch.object(worker, 'search_excipients') as excipients:
                page = worker.search_page({'query': '201003669', 'nameType': 'all', 'page': 1000}, '')
        products.assert_not_called()
        excipients.assert_not_called()
        self.assertEqual(page, {'products': [], 'page': 1000, 'hasMore': False})
