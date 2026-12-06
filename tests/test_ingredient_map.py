import copy
import unittest
from base64 import b64decode
from pathlib import Path
from composition import parse_spl,chart_groups
from ingredient_evidence import inactive_evidence
from ingredient_map import map_data, render_map
from composition_visuals import dose_visual_html,excipient_visual_html
from streamlit.testing.v1 import AppTest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]

def record():return parse_spl((ROOT/'tests/fixtures/mucinex-solution.xml').read_bytes(),retrieved_at='2026-10-16T00:00:00Z')
class MapTests(unittest.TestCase):
    def test_mucinex_label_and_normalized(self):
        r=record();p=r['products'][0]
        self.assertEqual([i['amount'] for i in chart_groups(p['ingredients'],'label')['mg / 20 mL']],[650,20,400,10])
        self.assertEqual([i['amount'] for i in chart_groups(p['ingredients'])['mg / mL']],[32.5,1,20,.5])
        self.assertEqual(p['ndc'],'63824-548');self.assertIsNone(p['manufacturer'])
        self.assertEqual(r['version'],'9')
    def test_map_basis_and_structure(self):
        r=record();p=r['products'][0];d=map_data(p,r)
        active=[n for n in d['nodes'] if n['active']]
        self.assertEqual(len(active),4);self.assertEqual(active[0]['amount'],'650 mg · per 20 mL')
        self.assertTrue(active[0]['image'].startswith('data:image/png;base64,'));self.assertIsNone(active[1]['image'])
        self.assertEqual(active[0]['formula'], 'C8H9NO2')
        self.assertIsNone(active[1]['formula'])
        self.assertEqual(active[1]['moiety'],'DEXTROMETHORPHAN');self.assertEqual(active[1]['basis'],'DEXTROMETHORPHAN HYDROBROMIDE')
        self.assertEqual(map_data(p,r,basis='normalized')['nodes'][0]['amount'],'32.5 mg · per mL')

    def test_map_categories_follow_structured_and_narrative_evidence(self):
        parsed = record()
        data = map_data(parsed['products'][0], parsed)
        nodes = {node['name']: node for node in data['nodes']}
        self.assertEqual(nodes['ACETAMINOPHEN']['category'], 'active')
        citrate = nodes['TRISODIUM CITRATE DIHYDRATE']
        self.assertEqual(citrate['category'], 'excipient')
        self.assertEqual(citrate['status'], 'Conditional · see narrative')
        self.assertIsNone(citrate['amount'])
        self.assertIsNone(citrate['original'])
        self.assertEqual(nodes['flavor']['category'], 'narrative')
        self.assertIsNone(nodes['flavor']['image'])
        icons = data['categoryIcons']
        self.assertEqual(set(icons), {'active', 'excipient', 'narrative'})
        for category, icon in icons.items():
            media_type, encoded = icon.split(',', 1)
            self.assertEqual(media_type, 'data:image/png;base64')
            self.assertEqual(b64decode(encoded), (ROOT / 'assets/ingredient-icons' / f'{category}.png').read_bytes())

    def test_map_comparison_uses_a_shared_labeled_scale(self):
        parsed = parse_spl((ROOT / 'tests/fixtures/excedrin.xml').read_bytes())
        product = parsed['products'][0]
        data = map_data(product, parsed, 'ko')
        self.assertEqual(data['comparison'], {'denominator': '1정당', 'maximum': '250'})
        self.assertEqual([node['bar']['fraction'] for node in data['nodes'] if node['active']], [1, 1, .26])
        self.assertTrue(all(node['bar'] is None for node in data['nodes'] if not node['active']))

        parsed = record()
        product = parsed['products'][0]
        product['ingredients'][1]['quantity']['denominator']['value'] = '5'
        label_data = map_data(product, parsed)
        self.assertIsNone(label_data['comparison'])
        self.assertTrue(all(node['bar'] is None for node in label_data['nodes']))
        normalized = map_data(product, parsed, basis='normalized')
        self.assertEqual(normalized['comparison'], {'denominator': 'per mL', 'maximum': '32.5'})
        self.assertAlmostEqual(normalized['nodes'][1]['bar']['fraction'], 4 / 32.5)

    def test_map_does_not_borrow_a_scale_for_an_entry_without_basis(self):
        parsed = parse_spl((ROOT / 'tests/fixtures/excedrin.xml').read_bytes())
        product = parsed['products'][0]
        original = next(ingredient for ingredient in product['ingredients'] if ingredient['active'])
        product['ingredients'].append({**original, 'basis': None})
        data = map_data(product, parsed)
        matching = [node for node in data['nodes'] if node['name'] == original['name']]
        self.assertEqual(matching[0]['bar']['fraction'], 1)
        self.assertIsNone(matching[1]['bar'])
        self.assertEqual(matching[1]['amount'], matching[1]['original'])

    def test_illustrations_match_form_and_label_route(self):
        illustrations = [('excedrin', 'tablet'), ('mucinex-solution', 'oral-liquid'), ('artificial-tears', 'eye-drops')]
        for example, filename in illustrations:
            with self.subTest(example=example):
                parsed = parse_spl((ROOT / 'tests/fixtures' / f'{example}.xml').read_bytes())
                artwork = map_data(parsed['products'][0], parsed)['artwork']
                media_type, encoded = artwork.split(',', 1)
                self.assertEqual(media_type, 'data:image/png;base64')
                expected = (ROOT / 'assets/dosage-forms' / f'{filename}.png').read_bytes()
                self.assertEqual(b64decode(encoded), expected)
                self.assertTrue(expected.startswith(b'\x89PNG\r\n\x1a\n'))

        parsed = record()
        product = parsed['products'][0]
        capsule = map_data({**product, 'form': 'CAPSULE, EXTENDED RELEASE'}, parsed)['artwork']
        self.assertEqual(b64decode(capsule.split(',', 1)[1]), (ROOT / 'assets/dosage-forms/capsule.png').read_bytes())
        for routes in ([], ['INTRAVENOUS'], ['ORAL', 'INTRAVENOUS'], ['ORAL', '']):
            with self.subTest(routes=routes):
                self.assertIsNone(map_data({**product, 'routes': routes}, parsed)['artwork'])
        self.assertIsNone(map_data({**product, 'form': 'PATCH'}, parsed)['artwork'])

    def test_explicit_regional_forms_have_matching_illustrations(self):
        parsed = record()
        product = {**parsed['products'][0], 'routes': []}
        for form, filename in (
            ('INJECTION PEN', 'injection-pen'),
            ('ORAL LIQUID', 'oral-liquid'),
            ('OPHTHALMIC DROPS', 'eye-drops'),
            ('TOPICAL CREAM', 'topical'),
            ('TOPICAL OINTMENT', 'topical'),
        ):
            with self.subTest(form=form):
                data = map_data({**product, 'form': form}, parsed)
                self.assertEqual(
                    b64decode(data['artwork'].split(',', 1)[1]),
                    (ROOT / 'assets' / 'dosage-forms' / f'{filename}.png').read_bytes(),
                )
                self.assertIsNone(data['fallbackArtwork'])
        generic = ROOT / 'assets' / 'dosage-forms' / 'generic-form.png'
        for form in ('', 'INJECTION', 'DROPS', 'SOLUTION', 'SUSPENSION'):
            with self.subTest(form=form):
                data = map_data({**product, 'form': form}, parsed)
                self.assertIsNone(data['artwork'])
                if generic.is_file():
                    self.assertEqual(b64decode(data['fallbackArtwork'].split(',', 1)[1]), generic.read_bytes())
                else:
                    self.assertIsNone(data['fallbackArtwork'])

    def test_regional_source_metadata_and_component_keys(self):
        us_record = parse_spl((ROOT / 'tests' / 'fixtures' / 'acetaminophen.xml').read_bytes())
        product = us_record['products'][0]
        cases = (
            ('MFDS', '199801016', 'https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=199801016',
             'MFDS item code', '품목기준코드', 'Official MFDS product record'),
            ('PMDA', '4490023F1024', 'https://www.pmda.go.jp/PmdaSearch/iyakuDetail/780069_4490023F1024_1_25',
             'PMDA product code', 'PMDA 품목 코드', 'Original PMDA label'),
            ('HPRA', 'PA23180/003/002', 'https://www.hpra.ie/find-a-medicine/for-human-use/authorised-medicines/details/17989',
             'HPRA authorization number', 'HPRA 허가번호', 'Official HPRA product record'),
        )
        for agency, code, url, english_id, korean_id, source_label in cases:
            with self.subTest(agency=agency):
                regional = {'agency': agency, 'item_code': code, 'source_url': url, 'evidence_kind': 'reviewed'}
                data = map_data(product, regional)
                self.assertEqual(data['identifier'], code)
                self.assertEqual(data['identifierLabel'], english_id)
                self.assertEqual(data['source'], url)
                self.assertEqual(data['sourceLabel'], source_label)
                self.assertIn(agency, data['sourceDetails'])
                self.assertEqual(data['nodes'][0]['original'], '500 mg per tablet')
                korean = map_data(product, regional, 'ko')
                self.assertEqual(korean['identifierLabel'], korean_id)
                self.assertEqual(korean['nodes'][0]['original'], '1정당 500 mg')
                capsule = map_data({**product, 'form': 'CAPSULE'}, regional, 'ko')
                self.assertEqual(capsule['nodes'][0]['original'], '1캡슐당 500 mg')
                self.assertIsNone(data['missingAmountLabel'])
                with patch('ingredient_map.component') as component:
                    render_map(product, regional)
                    self.assertEqual(component.return_value.call_args.kwargs['key'],
                                     f'ingredient-map-{agency.lower()}-reviewed-{code}')
        original = map_data(product, us_record)
        self.assertEqual(original['identifierLabel'], 'NDC')
        self.assertEqual(original['sourceLabel'], 'Original DailyMed label')
        self.assertEqual(original['nodes'][0]['original'], '500 mg / 1 unit')

    def test_mfds_registry_is_labeled_as_active_names_without_amounts(self):
        regional = {
            'agency': 'MFDS', 'item_code': '123456789', 'evidence_kind': 'registry',
            'source_url': 'https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq=123456789',
        }
        product = {
            'name': 'Name-only fixture', 'form': '',
            'ingredients': [{
                'name': 'Listed active', 'active': True, 'basis': None,
                'quantity': {'numerator': {'value': '', 'unit': ''}, 'denominator': {'value': '', 'unit': ''}},
            }],
        }
        for lang, detail, unknown in (
            ('en', 'MFDS search listing · active names', 'Amount not verified'),
            ('ko', '식약처 검색 목록 · 주성분명', '함량 확인 필요'),
        ):
            with self.subTest(lang=lang):
                data = map_data(product, regional, lang)
                self.assertEqual(data['sourceDetails'], detail)
                self.assertEqual(data['missingAmountLabel'], unknown)
                self.assertIsNone(data['comparison'])
                self.assertIsNone(data['nodes'][0]['amount'])
                self.assertIsNone(data['nodes'][0]['original'])
                self.assertIsNone(data['nodes'][0]['bar'])

    def test_narrative_qualifiers_and_no_fuzzy_identity(self):
        r=record();p=r['products'][0];rows=inactive_evidence(p,r['inactive_narrative'])
        citrate=next(i for i in rows if i['name']=='TRISODIUM CITRATE DIHYDRATE')
        self.assertEqual(citrate['presence'],'conditional');self.assertIn('[may contain this ingredient]',citrate['narrative'][0])
        glycerin=next(i for i in rows if i['name']=='GLYCERIN');self.assertEqual(glycerin['narrative'],['glycerin (soy)'])
        flavor=next(i for i in rows if i['name']=='flavor');self.assertEqual(flavor['origin'],'narrative-only');self.assertIsNone(flavor['unii'])
        water=next(i for i in rows if i['name']=='purified water');self.assertEqual(water['origin'],'narrative-only')
        html=excipient_visual_html(p,'en',r['inactive_narrative']);self.assertIn('conditional',html);self.assertIn('flavor',html)
    def test_denominators_not_combined(self):
        p=record()['products'][0];p=copy.deepcopy(p);p['ingredients'][1]['quantity']['denominator']['value']='5'
        groups=chart_groups(p['ingredients'],'label');self.assertEqual(set(groups),{'mg / 20 mL','mg / 5 mL'})
        with self.assertRaises(ValueError):chart_groups(p['ingredients'],'unsupported')
    def test_missing_narrative_and_many_nodes(self):
        r=record();p=r['products'][0];self.assertEqual(len(inactive_evidence(p,[])),14)
        p=copy.deepcopy(p);p['ingredients']=[{**p['ingredients'][0],'name':'Synthetic '+str(j),'unii':None} for j in range(18)]
        r['inactive_narrative']=[];d=map_data(p,r,'ko');self.assertEqual(len(d['nodes']),18);self.assertTrue(all(x['image'] is None for x in d['nodes']))
    def test_ui_default_label_and_switch(self):
        r=record();a=AppTest.from_string("from composition_ui import render_composition\nrender_composition('en')").run()
        a.radio(key='composition_country').set_value('US').run()
        a.session_state['ml_search_parameters']=('Example', '', 'manufacturer', 1)
        a.session_state['composition_results']={'data':[{'setid':r['setid'],'title':r['title']}],'metadata':{},'url':'mucinex'}
        a.session_state['composition_label_mucinex']=0;a.session_state['composition_product_'+r['setid']]=0
        with patch('composition_ui.label',return_value=r):
            a.run();self.assertFalse(a.exception)
            basis=next(x for x in a.radio if x.label=='Amount display basis');self.assertEqual(basis.value,'label')
            self.assertTrue(any('650 mg per 20 mL' in m.value for m in a.markdown))
            basis.set_value('normalized').run();self.assertFalse(a.exception)
            self.assertTrue(any('32.5 mg per mL' in m.value for m in a.markdown))
        self.assertTrue(any('Advanced evidence' in e.label for e in a.expander))
    def test_reference_basis_is_visible_on_map_card(self):
        r=parse_spl((ROOT/'tests/fixtures/metoprolol-er.xml').read_bytes())
        node=map_data(r['products'][0],r)['nodes'][0]
        self.assertEqual(node['name'],'METOPROLOL SUCCINATE')
        self.assertEqual(node['basis'],'METOPROLOL TARTRATE')
        js=(ROOT/'ingredient_map_assets/map.js').read_text()
        self.assertIn("n.active&&n.basis!==n.name",js)
        self.assertIn("'Strength basis: ')+n.basis",js)

    def test_text_only_rendering_contract(self):
        js=(ROOT/'ingredient_map_assets/map.js').read_text()
        self.assertNotIn('innerHTML',js);self.assertIn('textContent=text',js)
        self.assertIn("dialog.addEventListener('cancel'",js);self.assertIn("origin.focus()",js)
if __name__=='__main__':unittest.main()
