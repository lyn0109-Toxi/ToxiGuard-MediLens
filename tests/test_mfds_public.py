from html import escape
from io import BytesIO
from urllib.parse import parse_qs, urlsplit

import pytest

import mfds_public


def product(**changes):
    fields = {
        '제품명': '이지엔6애니연질캡슐(이부프로펜)',
        '제품영문명': 'EZN 6 Any Soft Capsule',
        '업체명': '대웅제약 & 제조사',
        '품목기준코드': '200400463',
        '취소/취하구분': '정상',
        '취소/취하일자': '',
        '주성분': '이부프로펜/산화마그네슘',
        '주성분영문명': 'Ibuprofen/Magnesium Oxide',
        '첨가제': '스테아르산마그네슘',
        '완제/원료구분': '완제의약품',
        **changes,
    }
    return '<tr>' + ''.join(
        f'<td><span class="s-th">{key}</span><span>'
        + (f'<a href="/pbp/CCBBB01/getItemDetail?itemSeq={fields["품목기준코드"]}">{escape(value)}</a>'
           if key == '제품명' else escape(value))
        + '</span></td>'
        for key, value in fields.items()
    ) + '</tr>'


def result_page(rows=(), total=None):
    count = len(rows) if total is None else total
    cells = ''.join(rows) or '<tr><td colspan="26"><span>조회 결과가 없습니다.</span></td></tr>'
    return (
        f'<p class="sch_info" title="총 {count:,}건">총 {count}건</p>'
        '<table class="dr_table2 dr_table_type2"><tbody>'
        + cells + '</tbody></table>'
    )


def test_search_filters_only_declared_active_rows():
    html = result_page([
        product(),
        product(품목기준코드='202600946', 주성분='덱시부프로펜', 주성분영문명='Dexibuprofen'),
        product(품목기준코드='202500677', 주성분='아스피린', 주성분영문명='Aspirin', 첨가제='Ibuprofen'),
        product(품목기준코드='202502479', **{'완제/원료구분': '원료의약품'}),
        product(품목기준코드='202402740', **{'취소/취하구분': '취하', '취소/취하일자': '2026-01-01'}),
    ])
    rows, more = mfds_public._parse_page(html, 'ingrEngName', 'ibuprofen', 1)
    assert not more
    assert [row['ITEM_SEQ'] for row in rows] == ['200400463']
    assert rows[0]['ENTP_NAME'] == '대웅제약 & 제조사'
    assert mfds_public._parse_page(html, 'ingrEngName', 'Magnesium stearate', 1) == ([], False)


def test_english_active_name_discovery_preserves_exact_registered_forms():
    html = result_page([
        product(품목기준코드='202600001', 주성분영문명='Amoxicillin Hydrate/Potassium Clavulanate'),
        product(품목기준코드='202600002', 주성분영문명='Amoxicillin Sodium'),
        product(품목기준코드='202600003', 주성분영문명='Amoxicillin'),
        product(품목기준코드='202600004', 주성분영문명='Dexamoxicillin Hydrate'),
        product(품목기준코드='202600005', 주성분영문명='Amoxicillin Other Substance'),
    ])
    rows, _ = mfds_public._parse_page(html, 'ingrEngName', 'Amoxicillin', 1)
    assert [(row['ITEM_SEQ'], row['MATCHED_ACTIVE'], row['ACTIVE_MATCH_KIND']) for row in rows] == [
        ('202600001', ('Amoxicillin Hydrate',), 'related'),
        ('202600002', ('Amoxicillin Sodium',), 'related'),
        ('202600003', ('Amoxicillin',), 'exact'),
    ]
    rows, _ = mfds_public._parse_page(html, 'ingrEngName', 'amoxicillin hydrate', 1)
    assert [(row['ITEM_SEQ'], row['ACTIVE_MATCH_KIND']) for row in rows] == [('202600001', 'exact')]
    assert mfds_public._parse_page(html, 'ingrEngName', 'amoxicillin trihydrate', 1) == ([], False)


@pytest.mark.parametrize('term', ['타크로리무스', '타크롤리무스'])
def test_korean_base_name_finds_registered_hydrate(term):
    html = result_page([
        product(품목기준코드='202007585', 주성분='타크로리무스 수화물', 주성분영문명='Tacrolimus Hydrate'),
        product(품목기준코드='202007584', 주성분='타크로리무스수화물', 주성분영문명='Tacrolimus Hydrate'),
        product(품목기준코드='202600003', 주성분='피메크로리무스', 주성분영문명='Pimecrolimus'),
    ])
    rows, more = mfds_public._parse_page(html, 'ingrName1', term, 1)
    assert not more
    assert [(row['ITEM_SEQ'], row['MATCHED_ACTIVE'], row['ACTIVE_MATCH_KIND']) for row in rows] == [
        ('202007585', ('타크로리무스 수화물',), 'related'),
        ('202007584', ('타크로리무스수화물',), 'related'),
    ]
    assert mfds_public._parse_page(html, 'ingrName1', '타크로리무스일수화물', 1) == ([], False)


def test_selected_registry_variants_keep_original_names_and_distinct_actives():
    html = result_page([
        product(품목기준코드='202000918', 주성분영문명='Sirolimus'),
        product(품목기준코드='201206317', 주성분영문명='Sirolimus Dispersion Solution'),
        product(품목기준코드='200810634', 주성분영문명='Temsirolimus'),
        product(품목기준코드='201005121', 주성분영문명='Mycophenolate Mofetil'),
        product(품목기준코드='201606254', 주성분영문명='Mycophenolate Sodium Micronized'),
    ])
    rows, _ = mfds_public._parse_page(html, 'ingrEngName', 'sirolimus', 1)
    assert [(row['ITEM_SEQ'], row['ACTIVE_MATCH_KIND']) for row in rows] == [
        ('202000918', 'exact'), ('201206317', 'related'),
    ]
    rows, _ = mfds_public._parse_page(html, 'ingrEngName', 'mycophenolate', 1)
    assert [(row['MATCHED_ACTIVE'], row['ACTIVE_MATCH_KIND']) for row in rows] == [
        (('Mycophenolate Mofetil',), 'related'), (('Mycophenolate Sodium Micronized',), 'related'),
    ]
    assert mfds_public._parse_page(html, 'ingrEngName', 'mycophenolate sodium', 1) == ([], False)


def test_english_ingredient_alias_applies_only_to_the_active_field(monkeypatch):
    row = {'ITEM_SEQ': '202600001', 'ITEM_NAME': '정제', 'ENTP_NAME': '제조사', 'ITEM_ENG_NAME': 'Tablet'}
    calls = []

    def page(field, query, number):
        calls.append((field, query, number))
        if field == 'ingrEngName':
            return [dict(row, MATCHED_ACTIVE=('Acetaminophen',), ACTIVE_MATCH_KIND='exact')], True
        return [row], False

    monkeypatch.setattr(mfds_public, '_search_page', page)
    rows, more = mfds_public.search('Paracetamol', 'both', 2)
    assert set(calls) == {('itemEngName', 'Paracetamol', 2), ('ingrEngName', 'acetaminophen', 2)}
    assert more and len(rows) == 1 and rows[0]['MATCHED_ACTIVE'] == ('Acetaminophen',)
    assert rows[0]['ITEM_ENG_NAME'] == 'Tablet'


@pytest.mark.parametrize(('term', 'registered'), [
    ('Paracetamol', 'acetaminophen'),
    ('acetylsalicylic acid', 'aspirin'),
    ('caffeine anhydrous', 'anhydrous caffeine'),
    ('Fexofenadine HCl', 'fexofenadine hydrochloride'),
    ('Semaglutide', 'Semaglutide'),
    ('Ciclosporin', 'cyclosporine'),
    ('Cyclosporin', 'cyclosporine'),
])
def test_official_link_uses_the_same_english_ingredient_field(term, registered):
    args = parse_qs(urlsplit(mfds_public.public_search_url(term)).query)
    assert args['ingrEngName'] == [registered]
    assert 'itemName' not in args and 'itemEngName' not in args


def test_korean_alternate_spelling_uses_the_registry_ingredient_query(monkeypatch):
    calls = []
    monkeypatch.setattr(mfds_public, '_search_page', lambda *args: calls.append(args) or ([], False))
    mfds_public.search('타크롤리무스', 'both')
    assert set(calls) == {('itemName', '타크롤리무스', 1), ('ingrName1', '타크로리무스', 1)}
    args = parse_qs(urlsplit(mfds_public.public_search_url('타크롤리무스')).query)
    assert args['ingrName1'] == ['타크로리무스']


def test_explicit_empty_result_is_distinct_from_malformed_response():
    assert mfds_public._parse_page(result_page(), 'itemName', '미등록품목', 1) == ([], False)
    with pytest.raises(ValueError):
        mfds_public._parse_page('<title>Unavailable</title>', 'itemName', '미등록품목', 1)
    malformed = result_page([product()]).replace('itemSeq=200400463', 'itemSeq=200400464')
    with pytest.raises(ValueError):
        mfds_public._parse_page(malformed, 'itemSeq', '200400463', 1)


def test_exact_item_emits_optional_registered_active_names_only():
    html = result_page([product(주성분='이부프로펜/복합원료(A/B)/이부프로펜')])
    rows, _ = mfds_public._parse_page(html, 'itemSeq', '200400463', 1)
    assert rows[0]['ACTIVE_NAMES'] == ('이부프로펜', '복합원료(A/B)')
    assert 'MATCHED_ACTIVE' not in rows[0]
    assert 'quantity' not in rows[0]

    for declared in ('이부프로펜/산화마그…', '이부프로펜/복합원료(A/B', '—'):
        rows, _ = mfds_public._parse_page(result_page([product(주성분=declared)]), 'itemSeq', '200400463', 1)
        assert 'ACTIVE_NAMES' not in rows[0]


def test_conflicting_optional_names_do_not_hide_product_identity(monkeypatch):
    row = {'ITEM_SEQ': '200400463', 'ITEM_NAME': '캡슐', 'ENTP_NAME': '제조사'}
    monkeypatch.setattr(mfds_public, '_search_page',
                        lambda field, *_: ([dict(row, ACTIVE_NAMES=(field,))], False))
    assert mfds_public.search('이부프로펜') == ([row], False)


@pytest.mark.parametrize(('query', 'name_type', 'field'), [
    ('이지엔6애니', 'brand', 'itemName'),
    ('ＥＺＮ ６', 'brand', 'itemEngName'),
    ('이부프로펜', 'generic', 'ingrName1'),
    ('ibuprofen', 'generic', 'ingrEngName'),
    ('200400463', 'both', 'itemSeq'),
])
def test_search_uses_public_fields_and_preserves_page(monkeypatch, query, name_type, field):
    class FakeOpener:
        def open(self, request, timeout):
            parsed = urlsplit(request.full_url)
            args = parse_qs(parsed.query)
            assert parsed.hostname == 'nedrug.mfds.go.kr' and parsed.path == '/searchDrug'
            assert args == {field: ['EZN 6' if query == 'ＥＺＮ ６' else query],
                            'page': ['2'], 'searchYn': ['true'], 'makeMaterialGb': ['01']}
            assert timeout == 8
            return BytesIO(result_page([product()], total=31).encode())

    monkeypatch.setattr(mfds_public, 'build_opener', lambda *_: FakeOpener())
    rows, more = mfds_public.search(query, name_type, 2)
    assert [row['ITEM_SEQ'] for row in rows] == ['200400463']
    assert more


def test_combined_search_deduplicates_and_preserves_order(monkeypatch):
    row = {'ITEM_SEQ': '200400463', 'ITEM_NAME': '캡슐', 'ENTP_NAME': '제조사'}
    other = dict(row, ITEM_SEQ='202600946')
    monkeypatch.setattr(mfds_public, '_search_page',
                        lambda field, *_: ([row], False) if field == 'itemName' else ([row, other], True))
    assert mfds_public.search('이부프로펜') == ([row, other], True)
