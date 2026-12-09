from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

from mfds_mobile import ingredient_index
from mfds_mobile import worker
from mfds_mobile.snapshot_search import search_snapshot


class SnapshotSearchTests(TestCase):
    @classmethod
    def setUpClass(cls):
        directory = TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.path = Path(directory.name) / 'snapshot.sqlite3'
        rows = [
            {'A': str(201_000_000 + number), 'B': f'타이레놀정{500 if number < 17 else 650}밀리그램',
             'C': f'Tylenol {500 if number < 17 else 650}mg', 'D': '제조사', 'I': '정상',
             'K': '아세트아미노펜', 'L': '정제수,스테아르산마그네슘', 'O': '완제의약품'}
            for number in range(1, 19)
        ] + [
            {'A': '202000001', 'B': '농도표시정', 'D': '제조사', 'I': '정상',
             'K': '글루콘산클로르헥시딘액20%', 'L': 'D-소르비톨액 70%', 'O': '완제의약품'},
            {'A': '202000002', 'B': '등급표시정', 'D': '제조사', 'I': '정상',
             'K': '히프로멜로오스 2910', 'L': '정제수', 'O': '완제의약품'},
        ]
        with mock.patch.object(ingredient_index, '_export_rows', return_value=rows):
            ingredient_index.build_index(['fixture.xlsx'], cls.path, as_of='2026-12-07', expected_rows=len(rows))

    def search(self, query, scope='all', page=1, product='', aliases=()):
        return search_snapshot(query, scope, page, product, aliases=aliases, path=self.path)

    def test_snapshot_returns_dated_partial_scope_without_live_requests(self):
        request = dict(query='Paracetamol', nameType='generic', page=1, source='snapshot')
        with mock.patch.dict(worker.os.environ, {'MFDS_INGREDIENT_INDEX': str(self.path)}), \
                mock.patch.object(worker, 'public_search', side_effect=AssertionError('live request')):
            result = worker.search_page(request, '')
        self.assertEqual(len(result['products']), 15)
        self.assertEqual(result['snapshot']['asOf'], '2026-12-07')
        self.assertEqual(result['snapshot']['indexedProducts'], 20)
        self.assertTrue(all(row['matchedActiveNames'] == ['아세트아미노펜'] for row in result['products']))
        self.assertTrue(all(row['indexedOn'] == '2026-12-07' for row in result['products']))

    def test_product_name_strength_filters_titles_without_inventing_active_amounts(self):
        rows, _, _ = self.search('Tylenol 650mg')
        self.assertEqual([row['ITEM_SEQ'] for row in rows], ['201000017', '201000018'])
        self.assertTrue(all('MATCHED_ACTIVE' not in row for row in rows))
        self.assertEqual(self.search('아세트아미노펜 500mg', 'generic')[0], [])

    def test_literal_concentrations_and_numeric_grades_remain_distinct(self):
        self.assertEqual(self.search('글루콘산클로르헥시딘액20%', 'generic')[0][0]['ITEM_SEQ'], '202000001')
        self.assertEqual(self.search('글루콘산클로르헥시딘액20', 'generic')[0], [])
        self.assertEqual(self.search('히프로멜로오스 2910', 'generic')[0][0]['ITEM_SEQ'], '202000002')
        self.assertEqual(self.search('히프로멜로오스 291', 'generic')[0], [])
        self.assertEqual(self.search('D-소르비톨액 70%', 'excipient')[0][0]['ITEM_SEQ'], '202000001')

    def test_snapshot_pagination_and_excipient_refinement_are_independent_of_live_order(self):
        first, more, _ = self.search('아세트아미노펜', 'generic')
        final, final_more, _ = self.search('아세트아미노펜', 'generic', 2)
        self.assertTrue(more)
        self.assertFalse(final_more)
        self.assertEqual(len({row['ITEM_SEQ'] for row in first + final}), 18)
        filtered, _, _ = self.search('정제수', 'excipient', product='201000018')
        self.assertEqual([row['ITEM_SEQ'] for row in filtered], ['201000018'])
        self.assertEqual(self.search('정제수', 'excipient', page=3000)[0], [])

    def test_exact_item_code_never_becomes_an_ingredient_query(self):
        rows, _, _ = self.search('201000017')
        self.assertEqual([row['ITEM_SEQ'] for row in rows], ['201000017'])
        self.assertNotIn('MATCHED_ACTIVE', rows[0])
        self.assertNotIn('MATCHED_EXCIPIENTS', rows[0])
