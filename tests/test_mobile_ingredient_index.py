from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

from mfds_mobile import ingredient_index


class IngredientIndexPagingTests(TestCase):
    @classmethod
    def setUpClass(cls):
        directory = TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.index = Path(directory.name) / 'ingredients.sqlite3'
        source_size = 15_001
        source_rows = (
            {
                'A': str(200_000_000 + number), 'B': '정제', 'D': '제조사',
                'I': '정상', 'L': '스테아르산마그네슘', 'O': '완제의약품',
            }
            for number in range(source_size)
        )
        with mock.patch.object(ingredient_index, '_export_rows', return_value=source_rows):
            ingredient_index.build_index(
                ['official-fixture.xlsx'], cls.index, as_of='2026-12-07', expected_rows=source_size,
            )

    def search(self, page):
        rows, more = ingredient_index.search_index('스테아르산마그네슘', page, path=self.index)
        return [row['ITEM_SEQ'] for row in rows], more

    def test_index_pages_continue_after_999_until_last_match(self):
        prior, prior_more = self.search(999)
        later, later_more = self.search(1000)
        final, final_more = self.search(1001)
        self.assertTrue(prior_more)
        self.assertTrue(later_more)
        self.assertFalse(final_more)
        self.assertEqual(len(prior), 15)
        self.assertEqual(later, [str(code) for code in range(200_014_985, 200_015_000)])
        self.assertEqual(final, ['200015000'])
        self.assertEqual(int(prior[-1]) + 1, int(later[0]))

    def test_last_supported_page_is_3000(self):
        self.assertEqual(self.search(3000), ([], False))
        for page in (0, True, 3001):
            with self.subTest(page=page), self.assertRaisesRegex(ValueError, 'Invalid page'):
                self.search(page)

    def test_long_active_query_can_pass_through_the_excipient_index(self):
        # Combined search sends the same full name to both roles. An absent long
        # active name must produce no excipient matches, not fail the whole search.
        self.assertEqual(ingredient_index.search_index('가' * 300, 1, path=self.index), ([], False))
        with self.assertRaisesRegex(ValueError, 'Invalid ingredient lookup'):
            ingredient_index.search_index('가' * 501, 1, path=self.index)
