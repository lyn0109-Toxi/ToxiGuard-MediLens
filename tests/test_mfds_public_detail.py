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


def source_section(anchor, document_id, content):
    return (f'<div class="info_sec _preview" id="{anchor}">'
            f'<h3>공식 제목<button>다운로드</button></h3>'
            f'<div class="info_box" id="{document_id}">{content}</div></div>').encode()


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
                 remark='숙주: 제조용 숙주, 벡터: 제조벡터-1')
        tablets = [
            dict(r, totqyCont=f'1정({weight} 밀리그램) 중-', ingrTotqy=amount)
            for weight, amount in [('400.7', '3'), ('404.7', '7'), ('411.7', '14')]
        ]
        tablet = parse_detail(page(*tablets, name='리벨서스정(세마글루티드)',
                                   appearance='흰색내지 미황색의 타원형 정제'), CODE, 'en')
        self.assertEqual(tablet['form'], 'TABLET')
        self.assertEqual(len(tablet['actives']), 1)
        self.assertEqual(tablet['actives'][0]['quantity']['numerator']['value'], '')
        self.assertEqual(tablet['actives'][0]['declared_strengths'], [
            {'amount': amount, 'unit': 'mg', 'basis': f'1정({weight} 밀리그램) 중', 'equivalent': '', 'note': ''}
            for weight, amount in [('400.7', '3'), ('404.7', '7'), ('411.7', '14')]
        ])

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
                declared = pen['actives'][0]['declared_strengths']
                self.assertEqual([item['amount'] for item in declared], [item['ingrTotqy'] for item in rows])
                self.assertTrue(all(not item['note'] for item in declared))
                if len(rows) > 1:
                    self.assertTrue(all('display_basis' not in item for item in declared))

    def test_declared_qualified_strength_keeps_both_amounts_and_their_own_basis(self):
        for code, mass, strength, capsule_weight in (
            ('202007585', '0.51', '0.5', '110.01'),
            ('202007584', '1.02', '1', '180.02'),
        ):
            for lang, display in (('ko', '1캡슐당'), ('en', 'per capsule')):
                with self.subTest(code=code, lang=lang):
                    basis = f'1캡슐({capsule_weight} 밀리그램) 중'
                    qualifier = f'타크로리무스(으)로서 {strength} 밀리그램'
                    row = dict(IBUPROFEN, itemSeq=code, ingrName='타크로리무스수화물',
                               ingrMainName='유효성분 : 타크로리무스수화물',
                               ingrTotqy=mass, totqyCont=basis + '-', ingrInfo=qualifier, remark='일수화물')
                    label = parse_detail(page(row, code=code, name='뉴로미스캡슐',
                                              appearance='흰색 분말이 들어 있는 경질캡슐'), code, lang)
                    item = label['actives'][0]
                    self.assertFalse(item['quantity']['numerator']['value'])
                    self.assertEqual(item['declared_strengths'], [{
                        'amount': mass, 'unit': 'mg', 'basis': basis, 'display_basis': display,
                        'equivalent': qualifier, 'note': '일수화물',
                    }])

    def test_declared_strength_with_subpart_keeps_explicit_qualifier(self):
        row = dict(IBUPROFEN, ingrName='미코페놀레이트나트륨', ingrMainName='유효성분: 미코페놀레이트나트륨',
                   ingrTotqy='192.4', totqyCont=' 1정 (335.0밀리그램) 중 - 핵정 ',
                   ingrInfo='Mycophenolic acid로서 180.0mg',
                   remark='숙주 제조용 숙주, 벡터 제조벡터-1; 코팅층 제외')
        item = parse_detail(page(row), CODE, 'en')['actives'][0]
        self.assertFalse(item['quantity']['numerator']['value'])
        self.assertEqual(item['declared_strengths'], [{
            'amount': '192.4', 'unit': 'mg', 'basis': '1정 (335.0밀리그램) 중 - 핵정',
            'equivalent': 'Mycophenolic acid로서 180.0mg', 'note': '코팅층 제외',
        }])

    def test_only_exact_scoped_active_or_excipient_rows_can_supply_evidence(self):
        excipient = dict(IBUPROFEN, ingrName='정제수', ingrTotqy='0.100', ingrUnitName='mL')
        unscoped = dict(excipient, ingrName='다른 성분')
        data = parse_detail(page(IBUPROFEN, excipient, unscoped), CODE, 'en')
        self.assertEqual([item['name'] for item in data['actives']], ['이부프로펜'])
        by_name = {item['name']: item for item in data['excipients']}
        self.assertNotIn('다른 성분', by_name)
        self.assertNotIn('declared_strengths', by_name['포비돈'])
        self.assertFalse(by_name['정제수']['quantity']['numerator']['value'])
        self.assertEqual(by_name['정제수']['declared_strengths'], [{
            'amount': '0.100', 'unit': 'mL', 'basis': '1캡슐(570 밀리그램) 중',
            'equivalent': '', 'note': '', 'display_basis': 'per capsule',
        }])

        for changes in ({'ingrTotqy': '0.00'}, {'ingrTotqy': '—'}, {'ingrTotqy': '100~200'},
                        {'ingrUnitName': '역가단위'}, {'totqyCont': '  -  '}):
            with self.subTest(changes=changes):
                item = parse_detail(page(dict(IBUPROFEN, **changes)), CODE, 'en')['actives'][0]
                self.assertNotIn('declared_strengths', item)
                self.assertFalse(item['quantity']['numerator']['value'])

    def test_source_label_prose_preserves_explicit_warning_and_question_context(self):
        directions = source_section('scroll_04', '_ud_doc', '''
            <p class="title">1. 특정 환자군에서는 공복 투여를 피한다.</p>
            <p class="title">투여방법</p>
            <div><p>이 약은 <strong>식사와 관계없이</strong> 투여한다.</p></div>
        ''')
        warning = source_section('scroll_05', '_nb_doc', '''
            <p class="title">4. 이상반응</p>
            <div>
                <p class="indent0">1) 중대한 이상반응</p>
                <p>특정 연구에서 보고되었다.</p>
                <table><tr><td><p>표 셀만 독립 문장으로 표시하지 않는다</p></td></tr></table>
                <p hidden>숨긴 문구를 제외한다</p>
            </div>
            <p class="title">6. 상호작용</p>
            <div><p>자몽<strong>주스</strong>: 자몽주스 섭취시 농도가 상승할 수 있다.</p></div>
        ''')
        patient = source_section('scroll_99', '_ee_doc_99', '''
            <div class="info_box cw"><p>질문 밖의 안내 문구를 제외한다.</p></div>
            <h3 class="cont_title4">이 약을 사용하는 동안 주의해야 할 약 또는 음식은 무엇입니까?</h3>
            <div class="info_box"><p>자몽 주스와 함께 복용하지 않습니다.</p></div>
            <h3 class="cont_title4">이 약은 어떤 이상반응이 나타날 수 있습니까?</h3>
            <div class="info_box"><p>발진이 나타날 수 있습니다.</p></div>
            <h3 class="cont_title4">인접한 답변이 없는 질문</h3><p>독립 문단</p>
            <div class="info_box"><p>이 문단은 앞 질문에 연결하지 않는다.</p></div>
        ''')
        detail = parse_detail(page(IBUPROFEN) + directions + warning + patient, CODE, 'en')
        sections = {section['kind']: section for section in detail['label_sections']}
        self.assertEqual(sections['directions'], {
            'kind': 'directions', 'title': '용법용량', 'anchor': 'scroll_04',
            'blocks': [
                {'heading': '', 'text': '1. 특정 환자군에서는 공복 투여를 피한다.'},
                {'heading': '투여방법', 'text': '이 약은 식사와 관계없이 투여한다.'},
            ],
        })
        self.assertEqual(sections['precautions']['blocks'], [
            {'heading': '4. 이상반응', 'text': '1) 중대한 이상반응'},
            {'heading': '4. 이상반응', 'text': '특정 연구에서 보고되었다.'},
            {'heading': '6. 상호작용', 'text': '자몽주스: 자몽주스 섭취시 농도가 상승할 수 있다.'},
        ])
        self.assertEqual(sections['patient']['blocks'], [
            {'heading': '이 약을 사용하는 동안 주의해야 할 약 또는 음식은 무엇입니까?',
             'text': '자몽 주스와 함께 복용하지 않습니다.'},
            {'heading': '이 약은 어떤 이상반응이 나타날 수 있습니까?', 'text': '발진이 나타날 수 있습니다.'},
        ])

    def test_ambiguous_or_unidentified_label_document_does_not_change_composition(self):
        same = source_section('scroll_05', '_nb_doc', '<p>공식 본문</p>')
        misplaced = source_section('scroll_03', '_nb_doc', '<p>다른 문서</p>')
        hidden = same.replace(b'class="info_sec _preview"', b'class="info_sec hidden"')
        outside = '<div id="_nb_doc"><p>영역 밖 자료</p></div>'.encode()
        for suffix in (same + same, misplaced, hidden, outside):
            with self.subTest(suffix=suffix[:60]):
                detail = parse_detail(page(IBUPROFEN) + suffix, CODE, 'ko')
                self.assertNotIn('label_sections', detail)
                self.assertEqual(detail['actives'][0]['quantity']['numerator']['value'], '200.00')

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
