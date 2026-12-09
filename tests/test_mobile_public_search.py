from pathlib import Path
import sys
from unittest import TestCase, mock


from mfds_mobile import mfds_public


class PublicIngredientSearchTests(TestCase):
    def test_single_character_ingredient_reaches_official_ingredient_field(self):
        for query, field, expected in (
            ('철', 'ingrName1', '철'),
            ('α', 'ingrEngName', 'α'),
            ('中', 'ingrEngName', '中'),
            ('Ａ', 'ingrEngName', 'A'),
        ):
            with self.subTest(query=query):
                with mock.patch.object(mfds_public, '_search_page', return_value=([], True)) as upstream:
                    self.assertEqual(mfds_public.search(query, name_type='generic', page=2), ([], True))
                upstream.assert_called_once_with(field, expected, 2)

    def test_combined_search_preserves_single_character_ingredient_results(self):
        row = {
            'ITEM_SEQ': '200000001', 'ITEM_NAME': '등록품목', 'ENTP_NAME': '제조사',
            'ACTIVE_NAMES': ('철',), 'MATCHED_ACTIVE': ('철',), 'ACTIVE_MATCH_KIND': 'exact',
        }
        with mock.patch.object(mfds_public, '_search_page', return_value=([row], False)) as upstream:
            self.assertEqual(mfds_public.search(' 철 ', name_type='both'), ([row], False))
        upstream.assert_called_once_with('ingrName1', '철', 1)

    def test_empty_punctuation_only_and_oversized_queries_never_reach_upstream(self):
        with mock.patch.object(mfds_public, '_search_page') as upstream:
            for query in ('', '  ', '-', '()', 'α' * 501):
                for name_type in ('generic', 'both'):
                    with self.subTest(query=query, name_type=name_type):
                        self.assertEqual(mfds_public.search(query, name_type=name_type), ([], False))
        upstream.assert_not_called()

    def test_brand_search_keeps_two_character_minimum(self):
        with mock.patch.object(mfds_public, '_search_page') as upstream:
            self.assertEqual(mfds_public.search('철', name_type='brand'), ([], False))
            self.assertEqual(mfds_public.search('가' * 101, name_type='brand'), ([], False))
        upstream.assert_not_called()

    def test_long_registered_ingredient_name_reaches_upstream_without_truncation(self):
        name = '등록성분(' + '가' * 280 + ')'
        with mock.patch.object(mfds_public, '_search_page', return_value=([], False)) as upstream:
            self.assertEqual(mfds_public.search(name, name_type='generic'), ([], False))
        upstream.assert_called_once_with('ingrName1', name, 1)

    def test_reviewed_aliases_preserve_actual_registered_names(self):
        for query, declared, field in (
            ('만니톨', 'D-만니톨', 'ingrName1'),
            ('만니톨', '디-만니톨', 'ingrName1'),
            ('글리세롤', '글리세린', 'ingrName1'),
            ('Mannitol', 'D-Mannitol', 'ingrEngName'),
            ('Macrogol 400', 'Polyethylene Glycol 400', 'ingrEngName'),
            ('FD&C Yellow No. 5', '황색4호', 'ingrName1'),
        ):
            with self.subTest(query=query, declared=declared):
                self.assertEqual(mfds_public._active_matches(declared, field, query), ((declared,), 'exact'))

    def test_reviewed_aliases_do_not_expand_numeric_grades_or_partial_names(self):
        for query, declared, field in (
            ('Macrogol 400', 'Polyethylene Glycol 4000', 'ingrEngName'),
            ('마크로골 400', '폴리에틸렌글리콜4000', 'ingrName1'),
            ('Macrogol 400%', 'Polyethylene Glycol 400', 'ingrEngName'),
            ('Macrogol 4.00', 'Polyethylene Glycol 400', 'ingrEngName'),
            ('만니', 'D-만니톨', 'ingrName1'),
        ):
            with self.subTest(query=query, declared=declared):
                self.assertEqual(mfds_public._active_matches(declared, field, query), ((), None))

    def test_unreviewed_numeric_and_percent_names_keep_their_identity(self):
        for query, declared in (
            ('원료9.5%', '원료95'),
            ('원료9.5%', '원료9.5'),
            ('원료9.5%', '원료95수화물'),
            ('원료9.5%', '원료9.5수화물'),
        ):
            with self.subTest(query=query, declared=declared):
                self.assertEqual(mfds_public._active_matches(declared, 'ingrName1', query), ((), None))
        self.assertEqual(mfds_public._active_matches('원료(9.5%)', 'ingrName1', '원료9.5%'),
                         (('원료(9.5%)',), 'exact'))
