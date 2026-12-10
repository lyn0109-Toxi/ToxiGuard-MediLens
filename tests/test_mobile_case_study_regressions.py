"""Regressions from the actual mobile ingredient study, 2026-12-09."""
from html import escape
import json
from pathlib import Path
from unittest import TestCase, mock

from mfds_mobile import worker
from mfds_mobile import excipients
from mfds_mobile.mfds_public import _active_matches
from mfds_mobile.mfds_public_detail import _display_form, parse_detail
from mfds_mobile.search_queries import parse_query


FIXTURES = json.loads((Path(__file__).parent / 'fixtures/case-study-forms-2026-12-09.json').read_text())


def ingredient(name, amount, count='1', denominator='정'):
    return {'name': name, 'quantity': {
        'numerator': {'value': amount, 'unit': 'mg'},
        'denominator': {'value': count, 'unit': denominator}}}


class IngredientCaseStudyTests(TestCase):
    def test_actual_snapshot_english_aliases_match_the_same_korean_records(self):
        for english, korean, expected_id in (
            ('Tacrolimus hydrate', '타크로리무스수화물', '202007585'),
            ('Semaglutide', '세마글루티드', '202201737'),
            ('Fexofenadine HCl', '펙소페나딘염산염', None),
        ):
            with self.subTest(english=english), mock.patch.object(worker, 'public_search', side_effect=AssertionError('snapshot must not use live')):
                def page(term):
                    return worker.search_page(dict(query=term, nameType='generic', page=1, source='snapshot'), '')
                en, ko = page(english), page(korean)
                self.assertEqual([p['id'] for p in en['products']], [p['id'] for p in ko['products']])
                self.assertTrue(en['products'])
                self.assertEqual(en['snapshot']['asOf'], '2026-12-07')
                self.assertEqual(en['snapshot']['indexedProducts'], 33984)
                self.assertTrue(all('matchedStrengthDeclarations' not in p for p in en['products']))
                if expected_id:
                    self.assertIn(expected_id, [p['id'] for p in en['products']])

    def test_titanium_names_match_whole_registry_names_without_amounts(self):
        results = []
        for term in ('Titanium dioxide', '산화티탄', '이산화티탄', '이산화티타늄'):
            page = worker.search_page(dict(query=term, nameType='excipient', page=1, source='snapshot'), '')
            self.assertTrue(page['products'])
            results.append([p['id'] for p in page['products']])
            self.assertTrue(all(p.get('matchedExcipientNames') for p in page['products']))
        self.assertTrue(all(row == results[0] for row in results[1:]))
        self.assertEqual(_active_matches('산화티탄혼합물', 'ingrName1', 'Titanium dioxide'), ((), None))

    def test_macrogol_4000_does_not_merge_with_400_or_an_unreviewed_grade(self):
        for scope in ('generic', 'excipient'):
            def ids(term):
                result = worker.search_page(dict(query=term, nameType=scope, page=1, source='snapshot'), '')
                return [p['id'] for p in result['products']]
            english = ids('Macrogol 4000')
            self.assertTrue(english)
            self.assertEqual(english, ids('폴리에틸렌글리콜4000'))
        for target in ('Polyethylene Glycol 400', '폴리에틸렌글리콜400', '폴리에틸렌글리콜40000'):
            self.assertEqual(_active_matches(target, 'ingrEngName', 'Macrogol 4000'), ((), None))
        self.assertNotEqual(excipients.known_material('Macrogol 400'), excipients.known_material('Macrogol 4000'))

    def test_hydrate_and_hydrochloride_aliases_do_not_become_base_chemical_aliases(self):
        self.assertNotIn('Tacrolimus', excipients.known_material('Tacrolimus hydrate'))
        self.assertNotIn('Fexofenadine', excipients.known_material('Fexofenadine HCl'))


class QualifiedIngredientTests(TestCase):
    def row(self, match='exact'):
        return dict(id='197900277', name=worker.localized('Combination 300mg', '복합정300밀리그램'),
                    maker='제조사', activeNames=['아세트아미노펜', '카페인'],
                    matchedActiveNames=['Acetaminophen'], match=match,
                    sourceUrl=worker.DETAIL + '197900277')

    def detail(self):
        row = self.row()
        return dict(name=row['name']['ko'], maker=row['maker'], form='TABLET',
                    actives=[ingredient('카페인', '50'), ingredient('아세트아미노펜', '300')])

    def test_combo_matches_the_requested_ingredient_even_when_not_first(self):
        row, detail, coverage = self.row(), self.detail(), {}
        with mock.patch.object(worker, 'load_detail', return_value=detail):
            matched = worker.filter_active_strengths([row], parse_query('Acetaminophen 300mg tablet'), coverage)
        self.assertEqual([item['id'] for item in matched], [row['id']])
        self.assertEqual(matched[0]['matchedStrengthDeclarations'][0]['amount'], '300')
        self.assertEqual(matched[0]['matchedStrengthDeclarations'][0]['basis'], '1정당')
        self.assertEqual(coverage, {'unverifiedCount': 0})

    def test_combo_does_not_borrow_another_ingredient_or_title_amount(self):
        with mock.patch.object(worker, 'load_detail', return_value=self.detail()):
            self.assertEqual(worker.filter_active_strengths([self.row()], parse_query('Acetaminophen 50mg'), {}), [])
            self.assertEqual(worker.filter_active_strengths([self.row()], parse_query('Acetaminophen 500mg'), {}), [])

    def test_combo_keeps_declared_denominator_and_mismatched_identity_unverified(self):
        row, detail = self.row(), self.detail()
        detail['form'] = 'ORAL LIQUID'
        detail['actives'][1] = ingredient('아세트아미노펜', '300', '100', 'mL')
        with mock.patch.object(worker, 'load_detail', return_value=detail):
            self.assertEqual(worker.filter_active_strengths([row], parse_query('Acetaminophen 300mg/mL'), {}), [])
            found = worker.filter_active_strengths([row], parse_query('Acetaminophen 300mg/100mL'), {})
            self.assertEqual(found[0]['matchedStrengthDeclarations'][0]['basis'], '100 mL당')
        detail['maker'] = '다른회사'
        coverage = {}
        with mock.patch.object(worker, 'load_detail', return_value=detail):
            self.assertEqual(worker.filter_active_strengths([row], parse_query('Acetaminophen 300mg'), coverage), [])
        self.assertEqual(coverage['unverifiedCount'], 1)

    def test_related_salt_title_is_not_a_confirmed_declared_strength(self):
        row = dict(id='199801016', name=worker.localized('Fexofenadine tablet 120mg'), maker='회사',
                   activeNames=['펙소페나딘염산염'], matchedActiveNames=['Fexofenadine hydrochloride'],
                   match='related', sourceUrl=worker.DETAIL + '199801016')
        coverage = {}
        with mock.patch.object(worker, 'load_detail') as source:
            self.assertEqual(worker.filter_active_strengths([row], parse_query('Fexofenadine 120mg'), coverage), [])
        source.assert_not_called()
        self.assertEqual(coverage, {'unverifiedCount': 1})
        with mock.patch.object(worker, 'registry_lookup', return_value=([row], False)):
            names, _ = worker.search_products('Fexofenadine', 'generic', 1, '')
        self.assertEqual(names, [row])
        self.assertNotIn('matchedStrengthDeclarations', names[0])


class SourceFormTests(TestCase):
    def test_real_official_title_appearance_and_directions_resolve_forms(self):
        wanted = {'202200525': 'ORAL SUSPENSION', '200308579': 'INJECTION VIAL',
                  '200710605': 'INTRAVENOUS SOLUTION'}
        for record in FIXTURES:
            identity, code = record['identity'], record['itemID']
            headers = dict(제품명=identity['제품명'][0], 업체명=identity['업체명'][0],
                           품목기준코드=code, 성상=identity['성상'][0], **{'전문/일반': identity['전문/일반'][0]})
            table = '<table class="dr_table_type1">' + ''.join(
                f'<tr><th>{escape(k)}</th><td>{escape(v)}</td></tr>' for k, v in headers.items()) + '</table>'
            scripts = ''.join('<script>\nvar aasda = ' + json.dumps(row) + ';\n</script>' for row in record['rawCompositionRows'])
            content = table + '<div id="scroll_02"><h3 class="cont_title2">원료약품 및 분량</h3>' + scripts + '</div>'
            if record['directions']:
                content += '<div class="info_sec _preview" id="scroll_04"><h3>용법용량</h3><div class="info_box" id="_ud_doc">' + ''.join(
                    '<p>' + escape(text) + '</p>' for text in record['directions']) + '</div></div>'
            detail = parse_detail(content.encode(), code, 'ko')
            self.assertEqual(detail['form'], wanted[code])
            normalized = worker.product_from_detail(detail, None)
            self.assertNotEqual(normalized['form']['en'], 'Form unverified')

    def test_millilitres_alone_never_imply_a_route_or_vial(self):
        self.assertEqual(_display_form('시험액', ['무색 투명한 액'], ''), '')
        self.assertEqual(_display_form('시험현탁액', ['백색의 현탁액'], ''), '')
        self.assertEqual(_display_form('시험현탁액', ['백색의 현탁액'], '', directions=['다른 약을 복용한다.']), '')
        self.assertEqual(_display_form('시험주', ['무색 투명한 액'], '', directions=['다른 약을 정맥주사한다.']), '')
        self.assertEqual(_display_form('시험주', ['백색 분말'], '', directions=['정맥주사한다.']), '')
        self.assertEqual(_display_form('시험주', ['바이알에 든 주사액'], 'TABLET'), '')
        self.assertEqual(_display_form('시험점안현탁액', ['백색의 현탁액'], '', directions=['복용한다.']), 'OPHTHALMIC DROPS')
