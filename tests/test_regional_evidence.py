from copy import deepcopy
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from composition import parse_spl, strength
from ingredient_map import map_data
from label_safety import safety_model
from medilens_motion import food_panel, ingredient_stage
from medilens_regional import matches, mfds_destination, related_matches
from mfds_live import MFDSUnavailable
from urllib.parse import parse_qs, urlsplit
from medilens_strength import recover
from streamlit.testing.v1 import AppTest

ROOT=Path(__file__).resolve().parents[1]
def fixture(name):
    return parse_spl((ROOT/'tests'/'fixtures'/f'{name}.xml').read_bytes())


def _no_public_results(*args):
    return [], False


class RegionalEvidenceTests(TestCase):
    def test_market_isolation(self):
        for market, strengths in [('KR',[120]),('JP',[30,60]),('IE',[120])]:
            with self.subTest(market=market):
                self.assertEqual([r.mg for r in matches(market,'fexofenadine')], strengths)
        self.assertEqual(matches('JP','Allegra 120 mg'),())
        self.assertEqual(matches('IE','Allegra'),())
        self.assertEqual(matches('KR','metformin'),())
        self.assertEqual(matches('US','fexofenadine'),())
        self.assertIn('0.1%',matches('JP','Allegra 60 mg')[0].adverse[1])
        self.assertNotIn('fruit juice',matches('JP','Allegra 60 mg')[0].avoid[1])
        self.assertIn('112 mg', matches('IE','Telfast')[0].note[1])

    def test_mfds_combo_strengths_stay_separate(self):
        (r,)=matches('KR','197900277')
        self.assertEqual([mg for _,_,mg in r.ingredients],[300,50,150])
        self.assertEqual(len(r.inactive),7)
        self.assertEqual(matches('JP','197900277'),())
        self.assertEqual(matches('KR','게보린정'),(r,))
        self.assertNotIn('589.3',str(r))

    @patch('medilens_regional._mfds_public_lookup', new=_no_public_results)
    def test_mfds_reviewed_ui_uses_shared_map_with_exact_source(self):
        app = AppTest.from_file(str(ROOT/'app.py')).run()
        app.sidebar.radio(key='medilens_workspace').set_value('composition').run()
        app.radio(key='composition_country').set_value('KR').run()
        app.text_input(key='composition_name').set_value('게보린정')
        next(b for b in app.button if b.label == 'Find medicine').click().run()
        with patch('medilens_regional.render_map') as render:
            app.selectbox[-1].select(0).run()
        self.assertFalse(app.exception)
        render.assert_called_once()
        data = map_data(*render.call_args.args)
        self.assertEqual(data['source'], mfds_destination('197900277'))
        self.assertEqual(data['identifierLabel'], 'MFDS item code')
        self.assertEqual(data['identifier'], '197900277')
        self.assertEqual(data['comparison'], {'denominator': 'per tablet', 'maximum': '300'})
        self.assertEqual(
            [node['amount'] for node in data['nodes'] if node['active']],
            ['300 mg · per tablet', '50 mg · per tablet', '150 mg · per tablet'],
        )
        excipients = [node for node in data['nodes'] if not node['active']]
        self.assertEqual(len(excipients), 7)
        self.assertTrue(all(node['category'] == 'excipient' and node['amount'] is None for node in excipients))
        active = [node for node in data['nodes'] if node['active']]
        self.assertEqual([node['cid'] for node in active], [1983, 2519, None])
        self.assertTrue(all(node['image'].startswith('data:image/png;base64,') for node in active[:2]))
        self.assertIsNone(active[2]['image'])
        self.assertTrue(all(node['image'] is None for node in excipients))

    def test_mfds_live_amounts_do_not_supply_unverified_excipients(self):
        row = {
            'ITEM_SEQ': '197900277', 'ITEM_NAME': '게보린정', 'ENTP_NAME': '삼진제약',
            'MAIN_ITEM_INGR': '[M040353]아세트아미노펜',
            'MATERIAL_NAME': '총량 : 1정|성분명 : 아세트아미노펜|분량 : 300|단위 : 밀리그램',
        }
        app = AppTest.from_string(
            'from medilens_regional import _render_mfds_live\n'
            'from streamlit import session_state\n'
            '_render_mfds_live([session_state.record], False, "ko")'
        )
        app.session_state.record = row
        app.run()
        with patch('medilens_regional.render_map') as render, \
                patch('medilens_regional._mfds_public_detail', side_effect=MFDSUnavailable):
            app.selectbox[0].select('197900277').run()
        self.assertFalse(app.exception)
        render.assert_called_once()
        data = map_data(*render.call_args.args)
        self.assertEqual(data['identifierLabel'], '품목기준코드')
        self.assertEqual(data['nodes'][0]['amount'], '300 mg · 1정당')
        self.assertIsNone(data['nodes'][0]['image'])
        self.assertEqual(len(data['nodes']), 1)
        self.assertTrue(any('부형제 목록을 확인하지 못했습니다' in c.value for c in app.caption))

    def test_mfds_allegra_and_enteric_coating_label_names(self):
        (allegra,) = matches('KR', '199801016')
        (aspirin_protect,) = matches('KR', '200108429')
        self.assertEqual(len(allegra.inactive), 12)
        self.assertIn(('콜로이달실리콘디옥사이드', 'Colloidal silicon dioxide'), allegra.inactive)
        self.assertEqual(aspirin_protect.dosage_form[1], 'Enteric-coated tablet')
        self.assertTrue(aspirin_protect.inactive[-1][0].endswith('분산액30%'))

    def test_mfds_links_are_exact_and_encoded(self):
        self.assertEqual(urlsplit(mfds_destination('199801016')).path, '/pbp/CCBBB01/getItemDetail')
        parsed=urlsplit(mfds_destination('타이레놀 & itemSeq=199801016'))
        self.assertEqual(parsed.hostname,'nedrug.mfds.go.kr')
        self.assertEqual(parse_qs(parsed.query),{'itemName':['타이레놀 & itemSeq=199801016'],'searchYn':['true']})
        self.assertEqual(urlsplit(mfds_destination('')).path, '/searchDrug')
        for query, mode, field, expected in (
            ('Allegra', 'brand', 'itemEngName', 'Allegra'),
            ('paracetamol', 'generic', 'ingrEngName', 'acetaminophen'),
            ('이부프로펜', 'generic', 'ingrName1', '이부프로펜'),
        ):
            with self.subTest(query=query, mode=mode):
                target = urlsplit(mfds_destination(query, name_type=mode))
                self.assertEqual(target.path, '/searchDrug')
                self.assertEqual(parse_qs(target.query)[field], [expected])

    def test_strength_safe_fallback(self):
        r=fixture('acetaminophen')
        i=r['products'][0]['ingredients'][0]
        self.assertTrue(i['active'])
        blank={'numerator':dict(value='',unit=''),'denominator':dict(value='',unit='')}
        i['quantity']=deepcopy(blank)
        recover(r)
        self.assertEqual(strength(i),'500 mg / 1 unit')
        self.assertEqual(i['quantity_origin']['code'],'55106-9')
        for rule in ('multi','duplicate','wrong-form','conflicting-text','partial'):
            rr=fixture('acetaminophen'); p=rr['products'][0]; item=p['ingredients'][0]
            item['quantity']=deepcopy(blank)
            panel=next(s for s in rr['sections'] if s['code']=='55106-9')
            if rule=='multi': rr['products'].append(deepcopy(p))
            elif rule=='duplicate': rr['sections'].append(deepcopy(panel))
            elif rule=='wrong-form': p['form']='SOLUTION'
            elif rule=='conflicting-text': panel['text']+=' acetaminophen 325 mg'
            elif rule=='partial': item['quantity']['numerator']['value']='650'
            with self.subTest(rule=rule):
                recover(rr)
                self.assertIsNone(strength(item))
                self.assertNotIn('quantity_origin',item)

    def test_water_and_juice_stay_separate(self):
        r=fixture('fexofenadine')
        html=food_panel(safety_model(r,r['products'][0]),'en')
        self.assertIn('not to take it with fruit juices',html)
        self.assertIn('Use water as directed',html)
        self.assertIn('kidney-disease',html)
        self.assertIn(r['setid'],html)

    def test_particles_and_source_only_inactives(self):
        r=fixture('excedrin'); items=r['products'][0]['ingredients']
        html=ingredient_stage([i for i in items if i['active']], 'en', [i for i in items if not i['active']])
        self.assertEqual(html.count('class="ml-atom"'),12)
        self.assertIn('Amount not disclosed',html)
        self.assertIn('Atomic count'.lower(),html)
        self.assertIn('Listed inactive ingredients',html)
        self.assertNotIn('data:image/svg',html)

    def test_regional_ui_requires_choice_and_preserves_unknown(self):
        app=AppTest.from_file(str(ROOT/'app.py')).run()
        app.sidebar.radio(key='medilens_workspace').set_value('composition').run()
        app.radio(key='composition_country').set_value('JP').run()
        app.text_input[0].set_value('fexofenadine')
        next(b for b in app.button if b.label=='Find medicine').click().run()
        self.assertFalse(app.exception)
        self.assertFalse(any('ml-atom-burst' in m.value for m in app.markdown))
        app.selectbox[-1].select(1).run()
        self.assertFalse(app.exception)
        html=next(m.value for m in app.markdown if 'ml-atom-burst' in m.value)
        self.assertIn('60 mg',html)
        self.assertNotIn('120 mg',html)
        self.assertIn('not a dosing instruction',html)

    def test_reviewed_japan_and_ireland_open_the_same_animated_map(self):
        for market, strength, label, agency, source_host in (
            ('JP', 30, '4490023F2020', 'PMDA', 'www.pmda.go.jp'),
            ('IE', 120, 'PA23180/003/002', 'HPRA', 'www.hpra.ie'),
        ):
            with self.subTest(market=market), patch('medilens_regional.render_map') as render:
                app = AppTest.from_string(
                    'from medilens_regional import render_regional\n'
                    f'render_regional({market!r}, "en", "fexofenadine")'
                ).run()
                render.assert_not_called()
                app.selectbox[0].select(0).run()
                self.assertFalse(app.exception)
                render.assert_called_once()
                data = map_data(*render.call_args.args)
                self.assertEqual(data['identifier'], label)
                self.assertEqual(urlsplit(data['source']).hostname, source_host)
                self.assertIn(agency, data['sourceLabel'])
                self.assertTrue(data['artwork'].startswith('data:image/png;base64,'))
                self.assertEqual(len(data['nodes']), 1)
                self.assertEqual(data['nodes'][0]['name'], 'Fexofenadine hydrochloride')
                self.assertEqual(data['nodes'][0]['amount'], f'{strength} mg · per tablet')
                self.assertTrue(any('verified excipient list' in item.value for item in app.caption))


def test_korea_partial_brand_lookup_is_not_product_confirmation():
    assert [r.id for r in matches("KR", "게보")] == ["197900277"]
    assert [r.id for r in matches("KR", "   게 보 린 ")] == ["197900277"]
    assert [r.id for r in matches("KR", "알레그")] == ["199801016"]
    assert not matches("KR", "게보린캡슐")
    assert not matches("KR", "알레그라 180")
    assert not matches("KR", "게")
    assert not matches("KR", "19790027")
    assert not matches("JP", "게보")

@patch('medilens_regional._mfds_public_lookup', new=_no_public_results)
def test_search_term_is_reused_without_substituting_market():
    app = AppTest.from_file(str(ROOT/'app.py')).run()
    app.sidebar.radio(key='medilens_workspace').set_value('composition').run()
    app.radio(key='composition_country').set_value('KR').run()
    app.text_input(key='composition_name').set_value('펙소페나딘')
    next(b for b in app.button if b.label == 'Find medicine').click().run()
    assert len(app.selectbox[-1].options) == 1
    assert '120' in app.selectbox[-1].options[0]
    assert not any('ml-atom-burst' in m.value for m in app.markdown)
    app.radio(key='composition_country').set_value('JP').run()
    assert app.text_input(key='composition_name').value == '펙소페나딘'
    assert len(app.selectbox[-1].options) == 2
    assert all('120' not in label for label in app.selectbox[-1].options)
    assert not any('ml-atom-burst' in m.value for m in app.markdown)
    app.radio(key='composition_country').set_value('IE').run()
    assert len(app.selectbox[-1].options) == 1 and 'Telfast' in app.selectbox[-1].options[0]
    with patch('composition_ui.search', return_value={'data': [], 'metadata': {}}) as us:
        app.radio(key='composition_country').set_value('US').run()
    us.assert_called_once_with('fexofenadine', '', 'manufacturer', 1)
    assert not any('ml-atom-burst' in m.value for m in app.markdown)
    assert {x.id for x in matches('KR', '아세트아미노펜')} == {'197900277', '200810700', '202106092'}
    assert not app.exception

@patch('medilens_regional._mfds_public_lookup', new=_no_public_results)
def test_default_all_country_search_never_sends_unmapped_hangul_to_dailymed():
    app = AppTest.from_file(str(ROOT/'app.py')).run()
    app.sidebar.radio(key='medilens_workspace').set_value('composition').run()
    assert app.radio(key='composition_country').value == 'ALL'
    with patch('composition_ui.search') as us:
        app.text_input(key='composition_name').set_value('게보')
        next(b for b in app.button if b.label == 'Find medicine').click().run()
        us.assert_not_called()
    assert [x.value for x in app.text if '게보린정' in x.value]
    app.button(key='ml_open_KR').click().run()
    assert app.radio(key='composition_country').value == 'KR'
    assert app.text_input(key='composition_name').value == '게보'
    assert not app.exception
    assert len(app.selectbox[-1].options) == 1

@patch('medilens_regional._mfds_public_lookup', new=_no_public_results)
def test_all_country_overview_preserves_korea_fallback_for_unknown_name():
    app = AppTest.from_file(str(ROOT/'app.py')).run()
    app.sidebar.radio(key='medilens_workspace').set_value('composition').run()
    with patch('composition_ui.search') as us:
        app.text_input(key='composition_name').set_value('임의미등록품목정')
        next(b for b in app.button if b.label == 'Find medicine').click().run()
        us.assert_not_called()
    assert any('itemName=' in x.proto.url for x in app.get('link_button'))
    assert not app.exception

@patch('medilens_regional._mfds_public_lookup', new=_no_public_results)
def test_penzal_name_suggestion_requires_pack_match_and_has_exact_formula():
    (r,) = matches('KR', '펜잘큐정')
    assert (r.id, [i[2] for i in r.ingredients]) == ('200810700', [300, 50, 200])
    assert r.ingredients[-1][1] == 'Ethenzamide'
    assert matches('KR', '펜잘') == (r,)
    assert not matches('KR', '펜잘정')
    assert related_matches('KR', '펜잘정') == (r,)
    assert not related_matches('JP', '펜잘정')
    assert not related_matches('KR', '펜잘이알')
    app = AppTest.from_file(str(ROOT/'app.py')).run()
    app.sidebar.radio(key='medilens_workspace').set_value('composition').run()
    app.text_input(key='composition_name').set_value('펜잘정')
    next(b for b in app.button if b.label == 'Find medicine').click().run()
    assert any('펜잘큐정' in x.value and 'Related product' in x.value for x in app.text)
    app.button(key='ml_open_KR').click().run()
    assert not any('ml-atom-burst' in m.value for m in app.markdown)
    assert 'Related product' in app.selectbox[-1].options[0]
    app.selectbox[-1].select(0).run()
    html = next(m.value for m in app.markdown if 'ml-atom-burst' in m.value)
    assert all(v in html for v in ['300 mg','50 mg','200 mg','Ethenzamide'])
    assert 'Isopropylantipyrine' not in html
    assert not app.exception

def test_korean_brand_and_active_synonyms_do_not_merge_labels():
    def ids(q):
        return {r.id for r in matches('KR', q)}
    for q in ('아세트아미노펜','ACETAMINOPHEN','Paracetamol','파라세타몰'):
        assert ids(q) == {'197900277','200810700','202106092'}
    for q in ('카페인','caffeine','caffeine anhydrous','무수카페인'):
        assert ids(q) == {'197900277','200810700'}
    for q in ('펜잘큐정','Penzal Q Tablet','PENZAL-Q'):
        assert ids(q) == {'200810700'}
    for q in ('게보린정','Geborin Tablet'):
        assert ids(q) == {'197900277'}
    for q in ('타이레놀정500밀리그램','Tylenol 500 mg Tablet'):
        assert ids(q) == {'202106092'}
    for q in ('Tylenol 650 mg','Penzal Q capsule','caffeine citrate','caffeine hydrate','타이레놀시럽','199303108'):
        assert not ids(q)

# Expected item IDs are from each official label, not from a matched name.
KR_SEARCH_CASES = {
    'aspirin': {'200108429','200008591'}, '아스피린': {'200108429','200008591'},
    'ACETYLSALICYLIC ACID': {'200108429','200008591'}, ' 아세틸 살리실산 ': {'200108429','200008591'},
    'Bayer Aspirin': {'200108429','200008591'},
    'Aspirin Protect Tab. 100mg': {'200108429'}, '아스피린프로텍트정100밀리그램': {'200108429'},
    'Bayer Aspirin Protect 100 mg': {'200108429'}, '200108429': {'200108429'},
    'Ａｓｐｉｒｉｎ　500 ｍｇ': {'200008591'}, '바이엘아스피린정500밀리그람': {'200008591'},
    '200008591': {'200008591'}, 'Aspirin 81 mg': set(), 'Aspirin 100 mg capsule': set(),
    '살리실산': set(), 'salicylic acid': set(), 'Aspirin Protect 500 mg': set(),
    'aspirin 325': set(), '20010842': set(),
    '아세트아미노펜': {'197900277','200810700','202106092'},
    'Acetaminophen': {'197900277','200810700','202106092'},
    'paRaCetamol': {'197900277','200810700','202106092'},
    '카페인무수물': {'197900277','200810700'}, 'caffeine anhydrous': {'197900277','200810700'},
    'Caffeine hydrate': set(), '카페인수화물': set(),
    '게보': {'197900277'}, 'Geborin Tablet': {'197900277'}, '게보린캡슐': set(),
    'PENZAL-Q': {'200810700'}, '펜잘큐정': {'200810700'}, '펜잘정': set(),
    'Tylenol 500 mg film-coated tablet': {'202106092'}, '타이레놀정500밀리그램': {'202106092'},
    '타이레놀시럽': set(), '199303108': set(),
    'FEXOFENADINE HYDROCHLORIDE': {'199801016'}, '펙소페나딘 염산염': {'199801016'},
    'Allegra Tablet 120 mg': {'199801016'}, '알레그라180mg': set(),
}

def test_korean_search_validation_matrix():
    for query, expected in KR_SEARCH_CASES.items():
        found = matches('KR', query)
        assert {item.id for item in found} == expected, query
        assert len(found) == len(expected), query
        assert all(item.market == 'KR' and item.link.startswith('https://nedrug.mfds.go.kr/') for item in found), query
    assert not matches('JP', 'Bayer Aspirin')
    assert not matches('IE', 'aspirin')
    assert [x.id for x in related_matches('KR', '펜잘정')] == ['200810700']

@patch('medilens_regional._mfds_public_lookup', new=_no_public_results)
def test_aspirin_switch_keeps_strength_and_label_specific_meal_instruction():
    a = AppTest.from_file(str(ROOT/'app.py')).run()
    a.sidebar.radio(key='medilens_workspace').set_value('composition').run()
    a.radio(key='composition_country').set_value('KR').run()
    a.text_input(key='composition_name').set_value('aspirin')
    next(b for b in a.button if b.label == 'Find medicine').click().run()
    assert not any('ml-atom-burst' in m.value for m in a.markdown)
    assert len(a.selectbox[-1].options) == 2
    for i, code, amount, meal in [(0, '200108429', '100 mg', True), (1, '200008591', '500 mg', False)]:
        a.selectbox[-1].select(i).run()
        card = next(m.value for m in a.markdown if 'ml-atom-burst' in m.value)
        assert amount in card
        assert ('before food with plenty of water' in card) is meal
        assert any(code in b.proto.url for b in a.get('link_button'))
        assert not a.exception

# Each cell independently checks regulator item identity, not merely a nonempty hit.
CROSS_MARKET_SEARCH = (
    ('KR', 'Acetaminophen 500 mg', ('202106092',)),
    ('KR', '파라세타몰 500밀리그램', ('202106092',)),
    ('KR', 'Acetaminophen tablet 300 mg', ('197900277', '200810700')),
    ('KR', '카페인 50 mg', ('197900277', '200810700')),
    ('KR', 'acetylsalicylic acid 100 mg', ('200108429',)),
    ('KR', '아세틸살리실산 500 mg', ('200008591',)),
    ('KR', '에텐자미드 200 mg', ('200810700',)),
    ('KR', 'Propyphenazone 150 mg', ('197900277',)),
    ('KR', 'ＡＳＰＩＲＩＮ　ＴＡＢＬＥＴ　１００．０ｍｇ', ('200108429',)),
    ('KR', 'Tylenol 500.0 mg tablet', ('202106092',)),
    ('KR', '500 mg paracetamol', ('202106092',)),
    ('KR', 'Allegra 1.20mg', ()),
    ('KR', 'Aspirin Protect Tablet 100 mg', ('200108429',)),
    ('KR', '타이레놀 500밀리그람', ('202106092',)),
    ('KR', 'Penzal Q Tab.', ('200810700',)),
    ('KR', 'Geb', ('197900277',)),
    ('KR', 'Fexofenadine HCl 120 mg', ('199801016',)),
    ('JP', 'Fexofenadine Hydrochloride 60 mg', ('4490023F1024',)),
    ('JP', 'Allegra tablet', ('4490023F2020','4490023F1024')),
    ('JP', 'Allegra tablet 30 mg', ('4490023F2020',)),
    ('IE', '펙소페나딘 염산염 120 mg', ('PA23180/003/002',)),
    ('IE', 'Telfast Tablet 120 mg', ('PA23180/003/002',)),
    ('IE', 'Allegra tablet', ()),
    ('JP', 'Allegra 120.0 mg', ()),
    ('KR', '아스피린 1.00mg', ()),
    ('KR', 'Tylenol 5.00mg', ()),
    ('KR', 'Tylenol 5.00', ()),
    ('KR', 'aspirin 1,00mg tablet', ()),
    ('KR', 'aspirin 0100000mg tablet', ()),
    ('KR', 'Aspirin 100 mg capsule', ()),
    ('KR', 'Aspirin 100 mg ER', ()),
    ('KR', 'Aspirin Protect Tablet 500 mg', ()),
    ('KR', 'salicylic acid 100 mg', ()),
    ('KR', 'caffeine citrate 50 mg', ()),
    ('KR', 'Penzal Q 300 mg', ()),
    ('KR', 'Fexofenadine HCl 180 mg', ()),
    ('KR', 'aspirin 100 mcg', ()),
    ('IE', 'fexofenadine 120 mg', ()),
)

def test_cross_market_strength_search_matrix():
    for market, text, expected in CROSS_MARKET_SEARCH:
        rows = matches(market, text)
        assert tuple(r.id for r in rows) == expected, (market, text, rows)
        assert all(r.market == market for r in rows)


@patch('medilens_regional._mfds_public_lookup', new=_no_public_results)
def test_regional_label_is_not_carried_into_new_query():
    app = AppTest.from_file(str(ROOT/'app.py')).run()
    app.sidebar.radio(key='medilens_workspace').set_value('composition').run()
    app.radio(key='composition_country').set_value('KR').run()
    for q in ('aspirin', '아스피린'):
        app.text_input(key='composition_name').set_value(q)
        next(b for b in app.button if b.label == 'Find medicine').click().run()
        assert not any('ml-atom-burst' in m.value for m in app.markdown)
        app.selectbox[-1].select(0).run()
        assert any('ml-atom-burst' in m.value for m in app.markdown)
    assert not app.exception


@patch('medilens_regional._mfds_public_lookup', new=_no_public_results)
def test_us_search_normalizes_full_width_and_bilingual_terms():
    for query, expected in [(' Ｔｙｌｅｎｏｌ ', 'Tylenol'), ('아세틸 살리실산', 'aspirin'),
                            (' ＰＡＲＡＣＥＴＡＭＯＬ ', 'acetaminophen'), ('펙소페나딘 염산염', 'fexofenadine hydrochloride')]:
        app = AppTest.from_file(str(ROOT/'app.py')).run()
        app.sidebar.radio(key='medilens_workspace').set_value('composition').run()
        with patch('composition_ui.search', return_value={'data': [], 'metadata': {}}) as us:
            app.text_input(key='composition_name').set_value(query)
            next(b for b in app.button if b.label == 'Find medicine').click().run()
        us.assert_called_once_with(expected, '', 'manufacturer', 1)
        assert not app.exception
