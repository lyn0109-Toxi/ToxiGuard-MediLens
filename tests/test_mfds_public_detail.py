import json
import unittest
from unittest.mock import patch
from urllib.request import Request

from mfds_live import MFDSUnavailable
from mfds_public_detail import _DetailRedirect, load_detail, parse_detail


CODE = '200400463'
DETAIL = f'https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetail?itemSeq={CODE}'
CACHE = f'https://nedrug.mfds.go.kr/pbp/CCBBB01/getItemDetailCache?cacheSeq={CODE}aupdateTs2026-11-06+14%3A31%3A39.0b'
IBUPROFEN = {
    'itemSeq': CODE, 'ingrName': '이부프로펜',
    'ingrMainName': '유효성분 : 이부프로펜',
    'ingrSubName': '첨가제 : 정제수,포비돈,정제수,청색1호(브릴리안트블루FCF, 표기)',
    'totqyCont': '1캡슐(570 밀리그램) 중-', 'ingrTotqy': '200.00', 'ingrUnitName': '밀리그램',
    'ingrInfo': None, 'remark': None,
}


def page(*rows, code=CODE, name='이지엔6애니연질캡슐(이부프로펜)', category='일반의약품', status='', appearance=''):
    scripts = ''.join(
        f'<script>/*<![CDATA[*/\nvar aasda = {json.dumps(row)};\n/*]]>*/</script>' for row in rows
    )
    return f"""
        <table class="s-dr_table dr_table_type1">
            <tr><th>제품명</th><td><span>{name}</span></td></tr>
            <tr><th>품목기준코드</th><td>{code}</td></tr>
            <tr><th>업체명</th><td><button>(주)대웅제약</button></td></tr>
            <tr><th>전문/일반</th><td>{category}</td></tr>
            <tr><th>성상</th><td>{appearance}</td></tr>
            {status}
        </table>
        <div class="info_sec notPkInfo scroll_02" id="scroll_02">
            <div class="sec_top"><h3 class="cont_title2">원료약품 및 분량</h3></div>
            <table class="tb_base"><tbody><tr>{scripts}</tr></tbody></table>
        </div>
    """.encode()


class MFDSPublicDetailTests(unittest.TestCase):
    def test_exact_capsule_and_source_declared_excipients(self):
        for lang, basis in (('ko', '캡슐'), ('en', 'capsule')):
            with self.subTest(lang=lang):
                data = parse_detail(page(IBUPROFEN), CODE, lang)
                self.assertEqual(data['name'], '이지엔6애니연질캡슐(이부프로펜)')
                self.assertEqual(data['maker'], '(주)대웅제약')
                self.assertEqual(data['form'], 'CAPSULE')
                self.assertEqual(data['actives'], [{
                    'name': '이부프로펜',
                    'quantity': {'numerator': {'value': '200.00', 'unit': 'mg'},
                                 'denominator': {'value': '1', 'unit': basis}},
                }])
                self.assertEqual([i['name'] for i in data['excipients']],
                                 ['정제수', '포비돈', '청색1호(브릴리안트블루FCF, 표기)'])
                self.assertFalse(any(i['quantity']['numerator']['value'] for i in data['excipients']))

    def test_cream_preserves_literal_basis_and_complex_ingredients_stay_unquantified(self):
        cream = dict(IBUPROFEN, totqyCont='이 약 100그램 중', ingrTotqy='5.00', ingrUnitName='그램')
        data = parse_detail(page(cream, name='검증용 크림'), CODE, 'en')
        self.assertEqual(data['form'], '')
        self.assertEqual(data['actives'][0]['quantity'],
                         {'numerator': {'value': '5.00', 'unit': 'g'},
                          'denominator': {'value': '100', 'unit': 'g'}})
        for uncertain in (
            {'totqyCont': '한 용기 중'}, {'ingrTotqy': '200~250'},
            {'ingrTotqy': '0.00'}, {'ingrInfo': '무수물로써 190 mg'},
            {'remark': '두 층 중 한 층만 해당'}, {'ingrUnitName': '역가단위'},
        ):
            with self.subTest(uncertain=uncertain):
                data = parse_detail(page(dict(cream, **uncertain)), CODE, 'en')
                self.assertEqual(data['actives'][0]['name'], '이부프로펜')
                self.assertEqual(data['actives'][0]['quantity'],
                                 {'numerator': {'value': '', 'unit': ''}, 'denominator': {'value': '', 'unit': ''}})

    def test_mixed_bases_duplicate_rows_and_unknown_roster_never_combine(self):
        mix = '유효성분 : 이부프로펜,덱시부프로펜'
        ibuprofen = dict(IBUPROFEN, ingrMainName=mix)
        dex = dict(ibuprofen, ingrName='덱시부프로펜')
        for rows in ((ibuprofen, dict(dex, totqyCont='1정 중')), (ibuprofen, dex, dex),
                     (ibuprofen, dict(dex, ingrMainName='유효성분 : 덱시부프로펜'))):
            with self.subTest(rows=rows):
                data = parse_detail(page(*rows), CODE, 'ko')
                self.assertEqual([i['name'] for i in data['actives']], ['이부프로펜', '덱시부프로펜'])
                self.assertTrue(all(not i['quantity']['numerator']['value'] for i in data['actives']))

    def test_labeled_tablet_and_injection_pen_forms_survive_unresolved_strengths(self):
        r = dict(IBUPROFEN, ingrName='세마글루티드', ingrMainName='유효성분 : 세마글루티드',
                 remark='제조 관련 참고 사항')
        tablets = [
            dict(r, totqyCont=f'1정({weight} 밀리그램) 중-', ingrTotqy=amount)
            for weight, amount in [('400.7', '3'), ('404.7', '7'), ('411.7', '14')]
        ]
        tablet = parse_detail(page(*tablets, name='리벨서스정(세마글루티드)',
                                   appearance='흰색내지 미황색의 타원형 정제'), CODE, 'en')
        self.assertEqual(tablet['form'], 'TABLET')
        self.assertEqual(len(tablet['actives']), 1)
        self.assertEqual(tablet['actives'][0]['quantity']['numerator']['value'], '')

        pens = [
            dict(r, totqyCont=f'1프리필드펜({volume} 밀리리터) 중-', ingrTotqy=amount)
            for volume, amount in [('1.5', '1'), ('3', '2')]
        ]
        for rows in (pens, [dict(r, totqyCont='1밀리리터( ) 중-', ingrTotqy='1.34')]):
            with self.subTest(rows=rows):
                pen = parse_detail(page(*rows, name='세마글루티드 주사제품',
                                        appearance='투명한 카트리지가 장착된 프리필드펜'), CODE, 'ko')
                self.assertEqual(pen['form'], 'INJECTION PEN')
                self.assertEqual(pen['actives'][0]['quantity']['numerator']['value'], '')

    def test_forms_require_an_explicit_label_and_do_not_follow_strength_unit(self):
        one_ml = dict(IBUPROFEN, totqyCont='1 ml 중', ingrTotqy='2.00')
        for name, appearance, expected in (
            ('제품 경구용액', '무색의 투명한 액체', 'ORAL LIQUID'),
            ('제품 경구 솔루션', '무색의 투명한 액체', 'ORAL LIQUID'),
            ('제품 내복액', '무색의 투명한 액체', 'ORAL LIQUID'),
            ('제품 오랄액', '무색의 투명한 액체', 'ORAL LIQUID'),
            ('제품 경구용현탁액', '백색의 가루로 된 분말', ''),
            ('제품 건조시럽', '희끄무레한 분말', 'DRY SYRUP'),
            ('제품 정맥주사', '유리 바이알에 든 무색 투명한 액체', 'INJECTION VIAL'),
            ('제품 정맥주사', '무색투명한 vial에 담겨있는 무색 투명한 액체', 'INJECTION VIAL'),
            ('제품', '유리 바이알에 든 무색 투명한 액체', ''),
            ('제품 점안액', '무색의 투명한 액체', 'OPHTHALMIC DROPS'),
            ('제품', '백색의 외용 크림제', 'TOPICAL CREAM'),
            ('제품', '백색 또는 거의 백색의 연고제', 'TOPICAL OINTMENT'),
            ('제품 점안연고', '백색 또는 거의 백색의 연고제', ''),
            ('제품', '무색의 투명한 액체', ''),
        ):
            with self.subTest(form=expected, name=name):
                data = parse_detail(page(one_ml, name=name, appearance=appearance), CODE, 'en')
                self.assertEqual(data['form'], expected)
                self.assertEqual(data['actives'][0]['quantity']['denominator'], {'value': '1', 'unit': 'mL'})

    def test_no_foreign_code_withdrawn_non_medicine_or_unverified_composition(self):
        for raw in (
            page(IBUPROFEN, code='200008591'), page(dict(IBUPROFEN, itemSeq='200008591')),
            page(IBUPROFEN, status='<tr><th>취소/취하구분</th><td>유효기간만료</td></tr>'),
            page(IBUPROFEN, category=''), page(), page(dict(IBUPROFEN, ingrMainName=None)),
            page(IBUPROFEN).replace(b'id="scroll_02"', b'id="scroll_03"'), b'<html>Not an item</html>',
        ):
            with self.subTest(raw=raw[:90]), self.assertRaises(MFDSUnavailable):
                parse_detail(raw, CODE, 'ko')

    def test_fetch_requires_exact_redirect_and_no_credentials(self):
        with patch('mfds_public_detail.build_opener') as opener:
            response = opener.return_value.open.return_value.__enter__.return_value
            response.geturl.return_value = CACHE
            response.read.return_value = page(IBUPROFEN)
            self.assertEqual(load_detail(CODE, 'en')['item_code'], CODE)
            req = opener.return_value.open.call_args.args[0]
            self.assertEqual(req.full_url, DETAIL)
            self.assertIsNone(req.get_header('Authorization'))
            response.geturl.return_value = CACHE.replace(CODE, '200008591')
            with self.assertRaises(MFDSUnavailable):
                load_detail(CODE, 'en')
        redirect = _DetailRedirect(CODE)
        original = Request(DETAIL)
        self.assertIsNotNone(redirect.redirect_request(original, None, 302, 'Moved', {}, CACHE))
        for url in (CACHE.replace('nedrug.mfds.go.kr', 'other.example'),
                    CACHE.replace(CODE, '200008591'), DETAIL + '&itemSeq=1', CACHE.replace('https:', 'http:')):
            self.assertIsNone(redirect.redirect_request(original, None, 302, 'Moved', {}, url))

    def test_network_error_becomes_source_unavailable(self):
        with patch('mfds_public_detail.build_opener') as opener:
            opener.return_value.open.side_effect = TimeoutError
            with self.assertRaises(MFDSUnavailable):
                load_detail(CODE, 'ko')


if __name__ == '__main__':
    unittest.main()
