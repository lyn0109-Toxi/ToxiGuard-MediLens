from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from streamlit.testing.v1 import AppTest
from ingredient_map import map_data
from medilens_regional import format_mfds_candidate, matches, related_matches
from mfds_live import MFDSUnavailable


class RegionalSearchModeTests(TestCase):
    def test_product_names_and_codes_do_not_find_ingredient_matches(self):
        cases = (
            ('KR', 'Penzal Q Tablet', ['200810700']),
            ('KR', '게보', ['197900277']),
            ('KR', '199801016', ['199801016']),
            ('JP', 'Allegra 60 mg', ['4490023F1024']),
            ('IE', 'Telfast', ['PA23180/003/002']),
        )
        for market, query, expected in cases:
            with self.subTest(market=market, query=query):
                self.assertEqual([r.id for r in matches(market, query, name_type='brand')], expected)
                self.assertEqual(matches(market, query, name_type='generic'), ())

    def test_active_ingredient_queries_keep_market_scope(self):
        cases = (
            ('KR', '파라세타몰', ['197900277', '200810700', '202106092']),
            ('KR', 'Fexofenadine hydrochloride', ['199801016']),
            ('JP', '펙소페나딘', ['4490023F2020', '4490023F1024']),
            ('IE', 'fexofenadine', ['PA23180/003/002']),
        )
        for market, query, expected in cases:
            with self.subTest(market=market, query=query):
                self.assertEqual([r.id for r in matches(market, query, name_type='generic')], expected)
                self.assertEqual(matches(market, query, name_type='brand'), ())

    def test_related_brand_stays_distinct_from_exact_and_ingredient(self):
        self.assertEqual(matches('KR', '펜잘정', name_type='brand'), ())
        self.assertEqual([r.id for r in related_matches('KR', '펜잘정', name_type='brand')], ['200810700'])
        self.assertEqual(related_matches('KR', '펜잘정', name_type='generic'), ())

    def test_registry_next_page_and_exact_choice_preserve_source_scope(self):
        row = {
            'ITEM_SEQ': '123456789', 'ITEM_NAME': '예시정', 'ENTP_NAME': '예시제약',
            'ITEM_ENG_NAME': 'Example Ibuprofen Tablet',
            'ACTIVE_MATCH_KIND': 'related', 'MATCHED_ACTIVE': ('Ibuprofen Sodium',),
        }
        ingredient = {
            'name': '이부프로펜',
            'quantity': {
                'numerator': {'value': '200', 'unit': 'mg'},
                'denominator': {'value': '1', 'unit': 'tablet'},
            },
        }
        detail = {
            'item_code': row['ITEM_SEQ'], 'name': row['ITEM_NAME'], 'maker': row['ENTP_NAME'],
            'actives': [ingredient], 'excipients': [], 'form': 'TABLET',
        }
        app = AppTest.from_string(
            "from medilens_regional import render_regional\n"
            "render_regional('KR', 'en', 'Ibuprofen', name_type='generic')"
        )

        def lookup(query, name_type, page):
            self.assertEqual((query, name_type), ('Ibuprofen', 'generic'))
            return ([], True) if page == 1 else ([row], False)

        with patch('medilens_regional._mfds_public_lookup', side_effect=lookup):
            with patch('medilens_regional._mfds_public_detail', return_value=detail) as load, \
                    patch('medilens_regional.render_map') as render:
                app.run()
                self.assertFalse(app.selectbox)
                app.button(key='ml_mfds_next').click().run()
                self.assertIsNone(app.selectbox[0].value)
                self.assertIn('Example Ibuprofen Tablet (예시정)', app.selectbox[0].options[0])
                self.assertIn('Registered active (related form): Ibuprofen Sodium', app.selectbox[0].options[0])
                load.assert_not_called()
                app.selectbox[0].select(row['ITEM_SEQ']).run()
                load.assert_called_once_with(row['ITEM_SEQ'], 'en')
                korean_name = format_mfds_candidate(row, 'ko')
                self.assertIn('등록 성분(관련 형태): Ibuprofen Sodium', korean_name)
                self.assertNotIn('Example Ibuprofen Tablet', korean_name)
                self.assertEqual(app.subheader[0].value, 'Example Ibuprofen Tablet (예시정)')
                self.assertTrue(any('Registered active (related form): Ibuprofen Sodium' in item.value
                                    for item in app.caption))
                data = map_data(*render.call_args.args)
                self.assertEqual(data['identifier'], row['ITEM_SEQ'])
                self.assertEqual(data['nodes'][0]['amount'], '200 mg · per tablet')
                self.assertEqual(data['missingAmountLabel'], 'Amount not verified')
                product, record, _ = render.call_args.args
                self.assertEqual(map_data(product, record, 'ko')['missingAmountLabel'], '함량 확인 필요')
                self.assertIsNone(map_data(product, {**record, 'evidence_kind': 'reviewed'})['missingAmountLabel'])
            with patch('medilens_regional._mfds_public_detail', side_effect=MFDSUnavailable), \
                    patch('medilens_regional.render_map') as render:
                app.run()
                render.assert_not_called()
                self.assertTrue(any('could not be verified' in warning.value for warning in app.warning))
                self.assertTrue(any(row['ITEM_SEQ'] in link.proto.url for link in app.get('link_button')))
        self.assertFalse(app.exception)

    def test_english_ingredient_fallback_retains_the_query(self):
        root = Path(__file__).resolve().parents[1]
        for lookup in (dict(return_value=([], False)), dict(side_effect=MFDSUnavailable)):
            with self.subTest(lookup=lookup), \
                    patch('medilens_regional._mfds_public_lookup', **lookup), \
                    patch('composition_ui.search', return_value={'data': [], 'metadata': {}, 'url': 'fixture'}):
                app = AppTest.from_file(str(root / 'app.py')).run()
                app.sidebar.radio(key='medilens_workspace').set_value('composition').run()
                app.text_input(key='composition_name').set_value('amoxicillin')
                app.segmented_control(key='composition_name_type').set_value('generic')
                next(button for button in app.button if button.label == 'Find medicine').click().run()
                for country in ('ALL', 'KR'):
                    app.radio(key='composition_country').set_value(country).run()
                    links = [urlsplit(item.proto.url) for item in app.get('link_button')]
                    self.assertTrue(any(
                        link.hostname == 'nedrug.mfds.go.kr' and link.path == '/searchDrug'
                        and parse_qs(link.query).get('ingrEngName') == ['amoxicillin'] for link in links
                    ))
                    self.assertEqual(app.text_input(key='composition_name').value, 'amoxicillin')
                    self.assertFalse(app.exception)

    def test_selected_exact_alias_shows_the_registered_active(self):
        row = {
            'ITEM_SEQ': '123456789', 'ITEM_NAME': '예시정', 'ENTP_NAME': '예시제약',
            'ACTIVE_MATCH_KIND': 'exact', 'MATCHED_ACTIVE': ('Acetaminophen',),
        }
        app = AppTest.from_string(
            "from medilens_regional import _render_mfds_public\n"
            "from streamlit import session_state\n"
            "_render_mfds_public([session_state.row], 'en', 1, 'paracetamol', 'generic')"
        )
        app.session_state.row = row
        with patch('medilens_regional._mfds_public_detail', side_effect=MFDSUnavailable):
            app.run()
            self.assertNotIn('Acetaminophen', app.selectbox[0].options[0])
            app.selectbox[0].select(row['ITEM_SEQ']).run()
        self.assertIn('Registered active: Acetaminophen', [item.value for item in app.caption])
        self.assertFalse(app.exception)

    def test_qualified_strength_reaches_the_map_without_an_unverified_active_notice(self):
        row = {
            'ITEM_SEQ': '202007585', 'ITEM_NAME': '뉴로미스캡슐0.5밀리그램(타크로리무스수화물)',
            'ENTP_NAME': '품목 제조사',
        }
        declared = [{
            'amount': '0.51', 'unit': 'mg', 'basis': '1캡슐(110.01 밀리그램) 중',
            'display_basis': 'per capsule', 'equivalent': '타크로리무스(으)로서 0.5 밀리그램',
            'note': '일수화물',
        }]
        empty = {'numerator': {'value': '', 'unit': ''}, 'denominator': {'value': '', 'unit': ''}}
        detail = {
            'item_code': row['ITEM_SEQ'], 'name': row['ITEM_NAME'], 'form': 'CAPSULE',
            'actives': [{'name': '타크로리무스수화물', 'quantity': empty, 'declared_strengths': declared}],
            'excipients': [{'name': '히프로멜로오스', 'quantity': empty}],
            'label_sections': [{
                'kind': 'precautions', 'title': '사용상의주의사항', 'anchor': 'scroll_05',
                'blocks': [{'heading': '6. 상호작용', 'text': (
                    '(5) 자몽주스 : 자몽주스 섭취시 이 약의 혈중농도가 상승하여 '
                    '신장애 등의 이상반응이 발현될 가능성이 있다.'
                )}],
            }],
        }
        app = AppTest.from_string(
            "from medilens_regional import _render_mfds_public\n"
            "from streamlit import session_state\n"
            "_render_mfds_public([session_state.row], 'en', 1, 'tacrolimus', 'generic')"
        )
        app.session_state.row = row
        with patch('medilens_regional._mfds_public_detail', return_value=detail), \
                patch('medilens_regional.render_map') as render:
            app.run()
            self.assertFalse(any('Grapefruit juice can raise drug levels' in item.value for item in app.markdown))
            app.selectbox[0].select(row['ITEM_SEQ']).run()
        self.assertFalse(app.exception)
        self.assertFalse(app.info)
        data = map_data(*render.call_args.args)
        self.assertEqual(data['nodes'][0]['declaredStrengths'], declared)
        self.assertIsNone(data['nodes'][0]['bar'])
        self.assertEqual(data['nodes'][1]['declaredStrengths'], [])
        self.assertIsNone(data['nodes'][1]['amount'])
        self.assertIsNone(data['comparison'])
        summary = next(item.value for item in app.markdown if 'class="label-safety mfds-label-safety"' in item.value)
        self.assertIn('Grapefruit juice can raise drug levels', summary)
        self.assertIn('itemSeq=202007585#scroll_05', summary)

    def test_unavailable_detail_shows_only_official_registry_active_names(self):
        row = {
            'ITEM_SEQ': '202201785', 'ITEM_NAME': '리벨서스정', 'ENTP_NAME': '제조사',
            'ACTIVE_NAMES': ('세마글루티드',),
        }
        app = AppTest.from_string(
            "from medilens_regional import _render_mfds_public\n"
            "from streamlit import session_state\n"
            "_render_mfds_public([session_state.row], 'en', 1, 'semaglutide', 'generic')"
        )
        app.session_state.row = row
        with patch('medilens_regional._mfds_public_detail', side_effect=MFDSUnavailable), \
                patch('medilens_regional.render_map') as render:
            app.run()
            render.assert_not_called()
            app.selectbox[0].select(row['ITEM_SEQ']).run()
        render.assert_called_once()
        self.assertFalse(app.exception)
        product, record, lang = render.call_args.args
        self.assertEqual(record['evidence_kind'], 'registry')
        data = map_data(product, record, lang)
        self.assertIsNone(data['artwork'])
        self.assertTrue(data['fallbackArtwork'].startswith('data:image/png;base64,'))
        self.assertEqual(data['identifier'], row['ITEM_SEQ'])
        self.assertEqual([n['name'] for n in data['nodes']], ['세마글루티드'])
        self.assertIsNone(data['nodes'][0]['amount'])
        self.assertIn('search listing', data['sourceDetails'])
